"""24 real schema-validated backend tools for AGRONOVA AI Agent."""
from datetime import date, timedelta
from typing import Any, Callable, Optional
from sqlalchemy.orm import Session

from app.core.constants import INDONESIAN_COMMODITIES, PO_STATUS_LABELS, PROJECT_STATUS_LABELS
from app.integrations.market_prices import get_market_price_summary, search_agriculture_news
from app.integrations.weather import fetch_weather_for_location
from app.models.entities import (
    CropMonitoringRecord,
    CultivationProject,
    DeliveryRecord,
    FinancialReport,
    HarvestRecord,
    PurchaseOrder,
    User,
)
from app.services.cultivation_service import (
    build_monitoring_recommendation,
    record_harvest_estimate,
)
from app.services.finance_service import (
    compute_financial_metrics,
    get_project_cost_breakdown,
    get_project_financial_projection,
)


def _get_accessible_project(db: Session, user: User, project_id: Optional[str] = None) -> Optional[CultivationProject]:
    q = db.query(CultivationProject)
    if user.role == "FARMER":
        q = q.filter(CultivationProject.farmer_id == user.id)
    elif user.role == "BUYER":
        q = q.filter(CultivationProject.id == "__buyer_has_no_cultivation_projects__")
    if project_id:
        return q.filter(CultivationProject.id == project_id).first()
    return q.filter(CultivationProject.status != "COMPLETED").order_by(CultivationProject.created_at.asc()).first()


def _get_accessible_po(db: Session, user: User, po_id: Optional[str] = None, po_number: Optional[str] = None) -> Optional[PurchaseOrder]:
    q = db.query(PurchaseOrder)
    if user.role == "FARMER":
        q = q.filter((PurchaseOrder.farmer_id == user.id) | (PurchaseOrder.farmer_id.is_(None)))
    elif user.role == "BUYER":
        q = q.filter(PurchaseOrder.buyer_id == user.id)
    if po_id:
        return q.filter(PurchaseOrder.id == po_id).first()
    if po_number:
        return q.filter(PurchaseOrder.po_number.ilike(po_number)).first()
    return q.filter(PurchaseOrder.status.in_(["OFFERED", "NEGOTIATING"])).order_by(PurchaseOrder.created_at.desc()).first()


# ---------- FINANCIAL TOOLS ----------
def tool_get_operational_costs(db: Session, user: User, project_id: Optional[str] = None) -> dict[str, Any]:
    proj = _get_accessible_project(db, user, project_id)
    if not proj:
        return {"error": "Proyek budidaya tidak ditemukan."}
    data = get_project_cost_breakdown(db, proj.id)
    return {
        "project_id": proj.id,
        "project_name": proj.name,
        "total_costs": data["total_costs"],
        "item_count": data["item_count"],
        "breakdown": data["breakdown"],
    }


def tool_calculate_revenue(db: Session, user: User, quantity_kg: float, price_per_kg: float) -> dict[str, Any]:
    revenue = round(max(0.0, float(quantity_kg)) * max(0.0, float(price_per_kg)), 2)
    return {"quantity_kg": float(quantity_kg), "price_per_kg": float(price_per_kg), "gross_revenue": revenue}


def tool_calculate_net_profit(
    db: Session,
    user: User,
    total_costs: float,
    quantity_kg: float,
    price_per_kg: float,
) -> dict[str, Any]:
    return compute_financial_metrics(total_costs=total_costs, expected_yield_kg=quantity_kg, selling_price_per_kg=price_per_kg)


def tool_calculate_break_even_price(
    db: Session,
    user: User,
    project_id: Optional[str] = None,
    expected_yield_kg: Optional[float] = None,
) -> dict[str, Any]:
    proj = _get_accessible_project(db, user, project_id)
    if not proj:
        return {"error": "Proyek budidaya tidak ditemukan."}
    cost_data = get_project_cost_breakdown(db, proj.id)
    qty = float(expected_yield_kg or proj.estimated_yield_kg)
    bep = round(cost_data["total_costs"] / qty, 2) if qty > 0 else 0.0
    return {
        "project_name": proj.name,
        "total_costs": cost_data["total_costs"],
        "expected_yield_kg": qty,
        "break_even_price_per_kg": bep,
    }


