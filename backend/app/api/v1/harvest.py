import csv
import io
import math
from datetime import datetime, time, timedelta, timezone
from typing import Any, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.constants import COST_CATEGORIES, PO_STATUS_LABELS, PROJECT_STATUS_LABELS
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import (
    CultivationProject,
    DeliveryRecord,
    Farm,
    FinancialReport,
    HarvestRecord,
    Notification,
    OperationalCost,
    PurchaseOrder,
    User,
)
from app.schemas.schemas import (
    DeliveryConfirmRequest,
    DeliveryCreate,
    HarvestCreate,
    ReportGenerateRequest,
)
from app.services.audit_service import log_audit, push_notification
from app.services.finance_service import get_project_financial_projection
from app.services.report_export import build_pdf, build_xlsx
from app.utils.formatters import utc_now


class TrackingUpdateRequest(BaseModel):
    current_lat: float = Field(ge=-90, le=90)
    current_lng: float = Field(ge=-180, le=180)
    accuracy_m: Optional[float] = Field(default=None, gt=0, le=100_000)
    status: Optional[Literal["PICKED_UP", "IN_TRANSIT", "NEAR_DESTINATION", "DELIVERED"]] = None
    checkpoint_title: Optional[str] = "Pembaruan Lokasi GPS Kurir"
    note: Optional[str] = None
    progress_pct: Optional[int] = Field(default=None, ge=0, le=100)


def _datetime_utc_iso(value: Optional[datetime]) -> Optional[str]:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def _estimate_route(origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float, dispatch_date):
    lat1, lat2 = math.radians(origin_lat), math.radians(dest_lat)
    dlat = lat2 - lat1
    dlng = math.radians(dest_lng - origin_lng)
    haversine = 2 * 6371 * math.asin(
        math.sqrt(math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2)
    )
    estimated_road_km = round(haversine * 1.3, 1)
    duration = timedelta(hours=estimated_road_km / 35, minutes=30)
    now = utc_now()
    departure = (
        now
        if dispatch_date == now.date() and now.time().replace(tzinfo=None) > time(hour=8)
        else datetime.combine(dispatch_date, time(hour=8), tzinfo=timezone.utc)
    )
    arrival = departure + duration
    return estimated_road_km, arrival


EXPEDITION_ROUTE_STEPS = [
    {"status": "IN_TRANSIT", "title": "Paket Diambil dari Lahan", "lat": -6.5579, "lng": 106.7263, "pct": 25, "desc": "Kurir telah memuat hasil panen segar dari kebun."},
    {"status": "IN_TRANSIT", "title": "Transit Tol Jagorawi (Cibinong)", "lat": -6.4825, "lng": 106.8542, "pct": 55, "desc": "Kendaraan melaju stabil menuju Jakarta Timur."},
    {"status": "NEAR_DESTINATION", "title": "Mendekati Pasar Induk Kramat Jati", "lat": -6.3189, "lng": 106.8675, "pct": 85, "desc": "Estimasi tiba dalam 15–25 menit."},
    {"status": "DELIVERED", "title": "Tiba di Lokasi Pembeli", "lat": -6.2718, "lng": 106.8660, "pct": 100, "desc": "Menunggu konfirmasi penerimaan barang oleh pembeli."},
]

router = APIRouter(tags=["Harvest, Delivery, Reports & Notifications"])


