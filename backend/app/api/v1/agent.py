from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.approval import (
    _serialize_approval,
    create_approval_request,
    process_approval_decision,
)
from app.agents.memory import get_or_create_conversation, serialize_conversation_detail
from app.agents.orchestrator import run_agent_chat
from app.agents.tools import list_tool_schemas
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import AgentConversation, ApprovalRequest, PurchaseOrder, User
from app.schemas.schemas import (
    AgentChatRequest,
    AgentConversationCreate,
    ApprovalDecisionRequest,
)


class ManualApprovalCreateRequest(BaseModel):
    action_type: str
    target_entity_type: str = "purchase_order"
    target_entity_id: str
    proposed_payload: dict[str, Any] = {}
    reasoning_summary: str
    financial_impact: Optional[dict[str, Any]] = None
    potential_risks: Optional[list[str]] = None

router = APIRouter(prefix="/agent", tags=["AI Agent & Approvals"])
settings = get_settings()


@router.get("/tools")
def get_agent_tools():
    tools = list_tool_schemas()
    return {
        "engine_mode": settings.ai_engine_mode,
        "model": settings.GEMINI_MODEL if settings.ai_engine_mode == "gemini" else "AGRONOVA Deterministic Multi-Step Orchestrator",
        "count": len(tools),
        "tools": tools,
    }


@router.get("/conversations")
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    convs = (
        db.query(AgentConversation)
        .filter(AgentConversation.user_id == current_user.id)
        .order_by(AgentConversation.updated_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": c.id,
            "title": c.title,
            "project_id": c.project_id,
            "purchase_order_id": c.purchase_order_id,
            "created_at": c.created_at.isoformat(),
            "updated_at": c.updated_at.isoformat(),
        }
        for c in convs
    ]


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: AgentConversationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = get_or_create_conversation(
        db,
        user=current_user,
        project_id=payload.project_id,
        purchase_order_id=payload.purchase_order_id,
        title=payload.title,
    )
    db.commit()
    return serialize_conversation_detail(db, conv)


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(AgentConversation)
        .filter(AgentConversation.id == conversation_id, AgentConversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Percakapan tidak ditemukan.")
    return serialize_conversation_detail(db, conv)


@router.post("/chat")
def chat_with_agent(
    payload: AgentChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_agent_chat(
        db,
        user=current_user,
        message=payload.message,
        conversation_id=payload.conversation_id,
        project_id=payload.project_id,
        purchase_order_id=payload.purchase_order_id,
    )


@router.get("/approvals")
def list_approvals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ApprovalRequest).filter(ApprovalRequest.user_id == current_user.id)
    if status_filter and status_filter != "ALL":
        q = q.filter(ApprovalRequest.status == status_filter)
    rows = q.order_by(ApprovalRequest.created_at.desc()).all()
    return [_serialize_approval(a) for a in rows]


@router.post("/approvals/request", status_code=status.HTTP_201_CREATED)
def submit_manual_approval_request(
    payload: ManualApprovalCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a real server-side Human-in-the-Loop approval gate before executing critical PO actions."""
    req = create_approval_request(
        db,
        conversation_id=None,
        user=current_user,
        action_type=payload.action_type,
        target_entity_type=payload.target_entity_type,
        target_entity_id=payload.target_entity_id,
        proposed_payload=payload.proposed_payload,
        reasoning_summary=payload.reasoning_summary,
        financial_impact=payload.financial_impact or {},
        potential_risks=payload.potential_risks or [
            "Tindakan ini mengubah status resmi transaksi dan akan dicatat di audit log."
        ],
    )
    db.commit()
    return _serialize_approval(req)


@router.post("/approvals/{approval_id}/decide")
def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Permintaan persetujuan tidak ditemukan.")
    return process_approval_decision(
        db,
        approval=approval,
        actor=current_user,
        decision=payload.decision,
        decision_note=payload.decision_note,
    )
