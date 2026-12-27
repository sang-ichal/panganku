import hashlib
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.constants import PO_ALLOWED_TRANSITIONS, PO_STATUS_LABELS
from app.models.entities import (
    CultivationProject,
    Negotiation,
    PurchaseOrder,
    TransactionAgreement,
    User,
)
from app.services.audit_service import log_audit, push_notification
from app.utils.formatters import format_rupiah, utc_now


def validate_po_transition(current_status: str, new_status: str) -> None:
    allowed = PO_ALLOWED_TRANSITIONS.get(current_status, set())
    if new_status not in allowed:
        cur_label = PO_STATUS_LABELS.get(current_status, current_status)
        new_label = PO_STATUS_LABELS.get(new_status, new_status)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Perubahan status PO dari '{cur_label}' ke '{new_label}' tidak diizinkan.",
        )


def accept_purchase_order_tx(
    db: Session,
    po: PurchaseOrder,
    actor: User,
    project_id: Optional[str] = None,
    agreed_price_per_kg: Optional[float] = None,
    via_agent: bool = False,
) -> dict:
    if actor.role == "BUYER":
        raise HTTPException(status_code=403, detail="Pembeli tidak dapat menyetujui PO yang diterbitkannya.")
    if actor.role == "FARMER" and po.farmer_id not in {None, actor.id}:
        raise HTTPException(status_code=403, detail="PO ini ditujukan kepada petani lain.")
    if po.status not in {"OFFERED", "NEGOTIATING"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"PO {po.po_number} tidak dapat diterima karena saat ini berstatus '{PO_STATUS_LABELS.get(po.status, po.status)}'.",
        )

    latest_counter = (
        db.query(Negotiation)
        .filter(
            Negotiation.purchase_order_id == po.id,
            Negotiation.status == "COUNTERED",
        )
        .order_by(Negotiation.created_at.desc())
        .first()
    )
    if latest_counter and latest_counter.sender_role == "BUYER" and actor.role == "FARMER":
        po.quantity_kg = latest_counter.proposed_quantity_kg
        if latest_counter.proposed_delivery_date:
            po.expected_delivery_date = latest_counter.proposed_delivery_date
        latest_counter.status = "ACCEPTED"

    final_price = float(
        agreed_price_per_kg
        or (latest_counter.proposed_price_per_kg if latest_counter and latest_counter.status == "ACCEPTED" else None)
        or po.agreed_price_per_kg
        or po.offered_price_per_kg
    )
    po.agreed_price_per_kg = final_price
    po.total_value = round(final_price * po.quantity_kg, 2)
    po.status = "ACCEPTED"

    if actor.role == "FARMER":
        po.farmer_id = actor.id
    if project_id:
        project = db.query(CultivationProject).filter(CultivationProject.id == project_id).first()
        if project:
            po.project_id = project.id
            po.farmer_id = project.farmer_id

    # Create or update agreement record
    raw_sig = f"{po.id}|{po.farmer_id}|{po.buyer_id}|{final_price}|{po.quantity_kg}|{utc_now().isoformat()}"
    agreement_hash = hashlib.sha256(raw_sig.encode("utf-8")).hexdigest()[:24].upper()

    agreement = db.query(TransactionAgreement).filter(TransactionAgreement.purchase_order_id == po.id).first()
    if not agreement and po.farmer_id:
        agreement = TransactionAgreement(
            purchase_order_id=po.id,
            farmer_id=po.farmer_id,
            buyer_id=po.buyer_id,
            agreed_price_per_kg=final_price,
            agreed_quantity_kg=po.quantity_kg,
            total_amount=po.total_value,
            quality_terms=po.quality_spec,
            delivery_terms=f"{po.delivery_method} ke {po.delivery_location}",
            agreement_hash=agreement_hash,
        )
        db.add(agreement)

    db.add(
        Negotiation(
            purchase_order_id=po.id,
            sender_id=actor.id,
            sender_role=actor.role,
            proposed_price_per_kg=final_price,
            proposed_quantity_kg=po.quantity_kg,
            proposed_delivery_date=po.expected_delivery_date,
            message="Penawaran disetujui dan kesepakatan transaksi diterbitkan.",
            status="ACCEPTED",
        )
    )

    log_audit(
        db,
        action="PO_ACCEPTED_VIA_AGENT" if via_agent else "PO_ACCEPTED",
        entity_type="purchase_order",
        entity_id=po.id,
        user_id=actor.id,
        details={
            "po_number": po.po_number,
            "agreed_price_per_kg": final_price,
            "total_value": po.total_value,
            "agreement_hash": agreement_hash,
        },
    )

    # Notify counterparty
    notify_target = po.buyer_id if actor.id != po.buyer_id else po.farmer_id
    if notify_target:
        push_notification(
            db,
            user_id=notify_target,
            title=f"PO {po.po_number} Disepakati!",
            message=(
                f"Kesepakatan untuk {po.quantity_kg:.0f} kg {po.commodity} pada harga "
                f"{format_rupiah(final_price)}/kg (total {format_rupiah(po.total_value)}) telah dikonfirmasi."
            ),
            category="PURCHASE_ORDER",
            severity="SUCCESS",
            link_url="/purchase-orders",
        )

    db.flush()
    return {
        "po_id": po.id,
        "po_number": po.po_number,
        "status": po.status,
        "agreed_price_per_kg": final_price,
        "total_value": po.total_value,
        "agreement_hash": agreement_hash,
    }


