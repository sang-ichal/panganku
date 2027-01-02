from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.constants import PO_STATUS_LABELS, PROJECT_STATUS_LABELS
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.integrations.weather import fetch_weather_for_location
from app.models.entities import (
    ApprovalRequest,
    CultivationProject,
    DeliveryRecord,
    Farm,
    Notification,
    OperationalCost,
    PurchaseOrder,
    User,
)
from app.schemas.schemas import FarmCreate
from app.services.finance_service import get_project_financial_projection

router = APIRouter(tags=["Dashboard & Farms"])


class GpsUpdatePayload(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    location_label: Optional[str] = None


@router.get("/dashboard/summary")
def dashboard_summary(
    lat: Optional[float] = Query(default=None),
    lon: Optional[float] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "BUYER":
        pos = db.query(PurchaseOrder).filter(PurchaseOrder.buyer_id == current_user.id).order_by(PurchaseOrder.created_at.desc()).all()
        active_pos = [p for p in pos if p.status not in {"COMPLETED", "REJECTED"}]
        completed_pos = [p for p in pos if p.status == "COMPLETED"]
        deliveries = db.query(DeliveryRecord).filter(DeliveryRecord.buyer_id == current_user.id).all()
        total_commitment = sum(p.total_value for p in pos if p.status != "REJECTED")
        notifications = (
            db.query(Notification)
            .filter(Notification.user_id == current_user.id)
            .order_by(Notification.created_at.desc())
            .limit(5)
            .all()
        )
        return {
            "role": "BUYER",
            "user_name": current_user.full_name,
            "kpis": {
                "total_po": len(pos),
                "active_po_count": len(active_pos),
                "completed_po_count": len(completed_pos),
                "pending_deliveries": sum(1 for d in deliveries if d.status in {"PREPARING", "IN_TRANSIT", "DELIVERED"}),
                "total_purchase_value": round(total_commitment, 2),
                "total_volume_kg": round(sum(p.quantity_kg for p in pos if p.status != "REJECTED"), 2),
            },
            "recent_pos": [
                {
                    "id": p.id,
                    "po_number": p.po_number,
                    "commodity": p.commodity,
                    "quantity_kg": p.quantity_kg,
                    "offered_price_per_kg": p.offered_price_per_kg,
                    "total_value": p.total_value,
                    "status": p.status,
                    "status_label": PO_STATUS_LABELS.get(p.status, p.status),
                }
                for p in pos[:5]
            ],
            "notifications": [
                {
                    "id": n.id,
                    "title": n.title,
                    "message": n.message,
                    "severity": n.severity,
                    "is_read": n.is_read,
                    "link_url": n.link_url,
                    "created_at": n.created_at.isoformat(),
                }
                for n in notifications
            ],
            "pending_approvals_count": db.query(ApprovalRequest).filter(
                ApprovalRequest.user_id == current_user.id, ApprovalRequest.status == "PENDING"
            ).count(),
            "weather": fetch_weather_for_location("Jakarta Timur & Bogor", "Bogor", lat=lat, lon=lon),
        }

    # FARMER dashboard
    farms = db.query(Farm).filter(Farm.farmer_id == current_user.id).all()
    projects = db.query(CultivationProject).filter(CultivationProject.farmer_id == current_user.id).order_by(CultivationProject.created_at.desc()).all()
    active_projects = [p for p in projects if p.status != "COMPLETED"]
    costs = db.query(OperationalCost).filter(OperationalCost.farmer_id == current_user.id).all()

    total_area_ha = round(sum(f.area_hectares for f in farms), 2)
    total_costs = round(sum(c.amount for c in costs), 2)
    est_revenue = 0.0
    project_cards = []
    chart_data = []

    for p in projects:
        proj_fin = get_project_financial_projection(db, p)
        if p.status != "COMPLETED":
            est_revenue += proj_fin["gross_revenue"]
        else:
            est_revenue += proj_fin["gross_revenue"]
        project_cards.append(
            {
                "id": p.id,
                "name": p.name,
                "commodity": p.commodity,
                "area_hectares": p.area_hectares,
                "status": p.status,
                "status_label": PROJECT_STATUS_LABELS.get(p.status, p.status),
                "progress_percent": p.progress_percent,
                "estimated_harvest_date": p.estimated_harvest_date.isoformat() if p.estimated_harvest_date else None,
                "estimated_yield_kg": p.estimated_yield_kg,
                "net_profit": proj_fin["net_profit"],
                "total_costs": proj_fin["total_costs"],
            }
        )
        chart_data.append(
            {
                "name": p.name.split("—")[-1].strip() if "—" in p.name else p.name[:16],
                "biaya": round(proj_fin["total_costs"]),
                "pendapatan": round(proj_fin["gross_revenue"]),
                "keuntungan": round(proj_fin["net_profit"]),
            }
        )

    est_profit = round(est_revenue - total_costs, 2)
    active_pos = (
        db.query(PurchaseOrder)
        .filter(
            (PurchaseOrder.farmer_id == current_user.id) | (PurchaseOrder.farmer_id.is_(None)),
            PurchaseOrder.status.in_(["OFFERED", "NEGOTIATING", "ACCEPTED", "IN_CULTIVATION", "READY_FOR_HARVEST", "IN_DELIVERY"]),
        )
        .order_by(PurchaseOrder.created_at.desc())
        .all()
    )
    pending_approvals = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.user_id == current_user.id, ApprovalRequest.status == "PENDING")
        .count()
    )
    notifications = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    )
    loc_label = farms[0].location_label if farms else "Dramaga, Kab. Bogor"
    city_label = farms[0].city or "Bogor" if farms else "Bogor"
    farm_lat = lat if lat is not None else (farms[0].latitude if farms else None)
    farm_lon = lon if lon is not None else (farms[0].longitude if farms else None)

    return {
        "role": "FARMER",
        "user_name": current_user.full_name,
        "kpis": {
            "total_active_land_ha": total_area_ha,
            "active_projects_count": len(active_projects),
            "total_operational_costs": total_costs,
            "estimated_revenue": round(est_revenue, 2),
            "estimated_net_profit": est_profit,
            "active_po_count": len(active_pos),
        },
        "projects": project_cards,
        "finance_chart": chart_data,
        "active_pos": [
            {
                "id": p.id,
                "po_number": p.po_number,
                "commodity": p.commodity,
                "quantity_kg": p.quantity_kg,
                "offered_price_per_kg": p.offered_price_per_kg,
                "total_value": p.total_value,
                "status": p.status,
                "status_label": PO_STATUS_LABELS.get(p.status, p.status),
                "expected_delivery_date": p.expected_delivery_date.isoformat() if p.expected_delivery_date else None,
            }
            for p in active_pos[:5]
        ],
        "pending_approvals_count": pending_approvals,
        "unread_notifications_count": db.query(Notification).filter(
            Notification.user_id == current_user.id, Notification.is_read.is_(False)
        ).count(),
        "notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "severity": n.severity,
                "is_read": n.is_read,
                "link_url": n.link_url,
                "created_at": n.created_at.isoformat(),
            }
            for n in notifications
        ],
        "weather": fetch_weather_for_location(loc_label, city_label, lat=farm_lat, lon=farm_lon),
    }


