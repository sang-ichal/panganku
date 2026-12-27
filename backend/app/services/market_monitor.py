"""Turn meaningful live market price changes into project and PO alerts."""
from typing import Any

from sqlalchemy.orm import Session

from app.agents.approval import create_approval_request
from app.models.entities import (
    CropMonitoringRecord,
    CultivationProject,
    PurchaseOrder,
    User,
)
from app.services.audit_service import push_notification
from app.services.cultivation_service import record_harvest_estimate
from app.services.finance_service import get_project_financial_projection
from app.utils.formatters import format_rupiah

PRICE_CHANGE_ALERT_THRESHOLD_PCT = 5.0
ACTIVE_PO_STATUSES = ["OFFERED", "NEGOTIATING", "ACCEPTED", "IN_CULTIVATION", "READY_FOR_HARVEST"]


def notify_market_price_changes(db: Session, changes: list[dict[str, Any]]) -> int:
    """Notify affected farmers and buyers for significant, newly observed prices."""
    notification_count = 0
    projects = (
        db.query(CultivationProject)
        .filter(CultivationProject.status != "COMPLETED")
        .all()
    )

    for change in changes:
        change_pct = change.get("change_pct")
        if change_pct is None or abs(float(change_pct)) < PRICE_CHANGE_ALERT_THRESHOLD_PCT:
            continue

        commodity = str(change["commodity"])
        matching_projects = [
            project
            for project in projects
            if commodity.casefold() in project.commodity.casefold()
            or project.commodity.casefold() in commodity.casefold()
        ]
        for project in matching_projects:
            latest_monitoring = (
                db.query(CropMonitoringRecord)
                .filter(CropMonitoringRecord.project_id == project.id)
                .order_by(CropMonitoringRecord.recorded_date.desc(), CropMonitoringRecord.created_at.desc())
                .first()
            )
            failure_risk_pct = _failure_risk_pct(latest_monitoring)
            available_yield = float(project.estimated_yield_kg)
            old_price = float(change["old_price_per_kg"])
            new_price = float(change["new_price_per_kg"])
            old_financials = get_project_financial_projection(
                db, project, override_price_per_kg=old_price, override_yield_kg=available_yield
            )
            new_financials = get_project_financial_projection(
                db, project, override_price_per_kg=new_price, override_yield_kg=available_yield
            )
            record_harvest_estimate(
                db,
                project,
                estimated_yield_kg=available_yield,
                recommended_price_per_kg=new_price,
                confidence_level="RENDAH" if failure_risk_pct >= 30 else "SEDANG",
                reason=(
                    f"Pemantauan harga live {commodity} berubah {float(change_pct):+.1f}% "
                    f"di {change['location']}; risiko gagal panen terkini ~{failure_risk_pct}%."
                ),
                created_by="MARKET_MONITOR",
            )

            if failure_risk_pct >= 30:
                recheck = "Periksa ulang dalam 2x24 jam; foto tanaman dan hitung persentase area terdampak."
                treatment = (
                    "Isolasi tanaman bergejala, buang bagian yang rusak dengan aman, cek drainase dan "
                    "kelembapan, lalu gunakan pengendalian sesuai label; konsultasikan gejala lanjutan "
                    "ke penyuluh pertanian (bukan diagnosis resmi)."
                )
            else:
                recheck = "Periksa ulang dalam 3 hari kerja dan catat perubahan kondisi tanaman."
                treatment = (
                    "Lanjutkan perawatan rutin; sesuaikan penyiraman dan lakukan inspeksi hama/penyakit. "
                    "Jika gejala muncul, konsultasikan ke penyuluh pertanian."
                )

            market_direction = "naik" if change_pct > 0 else "turun"
            message = (
                f"Lokasi proyek: {project.farm.location_label if project.farm else project.name}. "
                f"Harga live {commodity} di {change['location']} {market_direction} "
                f"{abs(float(change_pct)):.1f}%: {format_rupiah(old_price)} → {format_rupiah(new_price)}/kg.\n"
                f"• Risiko gagal panen terkini: ~{failure_risk_pct}%"
                f"{f' ({latest_monitoring.pest_or_disease})' if latest_monitoring and latest_monitoring.pest_or_disease else ''}.\n"
                f"• Estimasi jumlah jual: {available_yield:.0f} kg; laba bersih dihitung ulang "
                f"{format_rupiah(old_financials['net_profit'])} → {format_rupiah(new_financials['net_profit'])}; "
                f"BEP {format_rupiah(new_financials['break_even_price'])}/kg.\n"
                f"• Pengecekan ulang: {recheck}\n"
                f"• Penanganan awal: {treatment}"
            )
            push_notification(
                db,
                user_id=project.farmer_id,
                title=f"Perubahan Harga Pasar {commodity}: {project.name}",
                message=message,
                category="MARKET_PRICE",
                severity="RISK" if failure_risk_pct >= 30 else "WARNING",
                link_url=f"/cultivation/{project.id}",
            )
            notification_count += 1

            active_pos = (
                db.query(PurchaseOrder)
                .filter(
                    PurchaseOrder.project_id == project.id,
                    PurchaseOrder.status.in_(ACTIVE_PO_STATUSES),
                )
                .all()
            )
            for po in active_pos:
                shortage = max(0.0, float(po.quantity_kg) - available_yield)
                if failure_risk_pct < 30 and shortage <= 0:
                    continue

                po_message = (
                    f"PO {po.po_number} ({float(po.quantity_kg):.0f} kg {po.commodity}) terkait proyek "
                    f"{project.name} di lokasi {project.farm.location_label if project.farm else project.name}. "
                    f"Risiko gagal panen ~{failure_risk_pct}%; estimasi hasil {available_yield:.0f} kg"
                    f"{f', potensi kekurangan {shortage:.0f} kg' if shortage > 0 else ''}. "
                    "Tinjau ulang kuantitas/harga atau ajukan pembatalan melalui persetujuan manusia."
                )
                push_notification(
                    db,
                    user_id=project.farmer_id,
                    title=f"PO Terdampak Perubahan Pasar & Risiko Panen: {po.po_number}",
                    message=po_message,
                    category="PO_CANCELLATION",
                    severity="RISK",
                    link_url="/ai-assistant",
                )
                notification_count += 1
                if po.buyer_id != project.farmer_id:
                    push_notification(
                        db,
                        user_id=po.buyer_id,
                        title=f"Risiko Pasokan PO {po.po_number}",
                        message=po_message,
                        category="PO_CANCELLATION",
                        severity="RISK",
                        link_url="/purchase-orders",
                    )
                    notification_count += 1

                if shortage > 0:
                    approval_owner = db.query(User).filter(User.id == project.farmer_id).first()
                    if approval_owner is None:
                        raise RuntimeError(f"Pemilik proyek {project.id} tidak ditemukan.")
                    create_approval_request(
                        db,
                        conversation_id=None,
                        user=approval_owner,
                        action_type="cancel_purchase_order",
                        target_entity_type="purchase_order",
                        target_entity_id=po.id,
                        proposed_payload={
                            "po_number": po.po_number,
                            "reason": (
                                f"Pemantauan pasar/panen menunjukkan estimasi hasil {available_yield:.0f} kg "
                                f"tidak mencukupi PO {po.quantity_kg:.0f} kg pada risiko gagal panen "
                                f"~{failure_risk_pct}%."
                            ),
                        },
                        reasoning_summary=(
                            f"PO {po.po_number} berpotensi kekurangan pasokan. Persetujuan petani diperlukan "
                            "sebelum pembatalan; pertimbangkan penyesuaian kuantitas terlebih dahulu."
                        ),
                        supporting_data={
                            "market_change_pct": change_pct,
                            "market_price_per_kg": new_price,
                            "available_yield_kg": available_yield,
                            "shortage_kg": shortage,
                            "failure_risk_pct": failure_risk_pct,
                        },
                        financial_impact={
                            "gross_revenue": new_financials["gross_revenue"],
                            "total_costs": new_financials["total_costs"],
                            "net_profit": new_financials["net_profit"],
                        },
                        potential_risks=[
                            f"Estimasi hasil panen kurang {shortage:.0f} kg dari kebutuhan PO.",
                            "PO hanya dibatalkan setelah disetujui pengguna.",
                        ],
                    )
    return notification_count


def _failure_risk_pct(record: CropMonitoringRecord | None) -> int:
    if not record or record.plant_condition == "NORMAL":
        return 0
    default_impact = 15.0 if record.plant_condition == "POTENTIAL_RISK" else 5.0
    impact = abs(float(record.yield_impact_pct or default_impact))
    return min(90, max(10, round(impact * 1.4)))