# ---------- HARVEST & DELIVERY ----------
@router.get("/harvest/records")
def list_harvest_records(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(HarvestRecord)
    if current_user.role == "FARMER":
        q = q.filter(HarvestRecord.farmer_id == current_user.id)
    elif current_user.role == "BUYER":
        buyer_po_ids = db.query(PurchaseOrder.id).filter(PurchaseOrder.buyer_id == current_user.id)
        q = q.filter(HarvestRecord.purchase_order_id.in_(buyer_po_ids))
    rows = q.order_by(HarvestRecord.harvest_date.desc()).all()
    results = []
    for r in rows:
        proj = db.query(CultivationProject).filter(CultivationProject.id == r.project_id).first()
        po = db.query(PurchaseOrder).filter(PurchaseOrder.id == r.purchase_order_id).first() if r.purchase_order_id else None
        results.append(
            {
                "id": r.id,
                "project_id": r.project_id,
                "project_name": proj.name if proj else "-",
                "purchase_order_id": r.purchase_order_id,
                "po_number": po.po_number if po else None,
                "harvest_date": r.harvest_date.isoformat(),
                "estimated_yield_kg": proj.estimated_yield_kg if proj else 0,
                "actual_quantity_kg": r.actual_quantity_kg,
                "quality_grade": r.quality_grade,
                "rejected_quantity_kg": r.rejected_quantity_kg,
                "notes": r.notes,
                "photo_url": r.photo_url,
            }
        )
    return results


@router.post("/harvest/records", status_code=status.HTTP_201_CREATED)
def create_harvest_record(
    payload: HarvestCreate,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    proj = db.query(CultivationProject).filter(CultivationProject.id == payload.project_id).first()
    if not proj or (current_user.role == "FARMER" and proj.farmer_id != current_user.id):
        raise HTTPException(status_code=404, detail="Proyek budidaya tidak ditemukan.")

    rec = HarvestRecord(
        project_id=proj.id,
        purchase_order_id=payload.purchase_order_id,
        farmer_id=current_user.id,
        harvest_date=payload.harvest_date,
        actual_quantity_kg=payload.actual_quantity_kg,
        quality_grade=payload.quality_grade,
        rejected_quantity_kg=payload.rejected_quantity_kg,
        photo_url=payload.photo_url,
        notes=payload.notes,
    )
    db.add(rec)
    proj.actual_yield_kg = payload.actual_quantity_kg
    proj.actual_harvest_date = payload.harvest_date
    proj.status = "HARVESTED"
    proj.progress_percent = 92

    if payload.purchase_order_id:
        po = db.query(PurchaseOrder).filter(PurchaseOrder.id == payload.purchase_order_id).first()
        if po and po.status in {"ACCEPTED", "IN_CULTIVATION"}:
            po.status = "READY_FOR_HARVEST"

    log_audit(db, action="HARVEST_RECORDED", entity_type="harvest_record", entity_id=rec.id, user_id=current_user.id)
    db.commit()
    return {"id": rec.id, "project_id": proj.id, "actual_quantity_kg": rec.actual_quantity_kg}


@router.get("/harvest/deliveries")
def list_deliveries(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(DeliveryRecord)
    if current_user.role == "FARMER":
        q = q.filter(DeliveryRecord.farmer_id == current_user.id)
    elif current_user.role == "BUYER":
        q = q.filter(DeliveryRecord.buyer_id == current_user.id)
    rows = q.order_by(DeliveryRecord.created_at.desc()).all()
    out = []
    for d in rows:
        po = db.query(PurchaseOrder).filter(PurchaseOrder.id == d.purchase_order_id).first()
        default_events = [
            {
                "status": "PREPARING",
                "title": "Pesanan Dikemas di Lahan",
                "description": "Hasil panen disortasi dan siap diserahkan ke kurir.",
                "lat": d.origin_lat or -6.5579,
                "lng": d.origin_lng or 106.7263,
                "timestamp": d.created_at.isoformat() if d.created_at else utc_now().isoformat(),
            }
        ]
        if d.status == "CONFIRMED":
            default_events.append(
                {
                    "status": "CONFIRMED",
                    "title": "Diterima & Dikonfirmasi Pembeli",
                    "description": d.buyer_confirmation_notes or "Barang diterima baik.",
                    "lat": d.dest_lat or -6.2718,
                    "lng": d.dest_lng or 106.8660,
                    "timestamp": d.confirmed_at.isoformat() if d.confirmed_at else utc_now().isoformat(),
                }
            )
        out.append(
            {
                "id": d.id,
                "purchase_order_id": d.purchase_order_id,
                "po_number": po.po_number if po else "-",
                "commodity": po.commodity if po else "-",
                "quantity_kg": po.quantity_kg if po else 0,
                "delivery_location": po.delivery_location if po else "-",
                "courier_provider": d.courier_provider,
                "courier_name": d.courier_name or "Dedi Kurniawan",
                "courier_phone": d.courier_phone or "0812-3456-7890",
                "tracking_code": d.tracking_code,
                "dispatch_date": d.dispatch_date.isoformat(),
                "estimated_arrival": d.estimated_arrival.isoformat() if d.estimated_arrival else None,
                "estimated_arrival_at": _datetime_utc_iso(d.estimated_arrival_at),
                "route_distance_km": d.route_distance_km,
                "route_source": d.route_source,
                "status": d.status,
                "origin_lat": d.origin_lat or -6.5579,
                "origin_lng": d.origin_lng or 106.7263,
                "current_lat": d.current_lat or -6.5579,
                "current_lng": d.current_lng or 106.7263,
                "dest_lat": d.dest_lat or -6.2718,
                "dest_lng": d.dest_lng or 106.8660,
                "progress_pct": 100 if d.status == "CONFIRMED" else (d.progress_pct or 15),
                "tracking_events": d.tracking_events if d.tracking_events else default_events,
                "farmer_notes": d.farmer_notes,
                "buyer_confirmation_notes": d.buyer_confirmation_notes,
                "confirmed_at": d.confirmed_at.isoformat() if d.confirmed_at else None,
            }
        )
    return out


@router.post("/harvest/deliveries", status_code=status.HTTP_201_CREATED)
def create_delivery(
    payload: DeliveryCreate,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == payload.purchase_order_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order tidak ditemukan.")
    if current_user.role == "FARMER" and po.farmer_id not in {None, current_user.id}:
        raise HTTPException(status_code=403, detail="PO ini ditujukan kepada petani lain.")
    if po.status not in {"ACCEPTED", "IN_CULTIVATION", "READY_FOR_HARVEST"}:
        raise HTTPException(status_code=409, detail="Pengiriman hanya dapat dibuat untuk PO yang disepakati.")
    farm = db.query(Farm).filter(Farm.farmer_id == current_user.id).first()
    origin_lat = farm.latitude if (farm and farm.latitude) else -6.5579
    origin_lng = farm.longitude if (farm and farm.longitude) else 106.7263
    dest_lat = (
        payload.destination_latitude
        if payload.destination_latitude is not None
        else po.delivery_latitude if po.delivery_latitude is not None else -6.2718
    )
    dest_lng = (
        payload.destination_longitude
        if payload.destination_longitude is not None
        else po.delivery_longitude if po.delivery_longitude is not None else 106.8660
    )
    route_distance_km, estimated_arrival_at = _estimate_route(
        origin_lat, origin_lng, dest_lat, dest_lng, payload.dispatch_date
    )

    now_iso = utc_now().isoformat()
    delivery = DeliveryRecord(
        harvest_record_id=payload.harvest_record_id,
        purchase_order_id=po.id,
        farmer_id=current_user.id,
        buyer_id=po.buyer_id,
        courier_provider=payload.courier_provider,
        courier_name="Dedi Kurniawan",
        courier_phone="0812-3456-7890",
        tracking_code=payload.tracking_code or f"PGK-{payload.dispatch_date.strftime('%Y%m%d')}-01",
        dispatch_date=payload.dispatch_date,
        estimated_arrival=payload.estimated_arrival or estimated_arrival_at.date(),
        estimated_arrival_at=estimated_arrival_at,
        status="IN_TRANSIT",
        origin_lat=origin_lat,
        origin_lng=origin_lng,
        current_lat=origin_lat,
        current_lng=origin_lng,
        dest_lat=dest_lat,
        dest_lng=dest_lng,
        route_distance_km=route_distance_km,
        route_source="Estimasi lokal (jarak jalan ~1,3x garis lurus; 35 km/jam)",
        progress_pct=20,
        tracking_events=[
            {
                "status": "PREPARING",
                "title": "Pesanan Siap & Disortasi di Lahan",
                "description": f"Kemasan {po.commodity} siap dijemput dari {farm.location_label if farm else 'lahan petani'}.",
                "lat": origin_lat,
                "lng": origin_lng,
                "timestamp": now_iso,
            },
            {
                "status": "PICKED_UP",
                "title": f"Dijemput oleh {payload.courier_provider}",
                "description": "Pengiriman dimulai. Aktifkan GPS perangkat di halaman Panen & Kirim untuk membagikan posisi terkini.",
                "lat": origin_lat,
                "lng": origin_lng,
                "timestamp": now_iso,
            },
        ],
        photo_url=payload.photo_url,
        farmer_notes=payload.farmer_notes,
    )
    if po.farmer_id is None:
        po.farmer_id = current_user.id
    db.add(delivery)
    po.status = "IN_DELIVERY"
    push_notification(
        db,
        user_id=po.buyer_id,
        title=f"🚚 Pengiriman Dimulai: {po.po_number}",
        message=f"Pesanan dikirim melalui {delivery.courier_provider} (Resi: {delivery.tracking_code}). Posisi GPS akan diperbarui setelah petani mengaktifkan pelacakan dari perangkatnya.",
        category="DELIVERY",
        severity="INFO",
        link_url="/harvest",
    )
    log_audit(db, action="DELIVERY_DISPATCHED", entity_type="delivery_record", entity_id=delivery.id, user_id=current_user.id)
    db.commit()
    return {
        "id": delivery.id,
        "tracking_code": delivery.tracking_code,
        "status": delivery.status,
        "route_distance_km": delivery.route_distance_km,
        "estimated_arrival_at": _datetime_utc_iso(delivery.estimated_arrival_at),
        "route_source": delivery.route_source,
    }


@router.post("/harvest/deliveries/{delivery_id}/tracking")
def update_delivery_tracking(
    delivery_id: str,
    payload: TrackingUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    delivery = db.query(DeliveryRecord).filter(DeliveryRecord.id == delivery_id).first()
    if not delivery:
        raise HTTPException(status_code=404, detail="Data pengiriman tidak ditemukan.")
    _require_tracking_access(delivery, current_user)
    if delivery.status == "CONFIRMED":
        raise HTTPException(status_code=409, detail="Pengiriman yang sudah dikonfirmasi tidak dapat diperbarui.")
    if delivery.status == "DELIVERED":
        raise HTTPException(status_code=409, detail="Pengiriman sudah tiba; tunggu konfirmasi penerimaan pembeli.")
    if payload.status:
        status_order = {"PICKED_UP": 1, "IN_TRANSIT": 2, "NEAR_DESTINATION": 3, "DELIVERED": 4}
        current_order = status_order.get(delivery.status, 0)
        if status_order[payload.status] < current_order:
            raise HTTPException(status_code=409, detail="Status pelacakan tidak dapat mundur.")
        delivery.status = payload.status
    delivery.current_lat = payload.current_lat
    delivery.current_lng = payload.current_lng
    remaining_km, _ = _estimate_route(
        payload.current_lat, payload.current_lng,
        float(delivery.dest_lat or -6.2718), float(delivery.dest_lng or 106.8660),
        utc_now().date(),
    )
    remaining_eta = utc_now() + timedelta(hours=remaining_km / 35, minutes=30)
    if payload.status == "DELIVERED":
        remaining_eta = utc_now()
        remaining_km = 0.0
    delivery.route_distance_km = remaining_km
    delivery.estimated_arrival_at = remaining_eta
    delivery.estimated_arrival = remaining_eta.date()
    delivery.route_source = "Estimasi lokal diperbarui dari GPS; rute berkendara dapat dibuka di peta."
    if payload.progress_pct is not None:
        delivery.progress_pct = max(delivery.progress_pct, max(0, min(100, payload.progress_pct)))
    if payload.status == "DELIVERED":
        delivery.progress_pct = 100
    events = list(delivery.tracking_events or [])
    received_at = utc_now()
    events.append(
        {
            "status": delivery.status,
            "title": payload.checkpoint_title or "Pembaruan GPS Real-Time",
            "description": payload.note or f"Posisi kurir: {payload.current_lat:.4f}, {payload.current_lng:.4f}",
            "lat": payload.current_lat,
            "lng": payload.current_lng,
            "accuracy_m": payload.accuracy_m,
            "location_source": "DEVICE_GPS",
            "timestamp": received_at.isoformat(),
        }
    )
    delivery.tracking_events = events[-500:]
    db.commit()
    return {
        "id": delivery.id,
        "status": delivery.status,
        "progress_pct": delivery.progress_pct,
        "route_distance_km": delivery.route_distance_km,
        "estimated_arrival_at": _datetime_utc_iso(delivery.estimated_arrival_at),
        "last_location_at": received_at.isoformat(),
        "last_location_accuracy_m": payload.accuracy_m,
        "tracking_events": events,
    }


@router.post("/harvest/deliveries/{delivery_id}/simulate-step")
def simulate_delivery_step(
    delivery_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Advance expedition courier GPS checkpoint along route for live demonstration."""
    delivery = db.query(DeliveryRecord).filter(DeliveryRecord.id == delivery_id).first()
    if not delivery:
        raise HTTPException(status_code=404, detail="Data pengiriman tidak ditemukan.")
    _require_tracking_access(delivery, current_user)
    if delivery.status == "CONFIRMED":
        return {"id": delivery.id, "status": "CONFIRMED", "progress_pct": 100, "message": "Pengiriman sudah selesai."}

    cur_pct = delivery.progress_pct or 15
    next_step = next((s for s in EXPEDITION_ROUTE_STEPS if s["pct"] > cur_pct), EXPEDITION_ROUTE_STEPS[-1])
    delivery.current_lat = next_step["lat"]
    delivery.current_lng = next_step["lng"]
    delivery.status = next_step["status"]
    delivery.progress_pct = next_step["pct"]
    events = list(delivery.tracking_events or [])
    events.append(
        {
            "status": next_step["status"],
            "title": next_step["title"],
            "description": next_step["desc"],
            "lat": next_step["lat"],
            "lng": next_step["lng"],
            "timestamp": utc_now().isoformat(),
        }
    )
    delivery.tracking_events = events[-500:]
    db.commit()
    return {"id": delivery.id, "status": delivery.status, "progress_pct": delivery.progress_pct, "step": next_step}


def _require_tracking_access(delivery: DeliveryRecord, actor: User) -> None:
    if actor.role != "ADMIN" and delivery.farmer_id != actor.id:
        raise HTTPException(status_code=403, detail="Hanya petani pengirim atau admin yang dapat memperbarui pelacakan.")


@router.post("/harvest/deliveries/{delivery_id}/confirm")
def confirm_delivery(
    delivery_id: str,
    payload: DeliveryConfirmRequest,
    current_user: User = Depends(require_roles("BUYER", "ADMIN")),
    db: Session = Depends(get_db),
):
    delivery = db.query(DeliveryRecord).filter(DeliveryRecord.id == delivery_id).first()
    if not delivery:
        raise HTTPException(status_code=404, detail="Data pengiriman tidak ditemukan.")
    if current_user.role == "BUYER" and delivery.buyer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Anda tidak berwenang mengonfirmasi pengiriman ini.")
    if delivery.status == "CONFIRMED":
        raise HTTPException(status_code=409, detail="Pengiriman ini sudah dikonfirmasi sebelumnya.")

    now = utc_now()
    delivery.status = "CONFIRMED"
    delivery.confirmed_at = now
    delivery.actual_arrival = now.date()
    delivery.buyer_confirmation_notes = payload.buyer_confirmation_notes or "Barang diterima dalam kondisi baik dan lengkap."

    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == delivery.purchase_order_id).first()
    if po:
        po.status = "COMPLETED"
        if po.project_id:
            proj = db.query(CultivationProject).filter(CultivationProject.id == po.project_id).first()
            if proj:
                proj.status = "COMPLETED"
                proj.progress_percent = 100

    push_notification(
        db,
        user_id=delivery.farmer_id,
        title="Penerimaan Panen Dikonfirmasi!",
        message=f"Pembeli telah mengonfirmasi penerimaan untuk PO {po.po_number if po else '-'}. Transaksi selesai.",
        category="DELIVERY",
        severity="SUCCESS",
        link_url="/reports",
    )
    log_audit(db, action="DELIVERY_CONFIRMED", entity_type="delivery_record", entity_id=delivery.id, user_id=current_user.id)
    db.commit()
    return {"id": delivery.id, "status": delivery.status, "po_status": po.status if po else None}


# ---------- REPORTS ----------
@router.get("/reports/analytics")
def reports_analytics(
    project_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pq = db.query(CultivationProject)
    if current_user.role == "FARMER":
        pq = pq.filter(CultivationProject.farmer_id == current_user.id)
    elif current_user.role == "BUYER":
        pq = pq.filter(CultivationProject.id == "__buyer_has_no_projects__")
    if project_id and project_id != "ALL":
        pq = pq.filter(CultivationProject.id == project_id)
    projects = pq.order_by(CultivationProject.created_at.asc()).all()

    project_perf = []
    yield_comp = []
    for p in projects:
        fin = get_project_financial_projection(db, p)
        project_perf.append(
            {
                "project_id": p.id,
                "name": p.name,
                "short_name": p.name.split("—")[-1].strip() if "—" in p.name else p.name[:18],
                "total_costs": fin["total_costs"],
                "gross_revenue": fin["gross_revenue"],
                "net_profit": fin["net_profit"],
                "margin_pct": fin["profit_margin_pct"],
                "break_even_price": fin["break_even_price"],
            }
        )
        yield_comp.append(
            {
                "name": p.name.split("—")[-1].strip() if "—" in p.name else p.name[:18],
                "estimasi_kg": p.estimated_yield_kg,
                "aktual_kg": p.actual_yield_kg or 0,
            }
        )

    cq = db.query(OperationalCost)
    if current_user.role == "FARMER":
        cq = cq.filter(OperationalCost.farmer_id == current_user.id)
    elif current_user.role == "BUYER":
        cq = cq.filter(OperationalCost.id == "__buyer_has_no_operational_costs__")
    if project_id and project_id != "ALL":
        cq = cq.filter(OperationalCost.project_id == project_id)
    costs = cq.all()
    cat_map: dict[str, float] = {}
    for c in costs:
        label = COST_CATEGORIES.get(c.category, c.category)
        cat_map[label] = round(cat_map.get(label, 0.0) + c.amount, 2)
    cost_by_category = [{"category": k, "amount": v} for k, v in sorted(cat_map.items(), key=lambda x: x[1], reverse=True)]

    pos_q = db.query(PurchaseOrder)
    if current_user.role == "FARMER":
        pos_q = pos_q.filter((PurchaseOrder.farmer_id == current_user.id) | (PurchaseOrder.farmer_id.is_(None)))
    elif current_user.role == "BUYER":
        pos_q = pos_q.filter(PurchaseOrder.buyer_id == current_user.id)
    all_pos = pos_q.all()
    fulfilled = sum(1 for p in all_pos if p.status == "COMPLETED")
    po_fulfillment_pct = round((fulfilled / len(all_pos)) * 100, 1) if all_pos else 0.0

    snapshots = (
        db.query(FinancialReport)
        .filter(FinancialReport.farmer_id == current_user.id)
        .order_by(FinancialReport.generated_at.desc())
        .limit(10)
        .all()
    ) if current_user.role in {"FARMER", "ADMIN"} else []

    buyer_orders = []
    buyer_deliveries = []
    if current_user.role == "BUYER":
        for po in all_pos:
            farmer = db.query(User).filter(User.id == po.farmer_id).first() if po.farmer_id else None
            buyer_orders.append({
                "id": po.id,
                "po_number": po.po_number,
                "commodity": po.commodity,
                "quantity_kg": po.quantity_kg,
                "price_per_kg": po.agreed_price_per_kg or po.offered_price_per_kg,
                "total_value": po.total_value,
                "status": po.status,
                "farmer_name": farmer.full_name if farmer else "Menunggu penjual",
                "delivery_location": po.delivery_location,
                "expected_delivery_date": po.expected_delivery_date.isoformat() if po.expected_delivery_date else None,
            })
        deliveries = db.query(DeliveryRecord).filter(DeliveryRecord.buyer_id == current_user.id).all()
        buyer_deliveries = [
            {"id": d.id, "status": d.status, "estimated_arrival": _datetime_utc_iso(d.estimated_arrival_at)}
            for d in deliveries
        ]

    return {
        "role": current_user.role,
        "buyer_orders": buyer_orders,
        "buyer_deliveries": buyer_deliveries,
        "project_performance": project_perf,
        "yield_comparison": yield_comp,
        "cost_by_category": cost_by_category,
        "po_fulfillment": {
            "total_pos": len(all_pos),
            "completed_pos": fulfilled,
            "fulfillment_rate_pct": po_fulfillment_pct,
        },
        "snapshots": [
            {
                "id": s.id,
                "report_type": s.report_type,
                "period_label": s.period_label,
                "total_costs": s.total_costs,
                "gross_revenue": s.gross_revenue,
                "net_profit": s.net_profit,
                "profit_margin_pct": s.profit_margin_pct,
                "break_even_price": s.break_even_price,
                "harvest_quantity_kg": s.harvest_quantity_kg,
                "generated_at": s.generated_at.isoformat(),
            }
            for s in snapshots
        ],
    }


@router.post("/reports/generate", status_code=status.HTTP_201_CREATED)
def generate_report_snapshot(
    payload: ReportGenerateRequest,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    pq = db.query(CultivationProject).filter(CultivationProject.farmer_id == current_user.id)
    if payload.project_id:
        proj = pq.filter(CultivationProject.id == payload.project_id).first()
        if not proj:
            raise HTTPException(status_code=404, detail="Proyek tidak ditemukan.")
        fin = get_project_financial_projection(db, proj)
        total_costs = fin["total_costs"]
        gross_revenue = fin["gross_revenue"]
        net_profit = fin["net_profit"]
        margin = fin["profit_margin_pct"]
        bep = fin["break_even_price"]
        qty = fin["expected_yield_kg"]
    else:
        projects = pq.all()
        total_costs = 0.0
        gross_revenue = 0.0
        qty = 0.0
        for p in projects:
            f = get_project_financial_projection(db, p)
            total_costs += f["total_costs"]
            gross_revenue += f["gross_revenue"]
            qty += f["expected_yield_kg"]
        net_profit = round(gross_revenue - total_costs, 2)
        margin = round((net_profit / gross_revenue) * 100, 2) if gross_revenue > 0 else 0.0
        bep = round(total_costs / qty, 2) if qty > 0 else 0.0

    snap = FinancialReport(
        farmer_id=current_user.id,
        project_id=payload.project_id,
        report_type=payload.report_type,
        period_label=payload.period_label,
        total_costs=round(total_costs, 2),
        gross_revenue=round(gross_revenue, 2),
        net_profit=net_profit,
        profit_margin_pct=margin,
        break_even_price=bep,
        harvest_quantity_kg=round(qty, 2),
    )
    db.add(snap)
    db.commit()
    return {"id": snap.id, "period_label": snap.period_label, "net_profit": snap.net_profit}


def _report_export_data(db: Session, current_user: User, project_id: Optional[str] = None):
    if current_user.role == "BUYER":
        orders = (
            db.query(PurchaseOrder)
            .filter(PurchaseOrder.buyer_id == current_user.id)
            .order_by(PurchaseOrder.created_at.desc())
            .all()
        )
        headers = ["Nomor PO", "Komoditas", "Jumlah (kg)", "Harga (Rp/kg)", "Nilai (Rp)", "Status", "Petani", "Lokasi Kirim", "Target Kirim"]
        rows = []
        for po in orders:
            farmer = db.query(User).filter(User.id == po.farmer_id).first() if po.farmer_id else None
            rows.append([
                po.po_number, po.commodity, po.quantity_kg,
                po.agreed_price_per_kg or po.offered_price_per_kg, po.total_value,
                PO_STATUS_LABELS.get(po.status, po.status), farmer.full_name if farmer else "Menunggu penjual",
                po.delivery_location, po.expected_delivery_date.isoformat() if po.expected_delivery_date else "-",
            ])
        return headers, rows, 4, "Nilai Purchase Order"

    projects_query = db.query(CultivationProject)
    if current_user.role == "FARMER":
        projects_query = projects_query.filter(CultivationProject.farmer_id == current_user.id)
    if project_id and project_id != "ALL":
        projects_query = projects_query.filter(CultivationProject.id == project_id)
    projects = projects_query.order_by(CultivationProject.created_at.asc()).all()
    headers = ["Nama Proyek", "Komoditas", "Luas (ha)", "Total Biaya (Rp)", "Estimasi/Aktual Panen (kg)", "Harga Impas BEP (Rp/kg)", "Pendapatan Kotor (Rp)", "Estimasi Laba Bersih (Rp)", "Margin (%)", "Status"]
    rows = []
    for project in projects:
        fin = get_project_financial_projection(db, project)
        rows.append([
            project.name, project.commodity, project.area_hectares, round(fin["total_costs"]),
            fin["expected_yield_kg"], round(fin["break_even_price"]), round(fin["gross_revenue"]),
            round(fin["net_profit"]), fin["profit_margin_pct"], project.status,
        ])
    return headers, rows, 7, "Laba Bersih per Proyek"


@router.get("/reports/export/csv")
def export_reports_csv(
    project_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    headers, rows, _, _ = _report_export_data(db, current_user, project_id)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="laporan-panganku.csv"'},
    )


@router.get("/reports/export/xlsx")
def export_reports_xlsx(
    project_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    headers, rows, chart_column, chart_title = _report_export_data(db, current_user, project_id)
    return Response(
        content=build_xlsx(headers, rows, chart_title, chart_column),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="laporan-panganku.xlsx"'},
    )


@router.get("/reports/export/pdf")
def export_reports_pdf(
    project_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, raw_rows, chart_column, _ = _report_export_data(db, current_user, project_id)
    generated_at = utc_now().strftime("%d-%m-%Y %H:%M UTC")

    def format_number(value: Any, decimals: int = 1) -> str:
        return f"{float(value or 0):,.{decimals}f}".replace(",", "\0").replace(".", ",").replace("\0", ".")

    def format_currency(value: Any) -> str:
        return "Rp " + format_number(value, 0)

    if current_user.role == "BUYER":
        rows = [
            [
                row[0],
                row[1],
                format_number(row[2]),
                format_currency(row[3]),
                format_currency(row[4]),
                row[5],
                row[6],
                row[7],
                row[8],
            ]
            for row in raw_rows
        ]
        total_value = sum(float(row[4] or 0) for row in raw_rows)
        total_quantity = sum(float(row[2] or 0) for row in raw_rows)
        completed_count = sum(1 for row in raw_rows if row[5] == PO_STATUS_LABELS.get("COMPLETED", "COMPLETED"))
        completion_rate = completed_count / len(raw_rows) * 100 if raw_rows else 0
        summary = [
            ("Total Purchase Order", str(len(raw_rows))),
            ("Nilai Total PO", format_currency(total_value)),
            ("Total Volume", f"{format_number(total_quantity)} kg"),
            ("PO Selesai", f"{completed_count} ({completion_rate:.1f}%)"),
        ]
        sorted_orders = sorted(raw_rows, key=lambda row: float(row[4] or 0), reverse=True)
        chart_data = [(str(row[0]), [float(row[4] or 0)]) for row in sorted_orders[:6]]
        statuses: dict[str, float] = {}
        for row in raw_rows:
            statuses[str(row[5])] = statuses.get(str(row[5]), 0) + 1
        breakdown = sorted(statuses.items(), key=lambda item: item[1], reverse=True)
        pdf_title = "Laporan Pembelian & Pengadaan"
        subtitle = f"Pembeli: {current_user.full_name} | Cakupan: seluruh Purchase Order akun"
        pdf_headers = [
            "Nomor PO", "Komoditas", "Jumlah (kg)", "Harga (Rp/kg)", "Nilai PO (Rp)",
            "Status", "Pemasok", "Tujuan Kirim", "Target Kirim",
        ]
        column_widths = [80, 80, 62, 85, 90, 76, 93, 125, 103]
        numeric_columns = {2, 3, 4}
        chart_series = [("Nilai PO", (0.25, 0.55, 0.68))]
        breakdown_title = "Status Purchase Order"
        breakdown_format = "count"
        footer_note = "Nilai merujuk pada Purchase Order yang tercatat di akun pembeli."
    else:
        rows = [
            [
                row[0],
                row[1],
                f"{format_number(row[2], 2)} ha",
                f"{format_number(row[4])} kg",
                format_currency(row[3]),
                format_currency(row[5]),
                format_currency(row[6]),
                format_currency(row[7]),
                f"{format_number(row[8])}%",
                PROJECT_STATUS_LABELS.get(str(row[9]), str(row[9])),
            ]
            for row in raw_rows
        ]
        total_costs = sum(float(row[3] or 0) for row in raw_rows)
        gross_revenue = sum(float(row[6] or 0) for row in raw_rows)
        net_profit = sum(float(row[7] or 0) for row in raw_rows)
        total_yield = sum(float(row[4] or 0) for row in raw_rows)
        profit_margin = net_profit / gross_revenue * 100 if gross_revenue else 0
        summary = [
            ("Total Biaya Operasional", format_currency(total_costs)),
            ("Pendapatan Kotor", format_currency(gross_revenue)),
            ("Estimasi Laba Bersih", format_currency(net_profit)),
            ("Margin Laba", f"{profit_margin:.1f}%"),
        ]
        sorted_projects = sorted(raw_rows, key=lambda row: float(row[6] or 0), reverse=True)
        chart_data = [
            (str(row[0]), [float(row[3] or 0), float(row[6] or 0)])
            for row in sorted_projects[:6]
        ]

        cost_query = db.query(OperationalCost)
        if current_user.role == "FARMER":
            cost_query = cost_query.filter(OperationalCost.farmer_id == current_user.id)
        if project_id and project_id != "ALL":
            cost_query = cost_query.filter(OperationalCost.project_id == project_id)
        category_totals: dict[str, float] = {}
        for cost in cost_query.all():
            category = COST_CATEGORIES.get(cost.category, cost.category)
            category_totals[category] = category_totals.get(category, 0) + cost.amount
        breakdown = sorted(category_totals.items(), key=lambda item: item[1], reverse=True)
        pdf_title = "Laporan Keuangan Usaha Tani"
        scope = "Semua proyek" if not project_id or project_id == "ALL" else str(raw_rows[0][0]) if raw_rows else "Proyek terpilih"
        subtitle = f"Petani: {current_user.full_name} | Cakupan: {scope} | Total panen: {format_number(total_yield)} kg"
        pdf_headers = [
            "Proyek", "Komoditas", "Luas", "Panen (kg)", "Biaya (Rp)", "BEP (Rp/kg)",
            "Pendapatan (Rp)", "Laba Bersih (Rp)", "Margin", "Status",
        ]
        column_widths = [130, 75, 42, 65, 82, 76, 90, 95, 52, 87]
        numeric_columns = {2, 3, 4, 5, 6, 7, 8}
        chart_series = [
            ("Biaya", (0.21, 0.39, 0.47)),
            ("Pendapatan", (0.45, 0.70, 0.42)),
        ]
        breakdown_title = "Komposisi Biaya"
        breakdown_format = "currency"
        footer_note = "Berdasarkan biaya tercatat dan proyeksi usaha. Nilai estimasi bukan laporan audit."

    return Response(
        content=build_pdf(
            pdf_headers,
            rows,
            pdf_title,
            chart_column,
            subtitle=subtitle,
            generated_at=generated_at,
            summary=summary,
            chart_series=chart_series,
            chart_data=chart_data,
            breakdown_title=breakdown_title,
            breakdown=breakdown,
            breakdown_format=breakdown_format,
            column_widths=column_widths,
            numeric_columns=numeric_columns,
            footer_note=footer_note,
        ),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="laporan-panganku.pdf"'},
    )


# ---------- NOTIFICATIONS ----------
@router.get("/notifications")
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "severity": n.severity,
            "link_url": n.link_url,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.patch("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == current_user.id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notifikasi tidak ditemukan.")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/notifications/read-all")
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(Notification.user_id == current_user.id, Notification.is_read.is_(False)).update({"is_read": True})
    db.commit()
    return {"updated": True}