def tool_generate_financial_projection(
    db: Session,
    user: User,
    project_id: Optional[str] = None,
    override_price_per_kg: Optional[float] = None,
    override_yield_kg: Optional[float] = None,
) -> dict[str, Any]:
    proj = _get_accessible_project(db, user, project_id)
    if not proj:
        return {"error": "Proyek budidaya tidak ditemukan."}
    return get_project_financial_projection(
        db,
        proj,
        override_price_per_kg=override_price_per_kg,
        override_yield_kg=override_yield_kg,
    )


# ---------- CULTIVATION TOOLS ----------
def tool_get_cultivation_project(db: Session, user: User, project_id: Optional[str] = None) -> dict[str, Any]:
    if project_id:
        proj = _get_accessible_project(db, user, project_id)
        if not proj:
            return {"error": "Proyek budidaya tidak ditemukan."}
        return {
            "id": proj.id,
            "name": proj.name,
            "commodity": proj.commodity,
            "variety": proj.variety,
            "area_hectares": proj.area_hectares,
            "planting_date": proj.planting_date.isoformat() if proj.planting_date else None,
            "estimated_harvest_date": proj.estimated_harvest_date.isoformat() if proj.estimated_harvest_date else None,
            "estimated_yield_kg": proj.estimated_yield_kg,
            "target_price_per_kg": proj.target_price_per_kg,
            "status": proj.status,
            "status_label": PROJECT_STATUS_LABELS.get(proj.status, proj.status),
            "progress_percent": proj.progress_percent,
        }

    q = db.query(CultivationProject)
    if user.role == "FARMER":
        q = q.filter(CultivationProject.farmer_id == user.id)
    elif user.role == "BUYER":
        q = q.filter(CultivationProject.id == "__buyer_has_no_cultivation_projects__")
    projects = q.order_by(CultivationProject.created_at.desc()).all()
    return {
        "count": len(projects),
        "projects": [
            {
                "id": p.id,
                "name": p.name,
                "commodity": p.commodity,
                "status": p.status,
                "status_label": PROJECT_STATUS_LABELS.get(p.status, p.status),
                "area_hectares": p.area_hectares,
                "estimated_yield_kg": p.estimated_yield_kg,
                "actual_yield_kg": p.actual_yield_kg,
                "target_price_per_kg": p.target_price_per_kg,
                "estimated_harvest_date": p.estimated_harvest_date.isoformat() if p.estimated_harvest_date else None,
                "progress_percent": p.progress_percent,
            }
            for p in projects
        ],
    }


def tool_get_monitoring_history(db: Session, user: User, project_id: Optional[str] = None) -> dict[str, Any]:
    proj = _get_accessible_project(db, user, project_id)
    if not proj:
        return {"error": "Proyek budidaya tidak ditemukan."}
    records = (
        db.query(CropMonitoringRecord)
        .filter(CropMonitoringRecord.project_id == proj.id)
        .order_by(CropMonitoringRecord.recorded_date.desc())
        .limit(10)
        .all()
    )
    return {
        "project_name": proj.name,
        "count": len(records),
        "records": [
            {
                "recorded_date": r.recorded_date.isoformat(),
                "growth_stage": r.growth_stage,
                "plant_condition": r.plant_condition,
                "weather_condition": r.weather_condition,
                "humidity_pct": r.humidity_pct,
                "pest_or_disease": r.pest_or_disease,
                "yield_impact_pct": r.yield_impact_pct,
                "notes": r.notes,
                "recommended_action": r.recommended_action,
            }
            for r in records
        ],
    }


def tool_create_monitoring_record(
    db: Session,
    user: User,
    project_id: Optional[str] = None,
    plant_condition: str = "NEEDS_ATTENTION",
    growth_stage: str = "Pembungaan",
    notes: str = "Laporan dibuat melalui AGRONOVA AI",
    pest_or_disease: Optional[str] = None,
) -> dict[str, Any]:
    proj = _get_accessible_project(db, user, project_id)
    if not proj:
        return {"error": "Proyek budidaya tidak ditemukan."}
    rec = CropMonitoringRecord(
        project_id=proj.id,
        farmer_id=proj.farmer_id,
        recorded_date=date.today(),
        growth_stage=growth_stage,
        plant_condition=plant_condition,
        pest_or_disease=pest_or_disease,
        notes=notes,
        recommended_action=build_monitoring_recommendation(plant_condition, pest_or_disease),
    )
    db.add(rec)
    db.flush()
    return {"id": rec.id, "project_name": proj.name, "plant_condition": plant_condition, "recommended_action": rec.recommended_action}


