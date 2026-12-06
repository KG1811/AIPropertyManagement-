"""Lease, renewal, and payment ORM models: leases, lease_renewals, payments."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.session import Base
from backend.models.base import TimestampMixin, gen_uuid


class Lease(Base, TimestampMixin):
    __tablename__ = "leases"
    __table_args__ = (
        CheckConstraint("monthly_rent >= 0", name="ck_leases_rent_nonneg"),
        Index("ix_leases_status_end_date", "status", "end_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    lease_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    property_id: Mapped[str] = mapped_column(String(36), ForeignKey("properties.id"), nullable=False, index=True)
    unit_id: Mapped[str] = mapped_column(String(36), ForeignKey("units.id"), nullable=False, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    monthly_rent: Mapped[float] = mapped_column(Float, nullable=False)
    security_deposit: Mapped[float] = mapped_column(Float, nullable=False, default=1500.0)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="Active", index=True)
    renewal_status: Mapped[str] = mapped_column(String(40), nullable=False, default="Active", index=True)
    tenant_response: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    reminder_history_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    last_reminder_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_reminder_stage: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="leases")
    property: Mapped["Property"] = relationship("Property", back_populates="leases")
    unit: Mapped["Unit"] = relationship("Unit", back_populates="leases")
    renewals: Mapped[list["LeaseRenewal"]] = relationship(
        "LeaseRenewal", back_populates="lease", cascade="all, delete-orphan"
    )
    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="lease")


class LeaseRenewal(Base, TimestampMixin):
    __tablename__ = "lease_renewals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    lease_id: Mapped[str] = mapped_column(String(36), ForeignKey("leases.id"), nullable=False, index=True)
    proposed_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    proposed_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    proposed_rent: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="Under Review", index=True)
    tenant_response: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    manager_approved: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    approved_by: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    lease: Mapped["Lease"] = relationship("Lease", back_populates="renewals")


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_payments_amount_nonneg"),
        Index("ix_payments_status_due_date", "status", "due_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    payment_reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    lease_id: Mapped[str] = mapped_column(String(36), ForeignKey("leases.id"), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    amount_paid: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    paid_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="Pending", index=True)
    days_overdue: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_reminder_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_reminder_stage: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    reminder_history_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    payment_method: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="payments")
    lease: Mapped["Lease"] = relationship("Lease", back_populates="payments")