def reject_purchase_order_tx(
    db: Session,
    po: PurchaseOrder,
    actor: User,
    reason: Optional[str] = None,
    via_agent: bool = False,
) -> dict:
    if actor.role == "BUYER":
        raise HTTPException(status_code=403, detail="Pembeli tidak dapat menolak PO yang diterbitkannya.")
    if actor.role == "FARMER" and po.farmer_id not in {None, actor.id}:
        raise HTTPException(status_code=403, detail="PO ini ditujukan kepada petani lain.")
    if po.status not in {"OFFERED", "NEGOTIATING"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"PO {po.po_number} tidak dapat ditolak dari status '{PO_STATUS_LABELS.get(po.status, po.status)}'.",
        )

    po.status = "REJECTED"
    msg = reason or "Penawaran belum sesuai dengan target biaya dan jadwal produksi."
    db.add(
        Negotiation(
            purchase_order_id=po.id,
            sender_id=actor.id,
            sender_role=actor.role,
            proposed_price_per_kg=po.offered_price_per_kg,
            proposed_quantity_kg=po.quantity_kg,
            message=msg,
            status="REJECTED",
        )
    )
    log_audit(
        db,
        action="PO_REJECTED_VIA_AGENT" if via_agent else "PO_REJECTED",
        entity_type="purchase_order",
        entity_id=po.id,
        user_id=actor.id,
        details={"po_number": po.po_number, "reason": msg},
    )
    notify_target = po.buyer_id if actor.id != po.buyer_id else po.farmer_id
    if notify_target:
        push_notification(
            db,
            user_id=notify_target,
            title=f"PO {po.po_number} Ditolak",
            message=f"Alasan: {msg}",
            category="PURCHASE_ORDER",
            severity="WARNING",
            link_url="/purchase-orders",
        )
    db.flush()
    return {"po_id": po.id, "po_number": po.po_number, "status": po.status, "reason": msg}


def submit_counteroffer_tx(
    db: Session,
    po: PurchaseOrder,
    actor: User,
    proposed_price_per_kg: float,
    proposed_quantity_kg: float,
    proposed_delivery_date=None,
    message: Optional[str] = None,
    via_agent: bool = False,
) -> dict:
    if actor.role == "BUYER" and po.buyer_id != actor.id:
        raise HTTPException(status_code=403, detail="Anda tidak berwenang menegosiasikan PO ini.")
    if actor.role == "FARMER" and po.farmer_id not in {None, actor.id}:
        raise HTTPException(status_code=403, detail="PO ini ditujukan kepada petani lain.")
    if po.status not in {"OFFERED", "NEGOTIATING"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Negosiasi tidak tersedia untuk PO berstatus '{PO_STATUS_LABELS.get(po.status, po.status)}'.",
        )

    po.status = "NEGOTIATING"
    po.agreed_price_per_kg = float(proposed_price_per_kg)
    po.total_value = round(float(proposed_price_per_kg) * float(proposed_quantity_kg), 2)
    if actor.role == "FARMER" and not po.farmer_id:
        po.farmer_id = actor.id

    neg = Negotiation(
        purchase_order_id=po.id,
        sender_id=actor.id,
        sender_role=actor.role,
        proposed_price_per_kg=float(proposed_price_per_kg),
        proposed_quantity_kg=float(proposed_quantity_kg),
        proposed_delivery_date=proposed_delivery_date or po.expected_delivery_date,
        message=message or f"Mengajukan penawaran balik {format_rupiah(proposed_price_per_kg)}/kg.",
        status="COUNTERED",
    )
    db.add(neg)

    log_audit(
        db,
        action="PO_COUNTEROFFER_VIA_AGENT" if via_agent else "PO_COUNTEROFFER",
        entity_type="purchase_order",
        entity_id=po.id,
        user_id=actor.id,
        details={
            "po_number": po.po_number,
            "proposed_price_per_kg": proposed_price_per_kg,
            "proposed_quantity_kg": proposed_quantity_kg,
        },
    )

    notify_target = po.buyer_id if actor.id != po.buyer_id else po.farmer_id
    if notify_target:
        push_notification(
            db,
            user_id=notify_target,
            title=f"Penawaran Balik untuk {po.po_number}",
            message=f"Harga baru diajukan: {format_rupiah(proposed_price_per_kg)}/kg untuk {proposed_quantity_kg:.0f} kg.",
            category="PURCHASE_ORDER",
            severity="INFO",
            link_url="/purchase-orders",
        )
    db.flush()
    return {
        "po_id": po.id,
        "po_number": po.po_number,
        "status": po.status,
        "proposed_price_per_kg": float(proposed_price_per_kg),
        "proposed_quantity_kg": float(proposed_quantity_kg),
        "total_value": po.total_value,
    }
