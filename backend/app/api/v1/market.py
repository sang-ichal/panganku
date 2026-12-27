from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.constants import PO_STATUS_LABELS
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.core.config import get_settings
from app.integrations.market_prices import (
    MarketFeedError,
    get_market_price_summary,
    refresh_live_market_prices,
)
from app.models.entities import (
    BuyerProfile,
    CultivationProject,
    Negotiation,
    PurchaseOrder,
    PurchaseOrderItem,
    TransactionAgreement,
    User,
)
from app.schemas.schemas import (
    POActionRequest,
    POCreate,
    PONegotiateRequest,
    POStatusUpdateRequest,
)
from app.services.audit_service import log_audit, push_notification
from app.services.finance_service import get_project_financial_projection
from app.services.market_monitor import notify_market_price_changes
from app.utils.formatters import utc_now
from app.services.po_service import (
    accept_purchase_order_tx,
    reject_purchase_order_tx,
    submit_counteroffer_tx,
    validate_po_transition,
)

router = APIRouter(tags=["Marketplace & Purchase Orders"])
settings = get_settings()


def _require_po_access(po: PurchaseOrder, actor: User) -> None:
    if actor.role == "ADMIN":
        return
    if actor.role == "BUYER" and po.buyer_id == actor.id:
        return
    if actor.role == "FARMER" and (
        po.farmer_id == actor.id
        or (po.farmer_id is None and po.status in {"OFFERED", "NEGOTIATING"})
    ):
        return
    raise HTTPException(status_code=403, detail="Anda tidak memiliki akses ke Purchase Order ini.")


def _serialize_po(db: Session, po: PurchaseOrder, include_details: bool = False) -> dict:
    buyer = db.query(User).filter(User.id == po.buyer_id).first()
    buyer_profile = db.query(BuyerProfile).filter(BuyerProfile.user_id == po.buyer_id).first()
    farmer = db.query(User).filter(User.id == po.farmer_id).first() if po.farmer_id else None
    project = db.query(CultivationProject).filter(CultivationProject.id == po.project_id).first() if po.project_id else None

    base = {
        "id": po.id,
        "po_number": po.po_number,
        "buyer_id": po.buyer_id,
        "buyer_name": buyer_profile.company_name if buyer_profile else (buyer.full_name if buyer else "-"),
        "buyer_city": buyer_profile.city if buyer_profile else "-",
        "farmer_id": po.farmer_id,
        "farmer_name": farmer.full_name if farmer else "Terbuka untuk Petani",
        "project_id": po.project_id,
        "project_name": project.name if project else None,
        "commodity": po.commodity,
        "variety": po.variety,
        "quantity_kg": po.quantity_kg,
        "offered_price_per_kg": po.offered_price_per_kg,
        "agreed_price_per_kg": po.agreed_price_per_kg,
        "total_value": po.total_value,
        "quality_spec": po.quality_spec,
        "delivery_location": po.delivery_location,
        "delivery_latitude": po.delivery_latitude,
        "delivery_longitude": po.delivery_longitude,
        "delivery_method": po.delivery_method,
        "expected_delivery_date": po.expected_delivery_date.isoformat() if po.expected_delivery_date else None,
        "offer_expires_at": po.offer_expires_at.isoformat() if po.offer_expires_at else None,
        "status": po.status,
        "status_label": PO_STATUS_LABELS.get(po.status, po.status),
        "is_demo": po.is_demo,
        "notes": po.notes,
        "created_at": po.created_at.isoformat(),
    }

    if include_details:
        negs = (
            db.query(Negotiation)
            .filter(Negotiation.purchase_order_id == po.id)
            .order_by(Negotiation.created_at.asc())
            .all()
        )
        agreement = db.query(TransactionAgreement).filter(TransactionAgreement.purchase_order_id == po.id).first()
        fin_impact = None
        if project:
            price = po.agreed_price_per_kg or po.offered_price_per_kg
            fin_impact = get_project_financial_projection(
                db, project, override_price_per_kg=price, override_yield_kg=po.quantity_kg
            )
        base.update(
            {
                "negotiations": [
                    {
                        "id": n.id,
                        "sender_role": n.sender_role,
                        "proposed_price_per_kg": n.proposed_price_per_kg,
                        "proposed_quantity_kg": n.proposed_quantity_kg,
                        "proposed_delivery_date": n.proposed_delivery_date.isoformat() if n.proposed_delivery_date else None,
                        "message": n.message,
                        "status": n.status,
                        "created_at": n.created_at.isoformat(),
                    }
                    for n in negs
                ],
                "agreement": (
                    {
                        "id": agreement.id,
                        "agreed_price_per_kg": agreement.agreed_price_per_kg,
                        "agreed_quantity_kg": agreement.agreed_quantity_kg,
                        "total_amount": agreement.total_amount,
                        "quality_terms": agreement.quality_terms,
                        "delivery_terms": agreement.delivery_terms,
                        "agreement_hash": agreement.agreement_hash,
                        "signed_at": agreement.signed_at.isoformat(),
                    }
                    if agreement
                    else None
                ),
                "financial_impact": fin_impact,
            }
        )
    return base