@router.post("/farms/gps")
def update_farmer_gps(
    payload: GpsUpdatePayload,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    farm = (
        db.query(Farm)
        .filter(Farm.farmer_id == current_user.id)
        .order_by(Farm.created_at.asc())
        .first()
    )
    if not farm:
        raise HTTPException(
            status_code=409,
            detail="Tambahkan data lahan terlebih dahulu sebelum mengaktifkan pelacakan GPS.",
        )
    weather = fetch_weather_for_location(
        payload.location_label or farm.location_label,
        farm.city or "Bogor",
        lat=payload.latitude,
        lon=payload.longitude,
    )
    return {
        "updated_farms": 0,
        "location_saved": False,
        "latitude": payload.latitude,
        "longitude": payload.longitude,
        "weather": weather,
    }


@router.get("/farms/weather")
def get_weather_for_device_location(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    farm = (
        db.query(Farm)
        .filter(Farm.farmer_id == current_user.id)
        .order_by(Farm.created_at.asc())
        .first()
    )
    if not farm:
        raise HTTPException(
            status_code=409,
            detail="Tambahkan data lahan terlebih dahulu untuk melihat referensi cuaca.",
        )
    weather = fetch_weather_for_location(
        farm.location_label,
        farm.city or "Bogor",
        lat=lat,
        lon=lon,
    )
    return {"weather": weather, "latitude": lat, "longitude": lon}


@router.get("/farms")
def list_farms(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    farms = db.query(Farm).filter(Farm.farmer_id == current_user.id).order_by(Farm.created_at.desc()).all()
    return [
        {
            "id": f.id,
            "name": f.name,
            "location_label": f.location_label,
            "province": f.province,
            "city": f.city,
            "area_hectares": f.area_hectares,
            "soil_type": f.soil_type,
            "irrigation_type": f.irrigation_type,
        }
        for f in farms
    ]


@router.post("/farms", status_code=status.HTTP_201_CREATED)
def create_farm(
    payload: FarmCreate,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    farm = Farm(
        farmer_id=current_user.id,
        name=payload.name,
        location_label=payload.location_label,
        province=payload.province,
        city=payload.city,
        area_hectares=payload.area_hectares,
        soil_type=payload.soil_type,
        irrigation_type=payload.irrigation_type,
        is_demo=current_user.is_demo,
    )
    db.add(farm)
    db.commit()
    return {"id": farm.id, "name": farm.name, "area_hectares": farm.area_hectares, "location_label": farm.location_label}
