from datetime import date, timedelta
from typing import Optional
from sqlalchemy.orm import Session

from app.core.constants import CULTIVATION_STAGES
from app.models.entities import CultivationProject, HarvestEstimate, PlantingSchedule
from app.services.finance_service import get_project_financial_projection


def generate_planting_schedules(
    db: Session,
    project: CultivationProject,
    planting_date: Optional[date] = None,
    replace_existing: bool = False,
) -> list[PlantingSchedule]:
    """Create or recalculate the 8-stage cultivation timeline driven by planting_date."""
    if replace_existing:
        db.query(PlantingSchedule).filter(PlantingSchedule.project_id == project.id).delete()
        db.flush()

    base_date = planting_date or project.planting_date or date.today()
    # Stage 1 (Perencanaan) starts 28 days before penanaman if planting_date provided
    cursor = base_date - timedelta(days=28)
    schedules: list[PlantingSchedule] = []
    harvest_start: Optional[date] = None

    for idx, (stage_name, duration_days) in enumerate(CULTIVATION_STAGES, start=1):
        start_d = cursor
        end_d = start_d + timedelta(days=duration_days - 1)
        cursor = end_d + timedelta(days=1)

        if stage_name == "Panen":
            harvest_start = start_d

        row = PlantingSchedule(
            project_id=project.id,
            stage_name=stage_name,
            stage_order=idx,
            planned_start_date=start_d,
            planned_end_date=end_d,
            status="PENDING",
            notes=f"Estimasi durasi {duration_days} hari",
        )
        db.add(row)
        schedules.append(row)

    project.planting_date = base_date
    if harvest_start:
        project.estimated_harvest_date = harvest_start

    # Update progress % based on completed/active stages
    completed_count = sum(1 for s in schedules if s.status == "COMPLETED")
    in_progress_count = sum(1 for s in schedules if s.status == "IN_PROGRESS")
    pct = int(((completed_count + 0.5 * in_progress_count) / len(schedules)) * 100)
    project.progress_percent = max(5, min(100, pct))
    db.flush()
    return schedules


def record_harvest_estimate(
    db: Session,
    project: CultivationProject,
    estimated_yield_kg: float,
    estimated_date: Optional[date] = None,
    confidence_level: str = "SEDANG",
    recommended_price_per_kg: Optional[float] = None,
    reason: Optional[str] = None,
    created_by: str = "SYSTEM",
) -> HarvestEstimate:
    proj = get_project_financial_projection(
        db,
        project,
        override_price_per_kg=recommended_price_per_kg,
        override_yield_kg=estimated_yield_kg,
    )
    est = HarvestEstimate(
        project_id=project.id,
        estimated_date=estimated_date or project.estimated_harvest_date,
        estimated_yield_kg=round(estimated_yield_kg, 2),
        confidence_level=confidence_level,
        recommended_price_per_kg=proj["selling_price_per_kg"],
        estimated_revenue=proj["gross_revenue"],
        estimated_profit=proj["net_profit"],
        reason=reason,
        created_by=created_by,
    )
    db.add(est)
    db.flush()
    return est


def build_monitoring_recommendation(
    plant_condition: str,
    pest_or_disease: Optional[str] = None,
) -> str:
    if plant_condition == "POTENTIAL_RISK":
        issue = pest_or_disease or "indikasi gangguan tanaman"
        return (
            f"Terdeteksi potensi risiko ({issue}). Pisahkan sementara tanaman yang terdampak, "
            "lakukan pemeriksaan daun menyeluruh, kurangi kelembapan berlebih di area bedengan, "
            "dan konsultasikan penanganan terarah ke penyuluh pertanian setempat. "
            "Catatan: informasi ini bukan diagnosis penyakit resmi."
        )
    if plant_condition == "NEEDS_ATTENTION":
        return (
            "Kondisi tanaman memerlukan perhatian tambahan. Tinjau jadwal penyiraman, pemupukan susulan, "
            "dan lakukan monitoring ulang dalam 2–3 hari."
        )
    return "Pertumbuhan tanaman terpantau normal. Pertahankan jadwal perawatan dan pencatatan biaya berkala."