@router.get("/market/prices")
def market_prices(
    commodity: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_market_price_summary(db, commodity=commodity, location=location)


@router.post("/market/monitor")
def monitor_market_prices(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Poll the configured feed and create idempotent alerts for changed live prices."""
    if not settings.MARKET_PRICE_API_URL.strip():
        return {
            "status": "not_configured",
            "message": "Atur MARKET_PRICE_API_URL untuk mengaktifkan pemantauan harga live.",
            "checked_at": utc_now().isoformat(),
            "changed_prices": 0,
            "notifications_created": 0,
        }
    try:
        changes = refresh_live_market_prices(db)
    except MarketFeedError as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    notifications_created = notify_market_price_changes(db, changes)
    db.commit()
    return {
        "status": "checked",
        "checked_at": utc_now().isoformat(),
        "changed_prices": len(changes),
        "notifications_created": notifications_created,
        "changes": changes,
    }


@router.get("/market/offers")
def marketplace_offers(
    search: Optional[str] = Query(default=None),
    commodity: Optional[str] = Query(default=None),
    sort: Optional[str] = Query(default="newest"),
    db: Session = Depends(get_db),
):
    """Open marketplace: all active purchase offers visible to every registered seller/farmer."""
    q = db.query(PurchaseOrder).filter(PurchaseOrder.status.in_(["OFFERED", "NEGOTIATING"]))
    if commodity and commodity != "ALL":
        q = q.filter(PurchaseOrder.commodity.ilike(f"%{commodity}%"))
    if search:
        term = f"%{search}%"
        q = q.filter(
            (PurchaseOrder.po_number.ilike(term))
            | (PurchaseOrder.commodity.ilike(term))
            | (PurchaseOrder.delivery_location.ilike(term))
        )
    if sort == "highest_price":
        q = q.order_by(PurchaseOrder.offered_price_per_kg.desc())
    elif sort == "largest_qty":
        q = q.order_by(PurchaseOrder.quantity_kg.desc())
    else:
        q = q.order_by(PurchaseOrder.created_at.desc())

    return [_serialize_po(db, po) for po in q.all()]


@router.post("/market/seller-offer", status_code=status.HTTP_201_CREATED)
def create_seller_listing(
    payload: POCreate,
    current_user: User = Depends(require_roles("FARMER", "BUYER", "ADMIN")),
    db: Session = Depends(get_db),
):
    """Allow any farmer/seller or buyer to publish an open listing on the marketplace."""
    count = db.query(PurchaseOrder).count() + 1
    po_number = f"MKT-{utc_now().year}-{count:03d}"
    total = round(payload.quantity_kg * payload.offered_price_per_kg, 2)
    listing_buyer_id = current_user.id
    po = PurchaseOrder(
        po_number=po_number,
        buyer_id=listing_buyer_id,
        farmer_id=None,  # Open to all sellers/farmers!
        project_id=payload.project_id,
        commodity=payload.commodity,
        variety=payload.variety,
        quantity_kg=payload.quantity_kg,
        offered_price_per_kg=payload.offered_price_per_kg,
        total_value=total,
        quality_spec=payload.quality_spec,
        delivery_location=payload.delivery_location,
        delivery_latitude=payload.delivery_latitude,
        delivery_longitude=payload.delivery_longitude,
        delivery_method=payload.delivery_method,
        expected_delivery_date=payload.expected_delivery_date,
        status="OFFERED",
        is_demo=current_user.is_demo,
        notes=f"[Listing Terbuka oleh {current_user.full_name}] {payload.notes or ''}".strip(),
    )
    db.add(po)
    db.flush()
    db.add(
        PurchaseOrderItem(
            purchase_order_id=po.id,
            commodity=po.commodity,
            variety=po.variety,
            grade="Grade A",
            quantity_kg=po.quantity_kg,
            unit_price=po.offered_price_per_kg,
            subtotal=total,
        )
    )
    log_audit(db, action="OPEN_MARKET_LISTING_CREATED", entity_type="purchase_order", entity_id=po.id, user_id=current_user.id)
    db.commit()
    return _serialize_po(db, po)


@router.get("/purchase-orders")
def list_purchase_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(PurchaseOrder)
    if current_user.role == "FARMER":
        # Open marketplace POs (OFFERED/NEGOTIATING or unassigned) are visible to all farmers/sellers
        q = q.filter(
            (PurchaseOrder.farmer_id == current_user.id)
            | (PurchaseOrder.farmer_id.is_(None))
            | (PurchaseOrder.status.in_(["OFFERED", "NEGOTIATING"]))
        )
    elif current_user.role == "BUYER":
        q = q.filter(PurchaseOrder.buyer_id == current_user.id)
    if status_filter and status_filter != "ALL":
        q = q.filter(PurchaseOrder.status == status_filter)
    return [_serialize_po(db, po) for po in q.order_by(PurchaseOrder.created_at.desc()).all()]


@router.post("/purchase-orders", status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    payload: POCreate,
    current_user: User = Depends(require_roles("BUYER", "ADMIN")),
    db: Session = Depends(get_db),
):
    count = db.query(PurchaseOrder).count() + 1
    po_number = f"PO-{utc_now().year}-{count:03d}"
    total = round(payload.quantity_kg * payload.offered_price_per_kg, 2)

    po = PurchaseOrder(
        po_number=po_number,
        buyer_id=current_user.id,
        farmer_id=payload.farmer_id,
        project_id=payload.project_id,
        commodity=payload.commodity,
        variety=payload.variety,
        quantity_kg=payload.quantity_kg,
        offered_price_per_kg=payload.offered_price_per_kg,
        total_value=total,
        quality_spec=payload.quality_spec,
        delivery_location=payload.delivery_location,
        delivery_latitude=payload.delivery_latitude,
        delivery_longitude=payload.delivery_longitude,
        delivery_method=payload.delivery_method,
        expected_delivery_date=payload.expected_delivery_date,
        offer_expires_at=payload.offer_expires_at,
        status="OFFERED",
        is_demo=current_user.is_demo,
        notes=payload.notes,
    )
    db.add(po)
    db.flush()
    db.add(
        PurchaseOrderItem(
            purchase_order_id=po.id,
            commodity=po.commodity,
            variety=po.variety,
            grade="Grade A",
            quantity_kg=po.quantity_kg,
            unit_price=po.offered_price_per_kg,
            subtotal=total,
        )
    )
    if payload.farmer_id:
        push_notification(
            db,
            user_id=payload.farmer_id,
            title=f"Permintaan Pembelian Baru: {po_number}",
            message=f"{po.quantity_kg:.0f} kg {po.commodity} @ Rp{po.offered_price_per_kg:,.0f}/kg.",
            category="PURCHASE_ORDER",
            severity="INFO",
            link_url="/purchase-orders",
        )
    log_audit(db, action="PO_CREATED", entity_type="purchase_order", entity_id=po.id, user_id=current_user.id)
    db.commit()
    return _serialize_po(db, po, include_details=True)


@router.get("/purchase-orders/{po_id}")
def get_po_detail(
    po_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order tidak ditemukan.")
    _require_po_access(po, current_user)
    return _serialize_po(db, po, include_details=True)


@router.post("/purchase-orders/{po_id}/negotiate")
def negotiate_po(
    po_id: str,
    payload: PONegotiateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order tidak ditemukan.")
    _require_po_access(po, current_user)
    result = submit_counteroffer_tx(
        db,
        po=po,
        actor=current_user,
        proposed_price_per_kg=payload.proposed_price_per_kg,
        proposed_quantity_kg=payload.proposed_quantity_kg,
        proposed_delivery_date=payload.proposed_delivery_date,
        message=payload.message,
    )
    db.commit()
    return result


@router.post("/purchase-orders/{po_id}/accept")
def accept_po(
    po_id: str,
    payload: POActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order tidak ditemukan.")
    _require_po_access(po, current_user)
    result = accept_purchase_order_tx(db, po=po, actor=current_user, project_id=payload.project_id)
    db.commit()
    return result


@router.post("/purchase-orders/{po_id}/reject")
def reject_po(
    po_id: str,
    payload: POActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order tidak ditemukan.")
    _require_po_access(po, current_user)
    result = reject_purchase_order_tx(db, po=po, actor=current_user, reason=payload.reason)
    db.commit()
    return result


@router.patch("/purchase-orders/{po_id}/status")
def update_po_status(
    po_id: str,
    payload: POStatusUpdateRequest,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order tidak ditemukan.")
    _require_po_access(po, current_user)
    validate_po_transition(po.status, payload.status)
    po.status = payload.status
    if payload.notes:
        po.notes = payload.notes
    log_audit(db, action="PO_STATUS_CHANGED", entity_type="purchase_order", entity_id=po.id, user_id=current_user.id, details={"new_status": payload.status})
    db.commit()
    return {"id": po.id, "po_number": po.po_number, "status": po.status, "status_label": PO_STATUS_LABELS.get(po.status, po.status)}