def tool_estimate_harvest_period(db: Session, user: User, project_id: Optional[str] = None, delay_days: int = 0) -> dict[str, Any]:
    proj = _get_accessible_project(db, user, project_id)
    if not proj:
        return {"error": "Proyek budidaya tidak ditemukan."}
    base_date = proj.estimated_harvest_date or ((proj.planting_date or date.today()) + timedelta(days=84))
    adjusted_date = base_date + timedelta(days=int(delay_days or 0))
    linked_pos = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.project_id == proj.id, PurchaseOrder.status.in_(["OFFERED", "NEGOTIATING", "ACCEPTED", "IN_CULTIVATION"]))
        .all()
    )
    impacts = []
    for po in linked_pos:
        if po.expected_delivery_date:
            buffer_days = (po.expected_delivery_date - adjusted_date).days
            impacts.append(
                {
                    "po_number": po.po_number,
                    "expected_delivery_date": po.expected_delivery_date.isoformat(),
                    "buffer_days": buffer_days,
                    "risk": "TINGGI" if buffer_days < 0 else ("SEDANG" if buffer_days <= 3 else "RENDAH"),
                }
            )
    return {
        "project_name": proj.name,
        "planting_date": proj.planting_date.isoformat() if proj.planting_date else None,
        "original_estimated_harvest_date": base_date.isoformat(),
        "adjusted_estimated_harvest_date": adjusted_date.isoformat(),
        "delay_days": int(delay_days or 0),
        "po_impacts": impacts,
    }


def tool_update_harvest_estimate(
    db: Session,
    user: User,
    project_id: Optional[str] = None,
    estimated_yield_kg: Optional[float] = None,
    reason: str = "Penyesuaian estimasi oleh AGRONOVA AI",
) -> dict[str, Any]:
    proj = _get_accessible_project(db, user, project_id)
    if not proj:
        return {"error": "Proyek budidaya tidak ditemukan."}
    new_yield = float(estimated_yield_kg or proj.estimated_yield_kg)
    est = record_harvest_estimate(
        db,
        proj,
        estimated_yield_kg=new_yield,
        reason=reason,
        created_by="AI_AGENT",
    )
    return {
        "estimate_id": est.id,
        "project_name": proj.name,
        "estimated_yield_kg": est.estimated_yield_kg,
        "estimated_revenue": est.estimated_revenue,
        "estimated_profit": est.estimated_profit,
    }


# ---------- MARKET TOOLS ----------
def tool_get_market_prices(db: Session, user: User, commodity: Optional[str] = None) -> dict[str, Any]:
    target_commodity = commodity or "Cabai Merah Keriting"
    prices = get_market_price_summary(db, commodity=target_commodity)
    latest = [p for p in prices if p["data_type"] != "HISTORICAL"][:5]
    avg_price = round(sum(p["price_per_kg"] for p in latest) / len(latest), 2) if latest else 0.0
    if avg_price <= 0:
        catalog_item = next(
            (
                item
                for item in INDONESIAN_COMMODITIES
                if item["name"].casefold() in target_commodity.casefold()
                or target_commodity.casefold() in item["name"].casefold()
            ),
            None,
        )
        if catalog_item:
            avg_price = float(catalog_item["default_price"])
            latest = [
                {
                    "commodity": catalog_item["name"],
                    "variety": catalog_item["default_variety"],
                    "location": "Referensi Nasional",
                    "price_per_kg": avg_price,
                    "unit": "kg",
                    "source": "Referensi Simulasi PANGANKU",
                    "data_type": "SAMPLE",
                }
            ]
    return {
        "commodity": latest[0]["commodity"] if latest else target_commodity,
        "average_price_per_kg": avg_price,
        "data_type": latest[0]["data_type"] if latest else "SAMPLE",
        "source": latest[0]["source"] if latest else "Tidak tersedia",
        "records": latest,
    }


def tool_search_agriculture_news(
    db: Session,
    user: User,
    query: str,
    commodity: Optional[str] = None,
) -> dict[str, Any]:
    search_query = commodity or query
    return search_agriculture_news(search_query)


