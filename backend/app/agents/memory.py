from typing import Optional
from sqlalchemy.orm import Session

from app.models.entities import (
    AgentConversation,
    AgentExecutionLog,
    AgentMessage,
    ApprovalRequest,
    CultivationProject,
    PurchaseOrder,
    User,
)


def get_or_create_conversation(
    db: Session,
    user: User,
    conversation_id: Optional[str] = None,
    project_id: Optional[str] = None,
    purchase_order_id: Optional[str] = None,
    title: str = "Konsultasi Bisnis Pertanian",
) -> AgentConversation:
    if conversation_id:
        conv = (
            db.query(AgentConversation)
            .filter(AgentConversation.id == conversation_id, AgentConversation.user_id == user.id)
            .first()
        )
        if conv:
            if project_id:
                conv.project_id = project_id
            if purchase_order_id:
                conv.purchase_order_id = purchase_order_id
            db.flush()
            return conv

    conv = AgentConversation(
        user_id=user.id,
        project_id=project_id,
        purchase_order_id=purchase_order_id,
        title=title[:190],
    )
    db.add(conv)
    db.flush()
    return conv


def load_agent_context(
    db: Session,
    user: User,
    project_id: Optional[str] = None,
    purchase_order_id: Optional[str] = None,
) -> dict:
    project = None
    if project_id:
        project = db.query(CultivationProject).filter(CultivationProject.id == project_id).first()
    if not project and user.role == "FARMER":
        project = (
            db.query(CultivationProject)
            .filter(CultivationProject.farmer_id == user.id, CultivationProject.status != "COMPLETED")
            .order_by(CultivationProject.created_at.asc())
            .first()
        )

    po = None
    if purchase_order_id:
        po = db.query(PurchaseOrder).filter(PurchaseOrder.id == purchase_order_id).first()
    if not po:
        q = db.query(PurchaseOrder)
        if user.role == "FARMER":
            q = q.filter(PurchaseOrder.farmer_id == user.id)
        elif user.role == "BUYER":
            q = q.filter(PurchaseOrder.buyer_id == user.id)
        po = (
            q.filter(PurchaseOrder.status.in_(["OFFERED", "NEGOTIATING"]))
            .order_by(PurchaseOrder.created_at.desc())
            .first()
        )
        if not po:
            po = q.order_by(PurchaseOrder.created_at.desc()).first()

    return {
        "user_id": user.id,
        "user_name": user.full_name,
        "user_role": user.role,
        "active_project": project,
        "active_po": po,
    }


def serialize_conversation_detail(db: Session, conv: AgentConversation) -> dict:
    messages = (
        db.query(AgentMessage)
        .filter(AgentMessage.conversation_id == conv.id)
        .order_by(AgentMessage.created_at.asc())
        .all()
    )
    logs = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.conversation_id == conv.id)
        .order_by(AgentExecutionLog.created_at.asc(), AgentExecutionLog.step_order.asc())
        .all()
    )
    approvals = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.conversation_id == conv.id)
        .order_by(ApprovalRequest.created_at.desc())
        .all()
    )
    return {
        "id": conv.id,
        "title": conv.title,
        "project_id": conv.project_id,
        "purchase_order_id": conv.purchase_order_id,
        "created_at": conv.created_at.isoformat(),
        "updated_at": conv.updated_at.isoformat(),
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "structured_data": m.structured_data,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ],
        "execution_logs": [
            {
                "id": l.id,
                "message_id": l.message_id,
                "step_order": l.step_order,
                "step_name": l.step_name,
                "tool_name": l.tool_name,
                "tool_input": l.tool_input,
                "tool_output": l.tool_output,
                "status": l.status,
                "duration_ms": l.duration_ms,
                "error_message": l.error_message,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
        "approvals": [
            {
                "id": a.id,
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
            for a in approvals
        ],
    }
