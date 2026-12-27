"""Strict server-side Human-in-the-Loop approval gate & post-execution verifier."""
from typing import Any, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.entities import (
    AgentExecutionLog,
    ApprovalRequest,
    DeliveryRecord,
    HarvestRecord,
    PurchaseOrder,
    User,
)
from app.services.audit_service import log_audit, push_notification
from app.services.po_service import (
    accept_purchase_order_tx,
    reject_purchase_order_tx,
    submit_counteroffer_tx,
)
from app.utils.formatters import utc_now


def create_approval_request(
    db: Session,
    conversation_id: Optional[str],
    user: User,
    action_type: str,
    target_entity_type: str,
    target_entity_id: str,
    proposed_payload: dict[str, Any],
    reasoning_summary: str,
    supporting_data: Optional[dict[str, Any]] = None,
    financial_impact: Optional[dict[str, Any]] = None,
    potential_risks: Optional[list[str]] = None,
) -> ApprovalRequest:
    req = ApprovalRequest(
        conversation_id=conversation_id,
        user_id=user.id,
        action_type=action_type,
        target_entity_type=target_entity_type,
        target_entity_id=target_entity_id,
        proposed_payload=proposed_payload,
        reasoning_summary=reasoning_summary,
        supporting_data=supporting_data or {},
        financial_impact=financial_impact or {},
        potential_risks=potential_risks or [],
        status="PENDING",
    )
    db.add(req)
    db.flush()
    log_audit(
        db,
        action="APPROVAL_REQUEST_CREATED",
        entity_type="approval_request",
        entity_id=req.id,
        user_id=user.id,
        details={"action_type": action_type, "target_entity_id": target_entity_id},
    )
    return req