def tool_get_weather_context(db: Session, user: User, project_id: Optional[str] = None) -> dict[str, Any]:
    project = _get_accessible_project(db, user, project_id)
    if project:
        farm = project.farm
        location_label = farm.location_label if farm else project.name
        city = farm.city if farm else "Bogor"
        lat = farm.latitude if farm else None
        lon = farm.longitude if farm else None
    else:
        location_label = "Indonesia"
        city = "Bogor"
        lat = None
        lon = None
    return fetch_weather_for_location(
        location_label=location_label,
        city=city,
        lat=lat,
        lon=lon,
    )


def tool_compare_market_prices(db: Session, user: User, offered_price_per_kg: float, commodity: Optional[str] = None) -> dict[str, Any]:
    mkt = tool_get_market_prices(db, user, commodity=commodity)
    avg = mkt["average_price_per_kg"]
    diff = round(float(offered_price_per_kg) - avg, 2)
    diff_pct = round((diff / avg) * 100, 2) if avg > 0 else 0.0
    assessment = (
        "DI_ATAS_PASAR" if diff > 0 else ("SETARA_PASAR" if diff == 0 else "DI_BAWAH_PASAR")
    )
    return {
        "commodity": mkt["commodity"],
        "offered_price_per_kg": float(offered_price_per_kg),
        "market_average_price_per_kg": avg,
        "difference_per_kg": diff,
        "difference_pct": diff_pct,
        "assessment": assessment,
        "data_type": mkt["data_type"],
        "source": mkt["source"],
    }


def tool_get_available_buyer_offers(db: Session, user: User) -> dict[str, Any]:
    offers = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.status.in_(["OFFERED", "NEGOTIATING"]))
        .order_by(PurchaseOrder.created_at.desc())
        .limit(10)
        .all()
    )
    return {
        "count": len(offers),
        "offers": [
            {
                "id": o.id,
                "po_number": o.po_number,
                "commodity": o.commodity,
                "quantity_kg": o.quantity_kg,
                "offered_price_per_kg": o.offered_price_per_kg,
                "total_value": o.total_value,
                "delivery_location": o.delivery_location,
                "status": o.status,
            }
            for o in offers
        ],
    }


# ---------- PURCHASE ORDER TOOLS ----------
def tool_get_purchase_orders(
    db: Session,
    user: User,
    po_id: Optional[str] = None,
    po_number: Optional[str] = None,
) -> dict[str, Any]:
    if po_id or po_number:
        po = _get_accessible_po(db, user, po_id=po_id, po_number=po_number)
        if not po:
            return {"error": "Purchase Order tidak ditemukan."}
        return {
            "id": po.id,
            "po_number": po.po_number,
            "commodity": po.commodity,
            "variety": po.variety,
            "quantity_kg": po.quantity_kg,
            "offered_price_per_kg": po.offered_price_per_kg,
            "agreed_price_per_kg": po.agreed_price_per_kg,
            "total_value": po.total_value,
            "delivery_location": po.delivery_location,
            "delivery_method": po.delivery_method,
            "expected_delivery_date": po.expected_delivery_date.isoformat() if po.expected_delivery_date else None,
            "status": po.status,
            "status_label": PO_STATUS_LABELS.get(po.status, po.status),
            "project_id": po.project_id,
        }
    q = db.query(PurchaseOrder)
    if user.role == "FARMER":
        q = q.filter((PurchaseOrder.farmer_id == user.id) | (PurchaseOrder.farmer_id.is_(None)))
    elif user.role == "BUYER":
        q = q.filter(PurchaseOrder.buyer_id == user.id)
    rows = q.order_by(PurchaseOrder.created_at.desc()).limit(10).all()
    return {
        "count": len(rows),
        "purchase_orders": [
            {
                "id": r.id,
                "po_number": r.po_number,
                "commodity": r.commodity,
                "quantity_kg": r.quantity_kg,
                "offered_price_per_kg": r.offered_price_per_kg,
                "total_value": r.total_value,
                "status": r.status,
                "status_label": PO_STATUS_LABELS.get(r.status, r.status),
            }
            for r in rows
        ],
    }


