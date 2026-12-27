from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.utils.formatters import gen_uuid, utc_now


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # FARMER | BUYER | ADMIN
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    farmer_profile: Mapped[Optional["FarmerProfile"]] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    buyer_profile: Mapped[Optional["BuyerProfile"]] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class FarmerProfile(Base):
    __tablename__ = "farmer_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    farm_group_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    province: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    district: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    experience_years: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="farmer_profile")


class BuyerProfile(Base):
    __tablename__ = "buyer_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    company_name: Mapped[str] = mapped_column(String(180), nullable=False)
    business_type: Mapped[str] = mapped_column(String(100), default="Distributor Sayur & Pangan", nullable=False)
    province: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_status: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship(back_populates="buyer_profile")


class Farm(Base):
    __tablename__ = "farms"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    farmer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    location_label: Mapped[str] = mapped_column(String(200), nullable=False)
    province: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    area_hectares: Mapped[float] = mapped_column(Float, nullable=False)
    soil_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    irrigation_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    projects: Mapped[list["CultivationProject"]] = relationship(back_populates="farm", cascade="all, delete-orphan")


class CultivationProject(Base):
    __tablename__ = "cultivation_projects"
    __table_args__ = (Index("ix_cultivation_farmer_status", "farmer_id", "status"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    farmer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    farm_id: Mapped[str] = mapped_column(String(36), ForeignKey("farms.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    commodity: Mapped[str] = mapped_column(String(100), default="Cabai Merah Keriting", nullable=False, index=True)
    variety: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    area_hectares: Mapped[float] = mapped_column(Float, nullable=False)
    planting_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    estimated_harvest_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    actual_harvest_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    estimated_yield_kg: Mapped[float] = mapped_column(Float, default=500.0, nullable=False)
    actual_yield_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_price_per_kg: Mapped[float] = mapped_column(Float, default=26000.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PLANNING", nullable=False, index=True)
    progress_percent: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    farm: Mapped["Farm"] = relationship(back_populates="projects")
    costs: Mapped[list["OperationalCost"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    monitoring_records: Mapped[list["CropMonitoringRecord"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    schedules: Mapped[list["PlantingSchedule"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    harvest_estimates: Mapped[list["HarvestEstimate"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class OperationalCost(Base):
    __tablename__ = "operational_costs"
    __table_args__ = (Index("ix_costs_project_date", "project_id", "expense_date"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("cultivation_projects.id", ondelete="CASCADE"), index=True, nullable=False)
    farmer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(220), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    receipt_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project: Mapped["CultivationProject"] = relationship(back_populates="costs")


class CropMonitoringRecord(Base):
    __tablename__ = "crop_monitoring_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("cultivation_projects.id", ondelete="CASCADE"), index=True, nullable=False)
    farmer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    recorded_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    growth_stage: Mapped[str] = mapped_column(String(80), nullable=False)
    plant_condition: Mapped[str] = mapped_column(String(32), default="NORMAL", nullable=False)  # NORMAL | NEEDS_ATTENTION | POTENTIAL_RISK
    weather_condition: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    humidity_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pest_or_disease: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    recommended_action: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    yield_impact_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    resolution_stage: Mapped[str] = mapped_column(String(24), default="NOT_REQUIRED", nullable=False)
    resolution_history: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    project: Mapped["CultivationProject"] = relationship(back_populates="monitoring_records")


class PlantingSchedule(Base):
    __tablename__ = "planting_schedules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("cultivation_projects.id", ondelete="CASCADE"), index=True, nullable=False)
    stage_name: Mapped[str] = mapped_column(String(80), nullable=False)
    stage_order: Mapped[int] = mapped_column(Integer, nullable=False)
    planned_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    planned_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    actual_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    actual_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)  # PENDING | IN_PROGRESS | COMPLETED | DELAYED
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    project: Mapped["CultivationProject"] = relationship(back_populates="schedules")


class HarvestEstimate(Base):
    __tablename__ = "harvest_estimates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("cultivation_projects.id", ondelete="CASCADE"), index=True, nullable=False)
    estimated_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    estimated_yield_kg: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(32), default="SEDANG", nullable=False)
    recommended_price_per_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_revenue: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_profit: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(40), default="SYSTEM", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    project: Mapped["CultivationProject"] = relationship(back_populates="harvest_estimates")


class MarketPriceRecord(Base):
    __tablename__ = "market_price_records"
    __table_args__ = (Index("ix_market_commodity_date", "commodity", "recorded_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    commodity: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    variety: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    location: Mapped[str] = mapped_column(String(140), nullable=False)
    price_per_kg: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="kg", nullable=False)
    trend_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    source: Mapped[str] = mapped_column(String(160), nullable=False)
    data_type: Mapped[str] = mapped_column(String(20), default="SAMPLE", nullable=False)  # LIVE | HISTORICAL | SAMPLE
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    __table_args__ = (Index("ix_po_status_created", "status", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    po_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    buyer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    farmer_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    project_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("cultivation_projects.id", ondelete="SET NULL"), index=True, nullable=True)
    commodity: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    variety: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    offered_price_per_kg: Mapped[float] = mapped_column(Float, nullable=False)
    agreed_price_per_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_value: Mapped[float] = mapped_column(Float, nullable=False)
    quality_spec: Mapped[str] = mapped_column(String(250), default="Grade A segar, tidak busuk, kadar air seimbang", nullable=False)
    delivery_location: Mapped[str] = mapped_column(String(250), nullable=False)
    delivery_latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    delivery_longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    delivery_method: Mapped[str] = mapped_column(String(100), default="Ekspedisi Instan / Kurir Pangan", nullable=False)
    expected_delivery_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    offer_expires_at: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="OFFERED", nullable=False, index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    items: Mapped[list["PurchaseOrderItem"]] = relationship(back_populates="purchase_order", cascade="all, delete-orphan")
    negotiations: Mapped[list["Negotiation"]] = relationship(back_populates="purchase_order", cascade="all, delete-orphan")
    agreement: Mapped[Optional["TransactionAgreement"]] = relationship(back_populates="purchase_order", uselist=False, cascade="all, delete-orphan")


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    purchase_order_id: Mapped[str] = mapped_column(String(36), ForeignKey("purchase_orders.id", ondelete="CASCADE"), index=True, nullable=False)
    commodity: Mapped[str] = mapped_column(String(100), nullable=False)
    variety: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    grade: Mapped[str] = mapped_column(String(40), default="Grade A", nullable=False)
    quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    subtotal: Mapped[float] = mapped_column(Float, nullable=False)

    purchase_order: Mapped["PurchaseOrder"] = relationship(back_populates="items")


class Negotiation(Base):
    __tablename__ = "negotiations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    purchase_order_id: Mapped[str] = mapped_column(String(36), ForeignKey("purchase_orders.id", ondelete="CASCADE"), index=True, nullable=False)
    sender_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    sender_role: Mapped[str] = mapped_column(String(20), nullable=False)
    proposed_price_per_kg: Mapped[float] = mapped_column(Float, nullable=False)
    proposed_quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    proposed_delivery_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)  # PENDING | ACCEPTED | REJECTED | COUNTERED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    purchase_order: Mapped["PurchaseOrder"] = relationship(back_populates="negotiations")


class TransactionAgreement(Base):
    __tablename__ = "transaction_agreements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    purchase_order_id: Mapped[str] = mapped_column(String(36), ForeignKey("purchase_orders.id", ondelete="CASCADE"), unique=True, nullable=False)
    farmer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    buyer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agreed_price_per_kg: Mapped[float] = mapped_column(Float, nullable=False)
    agreed_quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    quality_terms: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_terms: Mapped[str] = mapped_column(Text, nullable=False)
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    agreement_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    purchase_order: Mapped["PurchaseOrder"] = relationship(back_populates="agreement")


class HarvestRecord(Base):
    __tablename__ = "harvest_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("cultivation_projects.id", ondelete="CASCADE"), index=True, nullable=False)
    purchase_order_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("purchase_orders.id", ondelete="SET NULL"), index=True, nullable=True)
    farmer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    harvest_date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    quality_grade: Mapped[str] = mapped_column(String(40), default="Grade A", nullable=False)
    rejected_quantity_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DeliveryRecord(Base):
    __tablename__ = "delivery_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    harvest_record_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("harvest_records.id", ondelete="SET NULL"), nullable=True)
    purchase_order_id: Mapped[str] = mapped_column(String(36), ForeignKey("purchase_orders.id", ondelete="CASCADE"), index=True, nullable=False)
    farmer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    buyer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    courier_provider: Mapped[str] = mapped_column(String(120), default="GoSend / Ekspedisi Instan", nullable=False)
    courier_name: Mapped[Optional[str]] = mapped_column(String(120), default="Dedi Kurniawan", nullable=True)
    courier_phone: Mapped[Optional[str]] = mapped_column(String(40), default="0812-3456-7890", nullable=True)
    tracking_code: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    dispatch_date: Mapped[date] = mapped_column(Date, nullable=False)
    estimated_arrival: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    actual_arrival: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="PREPARING", nullable=False)  # PREPARING | PICKED_UP | IN_TRANSIT | NEAR_DESTINATION | DELIVERED | CONFIRMED
    origin_lat: Mapped[Optional[float]] = mapped_column(Float, default=-6.5579, nullable=True)
    origin_lng: Mapped[Optional[float]] = mapped_column(Float, default=106.7263, nullable=True)
    current_lat: Mapped[Optional[float]] = mapped_column(Float, default=-6.5579, nullable=True)
    current_lng: Mapped[Optional[float]] = mapped_column(Float, default=106.7263, nullable=True)
    dest_lat: Mapped[Optional[float]] = mapped_column(Float, default=-6.2718, nullable=True)
    dest_lng: Mapped[Optional[float]] = mapped_column(Float, default=106.8660, nullable=True)
    route_distance_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    route_source: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    estimated_arrival_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    progress_pct: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    tracking_events: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    farmer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    buyer_confirmation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class FinancialReport(Base):
    __tablename__ = "financial_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    farmer_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    project_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("cultivation_projects.id", ondelete="SET NULL"), index=True, nullable=True)
    report_type: Mapped[str] = mapped_column(String(40), default="PROJECTION", nullable=False)
    period_label: Mapped[str] = mapped_column(String(80), nullable=False)
    total_costs: Mapped[float] = mapped_column(Float, nullable=False)
    gross_revenue: Mapped[float] = mapped_column(Float, nullable=False)
    net_profit: Mapped[float] = mapped_column(Float, nullable=False)
    profit_margin_pct: Mapped[float] = mapped_column(Float, nullable=False)
    break_even_price: Mapped[float] = mapped_column(Float, nullable=False)
    harvest_quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    summary_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notif_user_read", "user_id", "is_read"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="SYSTEM", nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="INFO", nullable=False)  # INFO | SUCCESS | WARNING | RISK
    link_url: Mapped[Optional[str]] = mapped_column(String(250), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AgentConversation(Base):
    __tablename__ = "agent_conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    project_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("cultivation_projects.id", ondelete="SET NULL"), nullable=True)
    purchase_order_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), default="Konsultasi Bisnis Pertanian", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    messages: Mapped[list["AgentMessage"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")
    execution_logs: Mapped[list["AgentExecutionLog"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")
    approvals: Mapped[list["ApprovalRequest"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")


class AgentMessage(Base):
    __tablename__ = "agent_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("agent_conversations.id", ondelete="CASCADE"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # USER | ASSISTANT | SYSTEM
    content: Mapped[str] = mapped_column(Text, nullable=False)
    structured_data: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    conversation: Mapped["AgentConversation"] = relationship(back_populates="messages")


class AgentExecutionLog(Base):
    __tablename__ = "agent_execution_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("agent_conversations.id", ondelete="CASCADE"), index=True, nullable=False)
    message_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("agent_messages.id", ondelete="SET NULL"), nullable=True)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    step_name: Mapped[str] = mapped_column(String(160), nullable=False)
    tool_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tool_input: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    tool_output: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="COMPLETED", nullable=False)  # PENDING | RUNNING | COMPLETED | FAILED | AWAITING_APPROVAL
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    conversation: Mapped["AgentConversation"] = relationship(back_populates="execution_logs")


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"
    __table_args__ = (Index("ix_approval_user_status", "user_id", "status"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    conversation_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("agent_conversations.id", ondelete="SET NULL"), index=True, nullable=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_entity_id: Mapped[str] = mapped_column(String(36), nullable=False)
    proposed_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    reasoning_summary: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_data: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    financial_impact: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    potential_risks: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)  # PENDING | APPROVED | REJECTED | EXECUTED | FAILED
    decision_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_by: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_result: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    conversation: Mapped[Optional["AgentConversation"]] = relationship(back_populates="approvals")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