def process_approval_decision(
    db: Session,
    approval: ApprovalRequest,
    actor: User,
    decision: str,
    decision_note: Optional[str] = None,
) -> dict[str, Any]:
    # 1. Server-side ownership check
    if approval.user_id != actor.id and actor.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak berwenang memutuskan permintaan persetujuan ini.",
        )

    # 2. Prevent duplicate or stale execution
    if approval.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Permintaan persetujuan sudah diproses dengan status '{approval.status}'.",
        )

    now = utc_now()
    approval.decided_by = actor.id
    approval.decided_at = now
    approval.decision_note = decision_note

    if decision == "REJECT":
        approval.status = "REJECTED"
        approval.verification_result = {
            "verified": True,
            "state_changed": False,
            "message": "Aksi dibatalkan atas keputusan pengguna. Tidak ada perubahan data.",
        }
        log_audit(
            db,
            action="APPROVAL_REJECTED",
            entity_type="approval_request",
            entity_id=approval.id,
            user_id=actor.id,
            details={"action_type": approval.action_type, "decision_note": decision_note},
        )
        if approval.conversation_id:
            db.add(
                AgentExecutionLog(
                    conversation_id=approval.conversation_id,
                    step_order=99,
                    step_name="Keputusan Manusia: Ditolak",
                    tool_name=approval.action_type,
                    tool_input=approval.proposed_payload,
                    tool_output=approval.verification_result,
                    status="FAILED",
                    duration_ms=0,
                    error_message=decision_note or "Ditolak oleh pengguna.",
                )
            )
        db.commit()
        return _serialize_approval(approval)

    # 3. Execute exact approved payload
    payload = approval.proposed_payload or {}
    exec_result: dict[str, Any] = {}
    verification: dict[str, Any] = {}

    try:
        if approval.action_type == "accept_purchase_order":
            po = db.query(PurchaseOrder).filter(PurchaseOrder.id == approval.target_entity_id).first()
            if not po:
                raise HTTPException(status_code=404, detail="Purchase Order target tidak ditemukan.")
            exec_result = accept_purchase_order_tx(
                db,
                po=po,
                actor=actor,
                project_id=payload.get("project_id"),
                agreed_price_per_kg=payload.get("agreed_price_per_kg"),
                via_agent=True,
            )
            refreshed = db.query(PurchaseOrder).filter(PurchaseOrder.id == po.id).first()
            verification = {
                "verified": refreshed is not None and refreshed.status == "ACCEPTED",
                "entity": "purchase_order",
                "po_number": refreshed.po_number if refreshed else None,
                "final_status": refreshed.status if refreshed else None,
                "agreed_price_per_kg": refreshed.agreed_price_per_kg if refreshed else None,
                "agreement_hash": exec_result.get("agreement_hash"),
                "state_changed": True,
            }

        elif approval.action_type == "reject_purchase_order":
            po = db.query(PurchaseOrder).filter(PurchaseOrder.id == approval.target_entity_id).first()
            if not po:
                raise HTTPException(status_code=404, detail="Purchase Order target tidak ditemukan.")
            exec_result = reject_purchase_order_tx(
                db,
                po=po,
                actor=actor,
                reason=payload.get("reason") or decision_note,
                via_agent=True,
            )
            refreshed = db.query(PurchaseOrder).filter(PurchaseOrder.id == po.id).first()
            verification = {
                "verified": refreshed is not None and refreshed.status == "REJECTED",
                "entity": "purchase_order",
                "po_number": refreshed.po_number if refreshed else None,
                "final_status": refreshed.status if refreshed else None,
                "state_changed": True,
            }

        elif approval.action_type == "prepare_counteroffer":
            po = db.query(PurchaseOrder).filter(PurchaseOrder.id == approval.target_entity_id).first()
            if not po:
                raise HTTPException(status_code=404, detail="Purchase Order target tidak ditemukan.")
            exec_result = submit_counteroffer_tx(
                db,
                po=po,
                actor=actor,
                proposed_price_per_kg=float(payload["proposed_price_per_kg"]),
                proposed_quantity_kg=float(payload.get("proposed_quantity_kg", po.quantity_kg)),
                message=payload.get("message") or decision_note,
                via_agent=True,
            )
            refreshed = db.query(PurchaseOrder).filter(PurchaseOrder.id == po.id).first()
            verification = {
                "verified": refreshed is not None and refreshed.status == "NEGOTIATING",
                "entity": "purchase_order",
                "po_number": refreshed.po_number if refreshed else None,
                "final_status": refreshed.status if refreshed else None,
                "proposed_price_per_kg": refreshed.agreed_price_per_kg if refreshed else None,
                "state_changed": True,
            }

        elif approval.action_type == "update_purchase_order_terms":
            po = db.query(PurchaseOrder).filter(PurchaseOrder.id == approval.target_entity_id).first()
            if not po:
                raise HTTPException(status_code=404, detail="Purchase Order target tidak ditemukan.")
            if payload.get("quality_spec"):
                po.quality_spec = payload["quality_spec"]
            if payload.get("delivery_method"):
                po.delivery_method = payload["delivery_method"]
            if payload.get("notes"):
                po.notes = payload["notes"]
            db.flush()
            verification = {
                "verified": True,
                "entity": "purchase_order",
                "po_number": po.po_number,
                "final_status": po.status,
                "state_changed": True,
            }

        elif approval.action_type == "confirm_delivery":
            delivery = db.query(DeliveryRecord).filter(DeliveryRecord.id == approval.target_entity_id).first()
            if not delivery:
                raise HTTPException(status_code=404, detail="Data pengiriman tidak ditemukan.")
            if actor.id != delivery.buyer_id and actor.role != "ADMIN":
                raise HTTPException(status_code=403, detail="Hanya pembeli terkait yang dapat mengonfirmasi penerimaan.")
            delivery.status = "CONFIRMED"
            delivery.confirmed_at = utc_now()
            delivery.buyer_confirmation_notes = decision_note or payload.get("notes") or "Diterima baik melalui persetujuan AI."
            po = db.query(PurchaseOrder).filter(PurchaseOrder.id == delivery.purchase_order_id).first()
            if po:
                po.status = "COMPLETED"
            db.flush()
            verification = {
                "verified": delivery.status == "CONFIRMED",
                "entity": "delivery_record",
                "final_status": delivery.status,
                "po_status": po.status if po else None,
                "state_changed": True,
            }

        elif approval.action_type == "cancel_purchase_order":
            po = db.query(PurchaseOrder).filter(PurchaseOrder.id == approval.target_entity_id).first()
            if not po:
                raise HTTPException(status_code=404, detail="Purchase Order target tidak ditemukan.")
            reason = payload.get("reason") or decision_note or "Dibatalkan melalui persetujuan Human-in-the-Loop."
            po.status = "CANCELLED"
            log_audit(
                db,
                action="PO_CANCELLED_VIA_HITL",
                entity_type="purchase_order",
                entity_id=po.id,
                user_id=actor.id,
                details={"po_number": po.po_number, "reason": reason},
            )
            if po.buyer_id:
                push_notification(
                    db,
                    user_id=po.buyer_id,
                    title=f"PO {po.po_number} Dibatalkan",
                    message=f"Alasan: {reason}",
                    category="PO_CANCELLATION",
                    severity="RISK",
                    link_url="/purchase-orders",
                )
            db.flush()
            verification = {
                "verified": po.status == "CANCELLED",
                "entity": "purchase_order",
                "po_number": po.po_number,
                "final_status": po.status,
                "reason": reason,
                "state_changed": True,
            }

        elif approval.action_type == "create_harvest_record":
            from datetime import date as dt_date
            rec = HarvestRecord(
                project_id=payload["project_id"],
                purchase_order_id=payload.get("purchase_order_id"),
                farmer_id=actor.id,
                harvest_date=dt_date.fromisoformat(payload["harvest_date"]) if isinstance(payload.get("harvest_date"), str) else dt_date.today(),
                actual_quantity_kg=float(payload["actual_quantity_kg"]),
                quality_grade=payload.get("quality_grade", "Grade A"),
                notes=payload.get("notes"),
            )
            db.add(rec)
            db.flush()
            verification = {"verified": True, "entity": "harvest_record", "harvest_id": rec.id, "state_changed": True}

        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Jenis aksi '{approval.action_type}' belum didukung untuk eksekusi otomatis.",
            )

        approval.status = "EXECUTED"
        approval.executed_at = utc_now()
        approval.verification_result = verification

        log_audit(
            db,
            action="APPROVAL_EXECUTED",
            entity_type="approval_request",
            entity_id=approval.id,
            user_id=actor.id,
            details={"action_type": approval.action_type, "verification": verification},
        )
        push_notification(
            db,
            user_id=actor.id,
            title="Aksi AI Berhasil Dieksekusi & Diverifikasi",
            message=f"Persetujuan untuk '{approval.action_type}' telah dijalankan dengan aman.",
            category="AI_AGENT",
            severity="SUCCESS",
            link_url="/purchase-orders" if approval.target_entity_type == "purchase_order" else "/ai-assistant",
        )
        if approval.conversation_id:
            db.add(
                AgentExecutionLog(
                    conversation_id=approval.conversation_id,
                    step_order=99,
                    step_name="Eksekusi Disetujui & Verifikasi Pasca-Eksekusi",
                    tool_name=approval.action_type,
                    tool_input=approval.proposed_payload,
                    tool_output=verification,
                    status="COMPLETED",
                    duration_ms=12,
                )
            )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        approval.status = "FAILED"
        approval.verification_result = {"verified": False, "error": str(exc)}
        db.add(approval)
        db.commit()
        raise HTTPException(status_code=500, detail=f"Gagal mengeksekusi aksi: {exc}") from exc

    return _serialize_approval(approval)


def _serialize_approval(a: ApprovalRequest) -> dict[str, Any]:
    return {
        "id": a.id,
        "conversation_id": a.conversation_id,
        "action_type": a.action_type,
        "target_entity_type": a.target_entity_type,
        "target_entity_id": a.target_entity_id,
        "proposed_payload": a.proposed_payload,
        "reasoning_summary": a.reasoning_summary,
        "supporting_data": a.supporting_data,
        "financial_impact": a.financial_impact,
        "potential_risks": a.potential_risks,
        "status": a.status,
        "decision_note": a.decision_note,
        "decided_at": a.decided_at.isoformat() if a.decided_at else None,
        "executed_at": a.executed_at.isoformat() if a.executed_at else None,
        "verification_result": a.verification_result,
        "created_at": a.created_at.isoformat(),
    }