def _approval_placeholder(action_name: str):
    def _fn(db: Session, user: User, **kwargs) -> dict[str, Any]:
        return {
            "requires_human_approval": True,
            "action_type": action_name,
            "proposed_payload": kwargs,
            "message": f"Aksi '{action_name}' ditahan oleh gerbang Human-in-the-Loop dan menunggu persetujuan pengguna.",
        }
    return _fn


# ---------- DELIVERY & REPORT TOOLS ----------
def tool_get_harvest_records(db: Session, user: User, project_id: Optional[str] = None) -> dict[str, Any]:
    q = db.query(HarvestRecord)
    if user.role == "FARMER":
        q = q.filter(HarvestRecord.farmer_id == user.id)
    if project_id:
        q = q.filter(HarvestRecord.project_id == project_id)
    rows = q.order_by(HarvestRecord.harvest_date.desc()).limit(10).all()
    return {
        "count": len(rows),
        "records": [
            {
                "id": r.id,
                "project_id": r.project_id,
                "harvest_date": r.harvest_date.isoformat(),
                "actual_quantity_kg": r.actual_quantity_kg,
                "quality_grade": r.quality_grade,
                "rejected_quantity_kg": r.rejected_quantity_kg,
            }
            for r in rows
        ],
    }


def tool_generate_project_report(db: Session, user: User, project_id: Optional[str] = None) -> dict[str, Any]:
    proj = _get_accessible_project(db, user, project_id)
    if not proj:
        return {"error": "Proyek tidak ditemukan."}
    fin = get_project_financial_projection(db, proj)
    return {"report_type": "PROJECT_SUMMARY", **fin, "status": PROJECT_STATUS_LABELS.get(proj.status, proj.status)}


def tool_generate_financial_report(db: Session, user: User, project_id: Optional[str] = None) -> dict[str, Any]:
    proj = _get_accessible_project(db, user, project_id)
    if not proj:
        return {"error": "Proyek tidak ditemukan."}
    fin = get_project_financial_projection(db, proj)
    snap = FinancialReport(
        farmer_id=proj.farmer_id,
        project_id=proj.id,
        report_type="AI_GENERATED",
        period_label=f"Analisis AI — {date.today().isoformat()}",
        total_costs=fin["total_costs"],
        gross_revenue=fin["gross_revenue"],
        net_profit=fin["net_profit"],
        profit_margin_pct=fin["profit_margin_pct"],
        break_even_price=fin["break_even_price"],
        harvest_quantity_kg=fin["expected_yield_kg"],
        summary_json={"generated_by": "AGRONOVA_AI", "project_name": proj.name},
    )
    db.add(snap)
    db.flush()
    return {"report_id": snap.id, "saved": True, **fin}


