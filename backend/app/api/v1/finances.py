from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.constants import COST_CATEGORIES
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import CultivationProject, OperationalCost, User
from app.schemas.schemas import CostCreate, SimulateFinanceRequest
from app.services.audit_service import log_audit
from app.services.finance_service import (
    compute_financial_metrics,
    get_project_cost_breakdown,
    get_project_financial_projection,
)

router = APIRouter(prefix="/finances", tags=["Finances"])


@router.get("/categories")
def list_cost_categories():
    return [{"key": k, "label": v} for k, v in COST_CATEGORIES.items()]


@router.get("/costs")
def list_costs(
    project_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    q = db.query(OperationalCost).filter(OperationalCost.farmer_id == current_user.id)
    if project_id:
        q = q.filter(OperationalCost.project_id == project_id)
    if category and category != "ALL":
        q = q.filter(OperationalCost.category == category)
    rows = q.order_by(OperationalCost.expense_date.desc()).all()
    total = round(sum(r.amount for r in rows), 2)
    return {
        "total_amount": total,
        "count": len(rows),
        "items": [
            {
                "id": r.id,
                "project_id": r.project_id,
                "project_name": r.project.name if r.project else "-",
                "category": r.category,
                "category_label": COST_CATEGORIES.get(r.category, r.category),
                "description": r.description,
                "amount": r.amount,
                "expense_date": r.expense_date.isoformat(),
                "receipt_url": r.receipt_url,
                "notes": r.notes,
            }
            for r in rows
        ],
    }


@router.post("/costs", status_code=status.HTTP_201_CREATED)
def create_cost(
    payload: CostCreate,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    project = db.query(CultivationProject).filter(CultivationProject.id == payload.project_id).first()
    if not project or (current_user.role == "FARMER" and project.farmer_id != current_user.id):
        raise HTTPException(status_code=404, detail="Proyek budidaya tidak ditemukan.")

    cost = OperationalCost(
        project_id=project.id,
        farmer_id=current_user.id,
        category=payload.category,
        description=payload.description.strip(),
        amount=payload.amount,
        expense_date=payload.expense_date,
        receipt_url=payload.receipt_url,
        notes=payload.notes,
    )
    db.add(cost)
    log_audit(
        db,
        action="COST_RECORDED",
        entity_type="operational_cost",
        entity_id=cost.id,
        user_id=current_user.id,
        details={"project_id": project.id, "category": payload.category, "amount": payload.amount},
    )
    db.commit()
    return {
        "id": cost.id,
        "project_id": cost.project_id,
        "category": cost.category,
        "category_label": COST_CATEGORIES.get(cost.category, cost.category),
        "description": cost.description,
        "amount": cost.amount,
        "expense_date": cost.expense_date.isoformat(),
    }


@router.delete("/costs/{cost_id}")
def delete_cost(
    cost_id: str,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    cost = db.query(OperationalCost).filter(OperationalCost.id == cost_id).first()
    if not cost or (current_user.role == "FARMER" and cost.farmer_id != current_user.id):
        raise HTTPException(status_code=404, detail="Catatan biaya tidak ditemukan.")
    db.delete(cost)
    log_audit(db, action="COST_DELETED", entity_type="operational_cost", entity_id=cost_id, user_id=current_user.id)
    db.commit()
    return {"deleted": True, "id": cost_id}


@router.get("/projection/{project_id}")
def get_projection(
    project_id: str,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    project = db.query(CultivationProject).filter(CultivationProject.id == project_id).first()
    if not project or (current_user.role == "FARMER" and project.farmer_id != current_user.id):
        raise HTTPException(status_code=404, detail="Proyek budidaya tidak ditemukan.")
    return get_project_financial_projection(db, project)


@router.get("/breakdown/{project_id}")
def get_breakdown(
    project_id: str,
    current_user: User = Depends(require_roles("FARMER", "ADMIN")),
    db: Session = Depends(get_db),
):
    project = db.query(CultivationProject).filter(CultivationProject.id == project_id).first()
    if not project or (current_user.role == "FARMER" and project.farmer_id != current_user.id):
        raise HTTPException(status_code=404, detail="Proyek budidaya tidak ditemukan.")
    return get_project_cost_breakdown(db, project.id)


@router.post("/simulate")
def simulate_finance(
    payload: SimulateFinanceRequest,
    current_user: User = Depends(get_current_user),
):
    return compute_financial_metrics(
        total_costs=payload.total_costs,
        expected_yield_kg=payload.expected_yield_kg,
        selling_price_per_kg=payload.selling_price_per_kg,
        is_simulation=True,
    )
