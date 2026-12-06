"""Tenant onboarding ORM models: onboarding_applications and tenant_documents."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.session import Base
from backend.models.base import TimestampMixin, gen_uuid


class OnboardingApplication(Base, TimestampMixin):
    __tablename__ = "onboarding_applications"
    __table_args__ = (
        CheckConstraint("monthly_rent >= 0", name="ck_onboarding_rent_nonneg"),
        Index("ix_onboarding_status_email", "status", "email"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    application_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    property_id: Mapped[str] = mapped_column(String(36), ForeignKey("properties.id"), nullable=False, index=True)
    unit_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("units.id"), nullable=True, index=True)
    lease_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    lease_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    monthly_rent: Mapped[float] = mapped_column(Float, nullable=False)
    emergency_contact_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    emergency_contact_phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="Submitted", index=True)
    validation_issues_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    extracted_summary_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    checklist_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    reviewer_comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_tenant_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=True)
    processing_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    human_intervention_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    property: Mapped["Property"] = relationship("Property")
    unit: Mapped[Optional["Unit"]] = relationship("Unit")
    documents: Mapped[list["TenantDocument"]] = relationship(
        "TenantDocument", back_populates="application", cascade="all, delete-orphan"
    )


class TenantDocument(Base, TimestampMixin):
    __tablename__ = "tenant_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    tenant_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=True, index=True)
    application_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("onboarding_applications.id"), nullable=True, index=True
    )
    document_type: Mapped[str] = mapped_column(String(60), nullable=False, default="SupportingDocument", index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ocr_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extracted_fields_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    validation_status: Mapped[str] = mapped_column(String(40), nullable=False, default="Pending", index=True)
    validation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    tenant: Mapped[Optional["Tenant"]] = relationship("Tenant", back_populates="documents")
    application: Mapped[Optional["OnboardingApplication"]] = relationship(
        "OnboardingApplication", back_populates="documents"
    )
