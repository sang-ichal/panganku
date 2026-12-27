from datetime import date, datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, EmailStr, Field


# ---------- Auth ----------
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    role: Literal["FARMER", "BUYER"] = "FARMER"
    phone: Optional[str] = None
    farm_group_name: Optional[str] = None
    company_name: Optional[str] = None
    city: Optional[str] = "Bogor"
    province: Optional[str] = "Jawa Barat"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class DemoLoginRequest(BaseModel):
    role: Literal["FARMER", "BUYER"] = "FARMER"


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    phone: Optional[str] = None
    farm_group_name: Optional[str] = None
    company_name: Optional[str] = None
    city: Optional[str] = None
    province: Optional[str] = None
    bio: Optional[str] = None


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    phone: Optional[str] = None
    is_demo: bool
    profile: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ---------- Farms ----------
class FarmCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    location_label: str = Field(min_length=2, max_length=200)
    province: Optional[str] = "Jawa Barat"
    city: Optional[str] = "Bogor"
    area_hectares: float = Field(gt=0, le=1000)
    soil_type: Optional[str] = "Latosol Subur"
    irrigation_type: Optional[str] = "Irigasi Tetes"


# ---------- Cultivation ----------
class ProjectCreate(BaseModel):
    farm_id: Optional[str] = None
    name: str = Field(min_length=3, max_length=180)
    commodity: str = Field(default="Cabai Merah Keriting", max_length=100)
    variety: Optional[str] = "Lado F1"
    area_hectares: float = Field(gt=0, le=500)
    planting_date: Optional[date] = None
    estimated_yield_kg: float = Field(gt=0, le=1000000)
    target_price_per_kg: float = Field(gt=0, le=500000)
    notes: Optional[str] = None
    image_url: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    variety: Optional[str] = None
    area_hectares: Optional[float] = Field(default=None, gt=0)
    planting_date: Optional[date] = None
    estimated_harvest_date: Optional[date] = None
    estimated_yield_kg: Optional[float] = Field(default=None, gt=0)
    target_price_per_kg: Optional[float] = Field(default=None, gt=0)
    status: Optional[str] = None
    progress_percent: Optional[int] = Field(default=None, ge=0, le=100)
    notes: Optional[str] = None


class ScheduleUpdate(BaseModel):
    status: Optional[Literal["PENDING", "IN_PROGRESS", "COMPLETED", "DELAYED"]] = None
    planned_start_date: Optional[date] = None
    planned_end_date: Optional[date] = None
    actual_start_date: Optional[date] = None
    actual_end_date: Optional[date] = None
    notes: Optional[str] = None


class MonitoringCreate(BaseModel):
    recorded_date: date
    growth_stage: str = Field(min_length=2, max_length=80)
    plant_condition: Literal["NORMAL", "NEEDS_ATTENTION", "POTENTIAL_RISK"]
    weather_condition: Optional[str] = "Cerah Berawan"
    temperature_c: Optional[float] = Field(default=None, ge=5, le=55)
    humidity_pct: Optional[float] = Field(default=None, ge=0, le=100)
    pest_or_disease: Optional[str] = None
    notes: Optional[str] = None
    photo_url: Optional[str] = None
    yield_impact_pct: Optional[float] = Field(default=0.0, ge=-80, le=30)


class MonitoringResolutionUpdate(BaseModel):
    completed_stage: Literal["CHECK", "TREATMENT", "RECHECK"]
    notes: str = Field(min_length=2, max_length=1000)


# ---------- Finances ----------
class CostCreate(BaseModel):
    project_id: str
    category: Literal[
        "SEEDS",
        "FERTILIZERS",
        "LABOR",
        "IRRIGATION",
        "LAND_PREP",
        "PESTICIDES",
        "TRANSPORTATION",
        "OTHER",
    ]
    description: str = Field(min_length=2, max_length=220)
    amount: float = Field(gt=0, le=10000000000)
    expense_date: date
    receipt_url: Optional[str] = None
    notes: Optional[str] = None


class SimulateFinanceRequest(BaseModel):
    project_id: Optional[str] = None
    total_costs: float = Field(ge=0)
    expected_yield_kg: float = Field(gt=0)
    selling_price_per_kg: float = Field(gt=0)


# ---------- Purchase Orders ----------
class POCreate(BaseModel):
    commodity: str = Field(default="Cabai Merah Keriting", max_length=100)
    variety: Optional[str] = "Lado F1"
    quantity_kg: float = Field(gt=0, le=500000)
    offered_price_per_kg: float = Field(gt=0, le=500000)
    quality_spec: str = "Grade A segar, tidak busuk, warna merah merata"
    delivery_location: str = Field(min_length=3, max_length=250)
    delivery_latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    delivery_longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    delivery_method: str = "GoSend / Ekspedisi Instan Agro"
    expected_delivery_date: Optional[date] = None
    offer_expires_at: Optional[date] = None
    farmer_id: Optional[str] = None
    project_id: Optional[str] = None
    notes: Optional[str] = None


class PONegotiateRequest(BaseModel):
    proposed_price_per_kg: float = Field(gt=0, le=500000)
    proposed_quantity_kg: float = Field(gt=0, le=500000)
    proposed_delivery_date: Optional[date] = None
    message: Optional[str] = None


class POActionRequest(BaseModel):
    project_id: Optional[str] = None
    reason: Optional[str] = None


class POStatusUpdateRequest(BaseModel):
    status: Literal[
        "OFFERED",
        "NEGOTIATING",
        "ACCEPTED",
        "IN_CULTIVATION",
        "READY_FOR_HARVEST",
        "IN_DELIVERY",
        "COMPLETED",
        "REJECTED",
    ]
    notes: Optional[str] = None


# ---------- Harvest & Delivery ----------
class HarvestCreate(BaseModel):
    project_id: str
    purchase_order_id: Optional[str] = None
    harvest_date: date
    actual_quantity_kg: float = Field(gt=0, le=1000000)
    quality_grade: str = "Grade A"
    rejected_quantity_kg: float = Field(default=0.0, ge=0)
    photo_url: Optional[str] = None
    notes: Optional[str] = None


class DeliveryCreate(BaseModel):
    harvest_record_id: Optional[str] = None
    purchase_order_id: str
    courier_provider: str = "GoSend / Ekspedisi Instan"
    tracking_code: Optional[str] = None
    dispatch_date: date
    estimated_arrival: Optional[date] = None
    destination_latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    destination_longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    photo_url: Optional[str] = None
    farmer_notes: Optional[str] = None


class DeliveryConfirmRequest(BaseModel):
    buyer_confirmation_notes: Optional[str] = None


# ---------- Reports ----------
class ReportGenerateRequest(BaseModel):
    project_id: Optional[str] = None
    period_label: str = "Musim Tanam Berjalan 2026"
    report_type: str = "FINANCIAL_SUMMARY"


# ---------- Agent ----------
class AgentConversationCreate(BaseModel):
    title: str = "Konsultasi Bisnis Pertanian"
    project_id: Optional[str] = None
    purchase_order_id: Optional[str] = None


class AgentChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str = Field(min_length=2, max_length=3000)
    project_id: Optional[str] = None
    purchase_order_id: Optional[str] = None


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    decision_note: Optional[str] = None
