from datetime import date, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.agents.approval import create_approval_request
from app.core.constants import (
    INDONESIAN_COMMODITIES,
    PO_STATUS_LABELS,
    PROJECT_STATUS_LABELS,
)
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.integrations.weather import fetch_weather_for_location
from app.models.entities import (
    CropMonitoringRecord,
    CultivationProject,
    Farm,
    HarvestEstimate,
    PlantingSchedule,
    PurchaseOrder,
    User,
)
from app.schemas.schemas import (
    MonitoringCreate,
    MonitoringResolutionUpdate,
    ProjectCreate,
    ProjectUpdate,
    ScheduleUpdate,
)
from app.services.audit_service import log_audit, push_notification
from app.services.cultivation_service import (
    build_monitoring_recommendation,
    generate_planting_schedules,
    record_harvest_estimate,
)
from app.services.finance_service import get_project_financial_projection
from app.utils.formatters import format_rupiah, utc_now

router = APIRouter(prefix="/cultivation", tags=["Cultivation"])


@router.get("/commodities")
def list_commodities():
    return INDONESIAN_COMMODITIES


def _get_owned_project(db: Session, project_id: str, user: User) -> CultivationProject:
    proj = db.query(CultivationProject).filter(CultivationProject.id == project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Proyek budidaya tidak ditemukan.")
    if user.role != "ADMIN" and proj.farmer_id != user.id:
        raise HTTPException(status_code=403, detail="Anda tidak memiliki akses ke proyek ini.")
    return proj


@router.get("/projects")
def list_projects(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(CultivationProject)
    if current_user.role == "FARMER":
        q = q.filter(CultivationProject.farmer_id == current_user.id)
    elif current_user.role == "BUYER":
        q = q.filter(CultivationProject.id == "__buyer_has_no_cultivation_projects__")

    if status_filter and status_filter != "ALL":
        if status_filter == "ACTIVE":
            q = q.filter(CultivationProject.status.notin_(["COMPLETED", "PLANNING"]))
        else:
            q = q.filter(CultivationProject.status == status_filter)

    projects = q.order_by(CultivationProject.created_at.desc()).all()
    results = []
    for p in projects:
        fin = get_project_financial_projection(db, p)
        linked_po = (
            db.query(PurchaseOrder)
            .filter(PurchaseOrder.project_id == p.id)
            .order_by(PurchaseOrder.created_at.desc())
            .first()
        )
        results.append(
            {
                "id": p.id,
                "farm_id": p.farm_id,
                "farm_location": p.farm.location_label if p.farm else "-",
                "name": p.name,
                "commodity": p.commodity,
                "variety": p.variety,
                "area_hectares": p.area_hectares,
                "planting_date": p.planting_date.isoformat() if p.planting_date else None,
                "estimated_harvest_date": p.estimated_harvest_date.isoformat() if p.estimated_harvest_date else None,
                "estimated_yield_kg": p.estimated_yield_kg,
                "actual_yield_kg": p.actual_yield_kg,
                "target_price_per_kg": p.target_price_per_kg,
                "status": p.status,
                "status_label": PROJECT_STATUS_LABELS.get(p.status, p.status),
                "progress_percent": p.progress_percent,
                "total_costs": fin["total_costs"],
                "estimated_profit": fin["net_profit"],
                "linked_po": (
                    {
                        "id": linked_po.id,
                        "po_number": linked_po.po_number,
                        "status": linked_po.status,
                        "status_label": PO_STATUS_LABELS.get(linked_po.status, linked_po.status),
                    }
                    if linked_po
                    else None
                ),
            }
        )
    return results


@router.post("/projects", status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    farm = None
    if payload.farm_id:
        farm = db.query(Farm).filter(Farm.id == payload.farm_id, Farm.farmer_id == current_user.id).first()
    if not farm:
        farm = db.query(Farm).filter(Farm.farmer_id == current_user.id).first()
    if not farm:
        farm = Farm(
            farmer_id=current_user.id,
            name="Lahan Utama",
            location_label="Bogor, Jawa Barat",
            province="Jawa Barat",
            city="Bogor",
            area_hectares=payload.area_hectares,
            is_demo=current_user.is_demo,
        )
        db.add(farm)
        db.flush()

    proj = CultivationProject(
        farmer_id=current_user.id,
        farm_id=farm.id,
        name=payload.name,
        commodity=payload.commodity,
        variety=payload.variety,
        area_hectares=payload.area_hectares,
        planting_date=payload.planting_date,
        estimated_yield_kg=payload.estimated_yield_kg,
        target_price_per_kg=payload.target_price_per_kg,
        status="PLANTING" if payload.planting_date else "PLANNING",
        notes=payload.notes,
        image_url=payload.image_url,
        is_demo=current_user.is_demo,
    )
    db.add(proj)
    db.flush()
    generate_planting_schedules(db, proj, payload.planting_date)
    record_harvest_estimate(
        db,
        proj,
        estimated_yield_kg=proj.estimated_yield_kg,
        reason="Estimasi awal saat proyek dibuat.",
        created_by="SYSTEM",
    )
    log_audit(db, action="PROJECT_CREATED", entity_type="cultivation_project", entity_id=proj.id, user_id=current_user.id)
    db.commit()
    return {"id": proj.id, "name": proj.name, "estimated_harvest_date": proj.estimated_harvest_date.isoformat() if proj.estimated_harvest_date else None}


@router.get("/projects/{project_id}")
def get_project_detail(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(db, project_id, current_user)
    schedules = (
        db.query(PlantingSchedule)
        .filter(PlantingSchedule.project_id == proj.id)
        .order_by(PlantingSchedule.stage_order.asc())
        .all()
    )
    monitoring = (
        db.query(CropMonitoringRecord)
        .filter(CropMonitoringRecord.project_id == proj.id)
        .order_by(CropMonitoringRecord.recorded_date.desc())
        .all()
    )
    estimates = (
        db.query(HarvestEstimate)
        .filter(HarvestEstimate.project_id == proj.id)
        .order_by(HarvestEstimate.created_at.desc())
        .limit(8)
        .all()
    )
    pos = db.query(PurchaseOrder).filter(PurchaseOrder.project_id == proj.id).order_by(PurchaseOrder.created_at.desc()).all()
    fin = get_project_financial_projection(db, proj)
    weather = fetch_weather_for_location(proj.farm.location_label if proj.farm else "Bogor", proj.farm.city or "Bogor" if proj.farm else "Bogor")

    return {
        "id": proj.id,
        "name": proj.name,
        "commodity": proj.commodity,
        "variety": proj.variety,
        "farm_name": proj.farm.name if proj.farm else "-",
        "farm_location": proj.farm.location_label if proj.farm else "-",
        "area_hectares": proj.area_hectares,
        "planting_date": proj.planting_date.isoformat() if proj.planting_date else None,
        "estimated_harvest_date": proj.estimated_harvest_date.isoformat() if proj.estimated_harvest_date else None,
        "actual_harvest_date": proj.actual_harvest_date.isoformat() if proj.actual_harvest_date else None,
        "estimated_yield_kg": proj.estimated_yield_kg,
        "actual_yield_kg": proj.actual_yield_kg,
        "target_price_per_kg": proj.target_price_per_kg,
        "status": proj.status,
        "status_label": PROJECT_STATUS_LABELS.get(proj.status, proj.status),
        "progress_percent": proj.progress_percent,
        "notes": proj.notes,
        "financials": fin,
        "weather": weather,
        "schedules": [
            {
                "id": s.id,
                "stage_name": s.stage_name,
                "stage_order": s.stage_order,
                "planned_start_date": s.planned_start_date.isoformat() if s.planned_start_date else None,
                "planned_end_date": s.planned_end_date.isoformat() if s.planned_end_date else None,
                "actual_start_date": s.actual_start_date.isoformat() if s.actual_start_date else None,
                "actual_end_date": s.actual_end_date.isoformat() if s.actual_end_date else None,
                "status": s.status,
                "notes": s.notes,
            }
            for s in schedules
        ],
        "monitoring_records": [
            {
                "id": m.id,
                "recorded_date": m.recorded_date.isoformat(),
                "growth_stage": m.growth_stage,
                "plant_condition": m.plant_condition,
                "weather_condition": m.weather_condition,
                "temperature_c": m.temperature_c,
                "humidity_pct": m.humidity_pct,
                "pest_or_disease": m.pest_or_disease,
                "notes": m.notes,
                "photo_url": m.photo_url,
                "recommended_action": m.recommended_action,
                "yield_impact_pct": m.yield_impact_pct,
                "resolution_stage": m.resolution_stage,
                "resolution_history": m.resolution_history or [],
            }
            for m in monitoring
        ],
        "harvest_estimates": [
            {
                "id": e.id,
                "estimated_date": e.estimated_date.isoformat() if e.estimated_date else None,
                "estimated_yield_kg": e.estimated_yield_kg,
                "confidence_level": e.confidence_level,
                "recommended_price_per_kg": e.recommended_price_per_kg,
                "estimated_revenue": e.estimated_revenue,
                "estimated_profit": e.estimated_profit,
                "reason": e.reason,
                "created_by": e.created_by,
                "created_at": e.created_at.isoformat(),
            }
            for e in estimates
        ],
        "linked_pos": [
            {
                "id": p.id,
                "po_number": p.po_number,
                "quantity_kg": p.quantity_kg,
                "offered_price_per_kg": p.offered_price_per_kg,
                "agreed_price_per_kg": p.agreed_price_per_kg,
                "status": p.status,
                "status_label": PO_STATUS_LABELS.get(p.status, p.status),
                "expected_delivery_date": p.expected_delivery_date.isoformat() if p.expected_delivery_date else None,
            }
            for p in pos
        ],
    }


@router.patch("/projects/{project_id}")
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(db, project_id, current_user)
    if payload.name is not None:
        proj.name = payload.name
    if payload.variety is not None:
        proj.variety = payload.variety
    if payload.area_hectares is not None:
        proj.area_hectares = payload.area_hectares
    if payload.estimated_yield_kg is not None:
        proj.estimated_yield_kg = payload.estimated_yield_kg
    if payload.target_price_per_kg is not None:
        proj.target_price_per_kg = payload.target_price_per_kg
    if payload.status is not None:
        proj.status = payload.status
    if payload.progress_percent is not None:
        proj.progress_percent = payload.progress_percent
    if payload.notes is not None:
        proj.notes = payload.notes

    if payload.planting_date is not None:
        generate_planting_schedules(db, proj, payload.planting_date, replace_existing=True)
        record_harvest_estimate(
            db,
            proj,
            estimated_yield_kg=proj.estimated_yield_kg,
            estimated_date=proj.estimated_harvest_date,
            reason=f"Jadwal tanam diperbarui ke {payload.planting_date.isoformat()}.",
            created_by="FARMER",
        )
    elif payload.estimated_harvest_date is not None:
        proj.estimated_harvest_date = payload.estimated_harvest_date

    db.commit()
    return {
        "id": proj.id,
        "planting_date": proj.planting_date.isoformat() if proj.planting_date else None,
        "estimated_harvest_date": proj.estimated_harvest_date.isoformat() if proj.estimated_harvest_date else None,
        "progress_percent": proj.progress_percent,
        "status": proj.status,
    }


@router.patch("/schedules/{schedule_id}")
def update_schedule(
    schedule_id: str,
    payload: ScheduleUpdate,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    sched = db.query(PlantingSchedule).filter(PlantingSchedule.id == schedule_id).first()
    if not sched:
        raise HTTPException(status_code=404, detail="Tahapan jadwal tidak ditemukan.")
    proj = _get_owned_project(db, sched.project_id, current_user)
    if payload.status:
        allowed_statuses = {
            "PENDING": {"PENDING", "IN_PROGRESS"},
            "IN_PROGRESS": {"IN_PROGRESS", "COMPLETED", "DELAYED", "PENDING"},
            "DELAYED": {"DELAYED", "IN_PROGRESS", "PENDING"},
            "COMPLETED": {"COMPLETED", "PENDING"},
        }
        if payload.status not in allowed_statuses.get(sched.status, set()):
            raise HTTPException(status_code=409, detail="Perubahan status tahap ini tidak diizinkan.")
        stages = (
            db.query(PlantingSchedule)
            .filter(PlantingSchedule.project_id == proj.id)
            .order_by(PlantingSchedule.stage_order.asc())
            .all()
        )
        previous = [stage for stage in stages if stage.stage_order < sched.stage_order]
        if payload.status != "PENDING" and any(stage.status != "COMPLETED" for stage in previous):
            raise HTTPException(status_code=409, detail="Selesaikan tahapan sebelumnya sebelum melanjutkan.")
        if payload.status == "COMPLETED" and sched.status != "IN_PROGRESS":
            raise HTTPException(status_code=409, detail="Tahapan harus dimulai sebelum dapat diselesaikan.")
        sched.status = payload.status
        if payload.status == "IN_PROGRESS" and not sched.actual_start_date:
            sched.actual_start_date = date.today()
        if payload.status == "COMPLETED":
            sched.actual_end_date = date.today()
        if payload.status == "PENDING":
            sched.actual_start_date = None
            sched.actual_end_date = None
            for later in stages:
                if later.stage_order > sched.stage_order:
                    later.status = "PENDING"
                    later.actual_start_date = None
                    later.actual_end_date = None
    for field in ["planned_start_date", "planned_end_date", "actual_start_date", "actual_end_date", "notes"]:
        val = getattr(payload, field)
        if val is not None:
            setattr(sched, field, val)
    db.flush()

    all_stages = db.query(PlantingSchedule).filter(PlantingSchedule.project_id == proj.id).all()
    done = sum(1 for s in all_stages if s.status == "COMPLETED")
    in_prog = sum(1 for s in all_stages if s.status == "IN_PROGRESS")
    proj.progress_percent = max(5, min(100, int(((done + 0.5 * in_prog) / max(1, len(all_stages))) * 100)))
    db.commit()
    return {"id": sched.id, "status": sched.status, "project_progress_percent": proj.progress_percent}


@router.post("/monitoring/{record_id}/resolution")
def advance_monitoring_resolution(
    record_id: str,
    payload: MonitoringResolutionUpdate,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    record = db.query(CropMonitoringRecord).filter(CropMonitoringRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Catatan monitoring tidak ditemukan.")
    _get_owned_project(db, record.project_id, current_user)
    next_stage = {"CHECK": "TREATMENT", "TREATMENT": "RECHECK", "RECHECK": "COMPLETED"}
    if record.resolution_stage not in next_stage or payload.completed_stage != record.resolution_stage:
        raise HTTPException(status_code=409, detail="Selesaikan langkah aktif secara berurutan.")

    record.resolution_history = list(record.resolution_history or []) + [{
        "stage": payload.completed_stage,
        "notes": payload.notes.strip(),
        "completed_at": utc_now().isoformat(),
    }]
    record.resolution_stage = next_stage[payload.completed_stage]
    db.flush()
    project = _get_owned_project(db, record.project_id, current_user)
    projection = get_project_financial_projection(db, project)
    if record.resolution_stage == "COMPLETED":
        active_risk_count = (
            db.query(CropMonitoringRecord)
            .filter(
                CropMonitoringRecord.project_id == project.id,
                CropMonitoringRecord.plant_condition.in_(["POTENTIAL_RISK", "NEEDS_ATTENTION"]),
                CropMonitoringRecord.resolution_stage != "COMPLETED",
            )
            .count()
        )
        if active_risk_count == 0 and project.status == "ISSUE_DETECTED":
            current_stage = (
                db.query(PlantingSchedule)
                .filter(PlantingSchedule.project_id == project.id, PlantingSchedule.status != "COMPLETED")
                .order_by(PlantingSchedule.stage_order.asc())
                .first()
            )
            project.status = {
                "Perencanaan": "PLANNING",
                "Persiapan Lahan": "LAND_PREP",
                "Penanaman": "PLANTING",
                "Vegetatif": "VEGETATIVE",
                "Pembungaan": "FLOWERING",
                "Pembuahan": "FRUITING",
                "Panen": "NEAR_HARVEST",
                "Pengiriman": "HARVESTED",
            }.get(current_stage.stage_name, "PLANNING") if current_stage else "PLANNING"
        record_harvest_estimate(
            db,
            project,
            estimated_yield_kg=projection["expected_yield_kg"],
            reason="Estimasi diperbarui setelah prosedur penanganan risiko selesai.",
            created_by="MONITORING_RESOLUTION",
        )
        push_notification(
            db,
            user_id=record.farmer_id,
            title=f"Penanganan risiko selesai: {project.name}",
            message=(
                f"Langkah pengecekan, pengobatan, dan pengecekan ulang telah dicatat. "
                f"Estimasi hasil kini {projection['expected_yield_kg']:.0f} kg dan laba bersih "
                f"{format_rupiah(projection['net_profit'])}."
            ),
            category="MONITORING_RISK",
            severity="SUCCESS",
            link_url=f"/cultivation/{project.id}",
        )
    log_audit(
        db,
        action="MONITORING_RESOLUTION_ADVANCED",
        entity_type="crop_monitoring_record",
        entity_id=record.id,
        user_id=current_user.id,
        details={"completed_stage": payload.completed_stage, "next_stage": record.resolution_stage},
    )
    db.commit()
    return {
        "id": record.id,
        "resolution_stage": record.resolution_stage,
        "resolution_history": record.resolution_history,
        "financials": projection,
    }


@router.post("/projects/{project_id}/monitoring", status_code=status.HTTP_201_CREATED)
def create_monitoring(
    project_id: str,
    payload: MonitoringCreate,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(db, project_id, current_user)
    old_fin = get_project_financial_projection(db, proj)
    risk_condition = payload.plant_condition in {"POTENTIAL_RISK", "NEEDS_ATTENTION"}
    impact_pct = 0.0
    if risk_condition:
        default_impact = -15.0 if payload.plant_condition == "POTENTIAL_RISK" else -5.0
        raw_impact = float(payload.yield_impact_pct or default_impact)
        impact_pct = raw_impact if raw_impact < 0 else -abs(raw_impact)
    rec = CropMonitoringRecord(
        project_id=proj.id,
        farmer_id=current_user.id,
        recorded_date=payload.recorded_date,
        growth_stage=payload.growth_stage,
        plant_condition=payload.plant_condition,
        weather_condition=payload.weather_condition,
        temperature_c=payload.temperature_c,
        humidity_pct=payload.humidity_pct,
        pest_or_disease=payload.pest_or_disease,
        notes=payload.notes,
        photo_url=payload.photo_url,
        recommended_action=build_monitoring_recommendation(payload.plant_condition, payload.pest_or_disease),
        yield_impact_pct=impact_pct,
        resolution_stage="CHECK" if risk_condition else "NOT_REQUIRED",
    )
    db.add(rec)

    # Auto-adjust harvest estimate, market price estimate, treatment guide & PO cancellation warning
    estimate_updated = False
    affected_pos_info = []
    if risk_condition:
        is_risk = payload.plant_condition == "POTENTIAL_RISK"
        failure_risk_pct = min(90, max(10, abs(round(impact_pct * 1.4))))

        old_yield = float(old_fin["expected_yield_kg"])
        new_yield = max(25.0, round(old_yield * (1 + impact_pct / 100.0), 1))

        price_shift_pct = 0.0
        adjusted_market_price = float(proj.target_price_per_kg)
        new_fin = get_project_financial_projection(
            db, proj, override_price_per_kg=adjusted_market_price, override_yield_kg=new_yield
        )
        new_date = (
            proj.estimated_harvest_date + timedelta(days=7 if is_risk else 3)
            if proj.estimated_harvest_date
            else None
        )
        if is_risk:
            proj.status = "ISSUE_DETECTED"

        issue_text = payload.pest_or_disease or "perubahan kondisi cuaca / pertumbuhan tanaman"
        treatment_steps = (
            "1) Isolasi sementara area tanaman terdampak & bersihkan daun rusak; "
            "2) Perbaiki drainase bedengan bila kelembapan tinggi (>80%); "
            "3) Aplikasikan pengendalian hayati/fungisida sesuai dosis anjuran label; "
            "4) Konsultasikan gejala lanjut ke penyuluh pertanian setempat (bukan diagnosis resmi)."
        )
        recheck_instruction = (
            "Lakukan pengecekan ulang dalam 2x24 jam (ambil foto perkembangan daun & hitung % tanaman terdampak)."
            if is_risk
            else "Lakukan pengecekan ulang dalam 3 hari kerja pada pagi hari."
        )

        record_harvest_estimate(
            db,
            proj,
            estimated_yield_kg=new_yield,
            estimated_date=new_date,
            confidence_level="RENDAH" if is_risk else "SEDANG",
            recommended_price_per_kg=adjusted_market_price,
            reason=f"Estimasi risiko {failure_risk_pct}% selama prosedur penanganan akibat: {issue_text}.",
            created_by="MONITORING_SYSTEM",
        )

        notif_msg = (
            f"Lokasi terdampak: {proj.farm.location_label if proj.farm else proj.name} | "
            f"Risiko gagal panen: ~{failure_risk_pct}% ({issue_text}).\n"
            f"• Harga target proyek (belum diubah): {format_rupiah(adjusted_market_price)}/kg; perubahan pasar hanya memakai feed harga terverifikasi.\n"
            f"• Perhitungan Ulang: Jumlah jual {old_yield:.0f} kg → {new_yield:.0f} kg | "
            f"Laba bersih {format_rupiah(old_fin['net_profit'])} → {format_rupiah(new_fin['net_profit'])} | "
            f"BEP baru {format_rupiah(new_fin['break_even_price'])}/kg.\n"
            f"• Arahan Pengecekan Ulang: {recheck_instruction}\n"
            f"• Prosedur Penanganan Awal: {treatment_steps}"
        )
        push_notification(
            db,
            user_id=current_user.id,
            title=f"{'⚠️ Risiko Panen & Harga Pasar' if is_risk else 'Perubahan Monitoring'}: {proj.name}",
            message=notif_msg,
            category="MONITORING_RISK",
            severity="RISK" if is_risk else "WARNING",
            link_url=f"/cultivation/{proj.id}",
        )

        # Notify & prepare HITL cancellation approval for active POs linked to affected project/location
        if is_risk:
            active_pos = (
                db.query(PurchaseOrder)
                .filter(
                    PurchaseOrder.project_id == proj.id,
                    PurchaseOrder.status.in_(["OFFERED", "NEGOTIATING", "ACCEPTED", "IN_CULTIVATION", "READY_FOR_HARVEST"]),
                )
                .all()
            )
            for po in active_pos:
                affected_pos_info.append(po.po_number)
                po_msg = (
                    f"PO {po.po_number} ({po.quantity_kg:.0f} kg {po.commodity}) berada pada lokasi terdampak "
                    f"({proj.farm.location_label if proj.farm else proj.name}) dengan risiko gagal panen ~{failure_risk_pct}% "
                    f"dan estimasi panen baru {new_yield:.0f} kg. Pertimbangkan pembatalan atau penyesuaian kuantitas/harga PO."
                )
                push_notification(
                    db,
                    user_id=current_user.id,
                    title=f"🚨 Peringatan Pembatalan PO Terdampak: {po.po_number}",
                    message=po_msg,
                    category="PO_CANCELLATION",
                    severity="RISK",
                    link_url="/ai-assistant",
                )
                if po.buyer_id and po.buyer_id != current_user.id:
                    push_notification(
                        db,
                        user_id=po.buyer_id,
                        title=f"🚨 Peringatan Risiko & Potensi Pembatalan PO {po.po_number}",
                        message=po_msg,
                        category="PO_CANCELLATION",
                        severity="RISK",
                        link_url="/purchase-orders",
                    )
                create_approval_request(
                    db,
                    conversation_id=None,
                    user=current_user,
                    action_type="cancel_purchase_order",
                    target_entity_type="purchase_order",
                    target_entity_id=po.id,
                    proposed_payload={
                        "po_number": po.po_number,
                        "reason": f"Lokasi budidaya terdampak risiko panen ~{failure_risk_pct}% ({issue_text}); estimasi panen turun menjadi {new_yield:.0f} kg.",
                    },
                    reasoning_summary=(
                        f"PO {po.po_number} terdampak risiko gagal panen pada {proj.name}. "
                        f"Perlu persetujuan manusia apakah PO ini akan dibatalkan atau tetap dilanjutkan dengan penyesuaian."
                    ),
                    financial_impact={
                        "gross_revenue": new_fin["gross_revenue"],
                        "total_costs": new_fin["total_costs"],
                        "net_profit": new_fin["net_profit"],
                        "profit_margin_pct": new_fin["profit_margin_pct"],
                    },
                    potential_risks=[
                        f"Risiko kekurangan pasokan ({new_yield:.0f} kg tersedia vs kebutuhan PO {po.quantity_kg:.0f} kg).",
                        "Pembatalan akan mengirim notifikasi resmi kepada pembeli.",
                    ],
                )
        estimate_updated = True

    log_audit(db, action="MONITORING_CREATED", entity_type="crop_monitoring_record", entity_id=rec.id, user_id=current_user.id)
    db.commit()
    return {
        "id": rec.id,
        "plant_condition": rec.plant_condition,
        "recommended_action": rec.recommended_action,
        "resolution_stage": rec.resolution_stage,
        "estimate_updated": estimate_updated,
        "affected_pos": affected_pos_info,
    }


@router.get("/projects/{project_id}/weather")
def get_project_weather(
    project_id: str,
    lat: Optional[float] = Query(default=None),
    lon: Optional[float] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(db, project_id, current_user)
    use_lat = lat if lat is not None else (proj.farm.latitude if proj.farm else None)
    use_lon = lon if lon is not None else (proj.farm.longitude if proj.farm else None)
    return fetch_weather_for_location(
        proj.farm.location_label if proj.farm else "Bogor",
        proj.farm.city or "Bogor" if proj.farm else "Bogor",
        lat=use_lat,
        lon=use_lon,
    )
