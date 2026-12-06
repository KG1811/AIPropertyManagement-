"""Maintenance ORM models: maintenance_categories, vendors, maintenance_tickets, vendor_assignments."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.session import Base
from backend.models.base import TimestampMixin, gen_uuid


class MaintenanceCategory(Base, TimestampMixin):
    __tablename__ = "maintenance_categories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    department: Mapped[str] = mapped_column(String(80), nullable=False)
    default_priority: Mapped[str] = mapped_column(String(20), nullable=False, default="MEDIUM")
    safety_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Vendor(Base, TimestampMixin):
    __tablename__ = "vendors"
    __table_args__ = (
        CheckConstraint("active_workload >= 0", name="ck_vendors_workload_nonneg"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    vendor_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    specialty: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    service_city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    active_workload: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_workload: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    hourly_rate: Mapped[float] = mapped_column(Float, default=95.0, nullable=False)
    rating: Mapped[float] = mapped_column(Float, default=4.7, nullable=False)
    emergency_capable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    assignments: Mapped[list["VendorAssignment"]] = relationship("VendorAssignment", back_populates="vendor")


class MaintenanceTicket(Base, TimestampMixin):
    __tablename__ = "maintenance_tickets"
    __table_args__ = (
        Index("ix_tickets_status_priority", "status", "priority"),
        Index("ix_tickets_property_unit", "property_id", "unit_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    ticket_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    property_id: Mapped[str] = mapped_column(String(36), ForeignKey("properties.id"), nullable=False, index=True)
    unit_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("units.id"), nullable=True, index=True)
    category_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("maintenance_categories.id"), nullable=True
    )
    reported_category: Mapped[str] = mapped_column(String(80), nullable=False, default="General")
    classified_category: Mapped[str] = mapped_column(String(80), nullable=False, default="General", index=True)
    location_in_unit: Mapped[str] = mapped_column(String(120), nullable=False, default="General Area")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_time: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    emergency_reported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    attachment_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # AI & Decision Engine outputs
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="MEDIUM", index=True)
    safety_risk: Mapped[str] = mapped_column(String(40), nullable=False, default="Low")
    recommended_department: Mapped[str] = mapped_column(String(80), nullable=False, default="General Maintenance")
    recommended_action: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    estimated_cost: Mapped[float] = mapped_column(Float, nullable=False, default=150.0)
    ai_classification_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    ai_requires_correction: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_human_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    human_approved: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    # Duplicate detection
    is_potential_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duplicate_of_ticket_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("maintenance_tickets.id"), nullable=True
    )

    # Lifecycle & Vendor
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="New", index=True)
    assigned_vendor_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("vendors.id"), nullable=True)
    escalated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    escalation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    comments_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status_history_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")

    # SLA & Time Measurement
    first_response_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    response_sla_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_sla_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    response_sla_met: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    resolution_sla_met: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    automated_processing_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    human_intervention_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="maintenance_tickets")
    property: Mapped["Property"] = relationship("Property", back_populates="maintenance_tickets")
    unit: Mapped[Optional["Unit"]] = relationship("Unit", back_populates="maintenance_tickets")
    category: Mapped[Optional["MaintenanceCategory"]] = relationship("MaintenanceCategory")
    assigned_vendor: Mapped[Optional["Vendor"]] = relationship("Vendor", foreign_keys=[assigned_vendor_id])
    vendor_assignments: Mapped[list["VendorAssignment"]] = relationship(
        "VendorAssignment", back_populates="ticket", cascade="all, delete-orphan"
    )


class VendorAssignment(Base, TimestampMixin):
    __tablename__ = "vendor_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    ticket_id: Mapped[str] = mapped_column(String(36), ForeignKey("maintenance_tickets.id"), nullable=False, index=True)
    vendor_id: Mapped[str] = mapped_column(String(36), ForeignKey("vendors.id"), nullable=False, index=True)
    assignment_mode: Mapped[str] = mapped_column(String(30), nullable=False, default="Automated")
    assigned_by: Mapped[str] = mapped_column(String(120), nullable=False, default="system")
    match_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="Assigned", index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    ticket: Mapped["MaintenanceTicket"] = relationship("MaintenanceTicket", back_populates="vendor_assignments")
    vendor: Mapped["Vendor"] = relationship("Vendor", back_populates="assignments")
