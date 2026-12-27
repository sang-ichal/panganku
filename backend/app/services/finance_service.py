from collections import defaultdict
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.constants import COST_CATEGORIES
from app.models.entities import CropMonitoringRecord, CultivationProject, OperationalCost


def compute_financial_metrics(
    total_costs: float,
    expected_yield_kg: float,
    selling_price_per_kg: float,
    is_simulation: bool = False,
) -> dict[str, Any]:
    """Deterministic agricultural financial calculation engine (single source of truth)."""
    safe_costs = max(0.0, float(total_costs or 0.0))
    safe_yield = max(0.0, float(expected_yield_kg or 0.0))
    safe_price = max(0.0, float(selling_price_per_kg or 0.0))

    gross_revenue = round(safe_yield * safe_price, 2)
    net_profit = round(gross_revenue - safe_costs, 2)
    cost_per_kg = round(safe_costs / safe_yield, 2) if safe_yield > 0 else 0.0
    profit_per_kg = round(safe_price - cost_per_kg, 2) if safe_yield > 0 else 0.0
    break_even_price = cost_per_kg
    break_even_yield_kg = round(safe_costs / safe_price, 2) if safe_price > 0 else 0.0
    profit_margin_pct = round((net_profit / gross_revenue) * 100, 2) if gross_revenue > 0 else 0.0
    roi_pct = round((net_profit / safe_costs) * 100, 2) if safe_costs > 0 else 0.0

    status = "PROFITABLE" if net_profit > 0 else ("BREAK_EVEN" if net_profit == 0 else "LOSS")

    return {
        "total_costs": round(safe_costs, 2),
        "expected_yield_kg": round(safe_yield, 2),
        "selling_price_per_kg": round(safe_price, 2),
        "cost_per_kg": cost_per_kg,
        "profit_per_kg": profit_per_kg,
        "gross_revenue": gross_revenue,
        "net_profit": net_profit,
        "profit_margin_pct": profit_margin_pct,
        "roi_pct": roi_pct,
        "break_even_price": break_even_price,
        "break_even_yield_kg": break_even_yield_kg,
        "profitability_status": status,
        "is_simulation": is_simulation,
    }


def get_project_cost_breakdown(db: Session, project_id: str) -> dict[str, Any]:
    rows = (
        db.query(OperationalCost)
        .filter(OperationalCost.project_id == project_id)
        .order_by(OperationalCost.expense_date.desc())
        .all()
    )
    by_category: dict[str, float] = defaultdict(float)
    for row in rows:
        by_category[row.category] += float(row.amount or 0.0)

    total = round(sum(by_category.values()), 2)
    breakdown = [
        {
            "category": cat,
            "label": COST_CATEGORIES.get(cat, cat),
            "amount": round(amount, 2),
            "percentage": round((amount / total) * 100, 1) if total > 0 else 0.0,
        }
        for cat, amount in sorted(by_category.items(), key=lambda x: x[1], reverse=True)
    ]
    return {
        "project_id": project_id,
        "total_costs": total,
        "item_count": len(rows),
        "breakdown": breakdown,
        "items": [
            {
                "id": r.id,
                "project_id": r.project_id,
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


def get_project_financial_projection(
    db: Session,
    project: CultivationProject,
    override_price_per_kg: Optional[float] = None,
    override_yield_kg: Optional[float] = None,
) -> dict[str, Any]:
    cost_data = get_project_cost_breakdown(db, project.id)
    selling_price = (
        float(override_price_per_kg)
        if override_price_per_kg is not None
        else float(project.target_price_per_kg)
    )
    expected_yield = (
        float(override_yield_kg)
        if override_yield_kg is not None
        else float(project.actual_yield_kg or project.estimated_yield_kg)
    )
    active_risks = (
        db.query(CropMonitoringRecord)
        .filter(
            CropMonitoringRecord.project_id == project.id,
            CropMonitoringRecord.plant_condition.in_(["POTENTIAL_RISK", "NEEDS_ATTENTION"]),
            CropMonitoringRecord.resolution_stage != "COMPLETED",
        )
        .all()
    )
    if override_yield_kg is None and project.actual_yield_kg is None:
        for risk in active_risks:
            expected_yield *= max(0.0, 1 + min(0.0, float(risk.yield_impact_pct or 0.0)) / 100)
    expected_yield = round(expected_yield, 1)
    metrics = compute_financial_metrics(
        total_costs=cost_data["total_costs"],
        expected_yield_kg=expected_yield,
        selling_price_per_kg=selling_price,
        is_simulation=(override_price_per_kg is not None or override_yield_kg is not None),
    )
    return {
        "project_id": project.id,
        "project_name": project.name,
        "commodity": project.commodity,
        **metrics,
        "breakdown": cost_data["breakdown"],
        "cost_item_count": cost_data["item_count"],
        "active_risk_count": len(active_risks),
        "active_yield_impact_pct": round(
            (expected_yield / float(project.estimated_yield_kg) - 1) * 100, 1
        ) if project.estimated_yield_kg else 0.0,
    }