# ---------- REGISTRY OF ALL AGENT TOOLS ----------
TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    "get_operational_costs": {"fn": tool_get_operational_costs, "category": "FINANCE", "requires_approval": False, "description": "Mengambil rincian dan total biaya operasional proyek."},
    "calculate_revenue": {"fn": tool_calculate_revenue, "category": "FINANCE", "requires_approval": False, "description": "Menghitung pendapatan kotor berdasarkan kuantitas dan harga jual."},
    "calculate_net_profit": {"fn": tool_calculate_net_profit, "category": "FINANCE", "requires_approval": False, "description": "Menghitung laba bersih, margin, ROI, dan status profitabilitas."},
    "calculate_break_even_price": {"fn": tool_calculate_break_even_price, "category": "FINANCE", "requires_approval": False, "description": "Menghitung harga impas (break-even) per kilogram."},
    "generate_financial_projection": {"fn": tool_generate_financial_projection, "category": "FINANCE", "requires_approval": False, "description": "Membuat proyeksi keuangan proyek budidaya."},
    "get_cultivation_project": {"fn": tool_get_cultivation_project, "category": "CULTIVATION", "requires_approval": False, "description": "Mengambil informasi detail proyek budidaya atau seluruh proyek."},
    "get_monitoring_history": {"fn": tool_get_monitoring_history, "category": "CULTIVATION", "requires_approval": False, "description": "Mengambil riwayat monitoring kondisi tanaman terbaru."},
    "create_monitoring_record": {"fn": tool_create_monitoring_record, "category": "CULTIVATION", "requires_approval": False, "description": "Mencatat observasi kondisi tanaman baru."},
    "estimate_harvest_period": {"fn": tool_estimate_harvest_period, "category": "CULTIVATION", "requires_approval": False, "description": "Memperkirakan tanggal panen dan dampak keterlambatan terhadap PO."},
    "update_harvest_estimate": {"fn": tool_update_harvest_estimate, "category": "CULTIVATION", "requires_approval": False, "description": "Memperbarui snapshot estimasi hasil panen."},
    "get_market_prices": {"fn": tool_get_market_prices, "category": "MARKET", "requires_approval": False, "description": "Mengambil harga pasar terbaru beserta sumber dan jenis data."},
    "search_agriculture_news": {"fn": tool_search_agriculture_news, "category": "EXTERNAL", "requires_approval": False, "description": "Mencari berita pertanian dan pangan terkini dari Google News RSS Indonesia."},
    "get_weather_context": {"fn": tool_get_weather_context, "category": "WEATHER", "requires_approval": False, "description": "Mengambil prakiraan cuaca BMKG terkini untuk lokasi proyek atau area pertanian."},
    "compare_market_prices": {"fn": tool_compare_market_prices, "category": "MARKET", "requires_approval": False, "description": "Membandingkan harga penawaran PO dengan rata-rata harga pasar."},
    "get_available_buyer_offers": {"fn": tool_get_available_buyer_offers, "category": "MARKET", "requires_approval": False, "description": "Mengambil daftar penawaran pembeli yang sedang terbuka."},
    "get_purchase_orders": {"fn": tool_get_purchase_orders, "category": "PO", "requires_approval": False, "description": "Mengambil detail Purchase Order milik pengguna."},
    "prepare_counteroffer": {"fn": _approval_placeholder("prepare_counteroffer"), "category": "PO", "requires_approval": True, "description": "Menyiapkan penawaran balik (counteroffer) PO dengan persetujuan manusia."},
    "accept_purchase_order": {"fn": _approval_placeholder("accept_purchase_order"), "category": "PO", "requires_approval": True, "description": "Menerima PO dan menerbitkan kesepakatan dengan persetujuan manusia."},
    "reject_purchase_order": {"fn": _approval_placeholder("reject_purchase_order"), "category": "PO", "requires_approval": True, "description": "Menolak PO dengan persetujuan manusia."},
    "update_purchase_order_terms": {"fn": _approval_placeholder("update_purchase_order_terms"), "category": "PO", "requires_approval": True, "description": "Mengubah syarat kesepakatan PO dengan persetujuan manusia."},
    "get_harvest_records": {"fn": tool_get_harvest_records, "category": "DELIVERY", "requires_approval": False, "description": "Mengambil catatan realisasi panen."},
    "create_harvest_record": {"fn": _approval_placeholder("create_harvest_record"), "category": "DELIVERY", "requires_approval": True, "description": "Mencatat panen aktual dengan persetujuan manusia."},
    "prepare_delivery": {"fn": _approval_placeholder("prepare_delivery"), "category": "DELIVERY", "requires_approval": True, "description": "Menyiapkan pengiriman ke pembeli dengan persetujuan manusia."},
    "confirm_delivery": {"fn": _approval_placeholder("confirm_delivery"), "category": "DELIVERY", "requires_approval": True, "description": "Mengonfirmasi penerimaan barang dengan persetujuan manusia."},
    "generate_project_report": {"fn": tool_generate_project_report, "category": "REPORT", "requires_approval": False, "description": "Menyusun ringkasan kinerja proyek."},
    "generate_financial_report": {"fn": tool_generate_financial_report, "category": "REPORT", "requires_approval": False, "description": "Menyimpan snapshot laporan keuangan proyek ke database."},
}


def execute_tool(db: Session, user: User, tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
    spec = TOOL_REGISTRY.get(tool_name)
    if not spec:
        raise ValueError(f"Tool '{tool_name}' tidak terdaftar.")
    fn: Callable = spec["fn"]
    return fn(db, user, **tool_input)


def list_tool_schemas() -> list[dict[str, Any]]:
    return [
        {
            "name": name,
            "category": spec["category"],
            "description": spec["description"],
            "requires_approval": spec["requires_approval"],
        }
        for name, spec in TOOL_REGISTRY.items()
    ]
