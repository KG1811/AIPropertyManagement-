"""Core portfolio ORM models: properties, units, and tenants."""

from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import CheckConstraint, Date, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.session import Base
from backend.models.base import TimestampMixin, gen_uuid


class Property(Base, TimestampMixin):
    __tablename__ = "properties"
    __table_args__ = (
        CheckConstraint("total_units >= 0", name="ck_properties_total_units_nonneg"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    property_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(50), nullable=False)
    postal_code: Mapped[str] = mapped_column(String(20), nullable=False)
    property_type: Mapped[str] = mapped_column(String(50), nullable=False, default="Residential")
    total_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    manager_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Portfolio Manager")
    manager_email: Mapped[str] = mapped_column(String(255), nullable=False, default="ops-manager@propertyops.local")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Active", index=True)

    units: Mapped[list["Unit"]] = relationship("Unit", back_populates="property", cascade="all, delete-orphan")
    tenants: Mapped[list["Tenant"]] = relationship("Tenant", back_populates="property")
    maintenance_tickets: Mapped[list["MaintenanceTicket"]] = relationship("MaintenanceTicket", back_populates="property")
    leases: Mapped[list["Lease"]] = relationship("Lease", back_populates="property")


class Unit(Base, TimestampMixin):
    __tablename__ = "units"
    __table_args__ = (
        UniqueConstraint("property_id", "unit_number", name="uq_unit_property_number"),
        CheckConstraint("monthly_rent >= 0", name="ck_units_rent_nonneg"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    property_id: Mapped[str] = mapped_column(String(36), ForeignKey("properties.id"), nullable=False, index=True)
    unit_number: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    floor: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    bedrooms: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    bathrooms: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    sqft: Mapped[int] = mapped_column(Integer, nullable=False, default=750)
    monthly_rent: Mapped[float] = mapped_column(Float, nullable=False, default=1500.0)
    occupancy_status: Mapped[str] = mapped_column(String(30), nullable=False, default="Vacant", index=True)

    property: Mapped["Property"] = relationship("Property", back_populates="units")
    tenants: Mapped[list["Tenant"]] = relationship("Tenant", back_populates="unit")
    leases: Mapped[list["Lease"]] = relationship("Lease", back_populates="unit")
    maintenance_tickets: Mapped[list["MaintenanceTicket"]] = relationship("MaintenanceTicket", back_populates="unit")


class Tenant(Base, TimestampMixin):
    __tablename__ = "tenants"
    __table_args__ = (
        Index("ix_tenants_status_property", "status", "property_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    tenant_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    property_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("properties.id"), nullable=True, index=True)
    unit_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("units.id"), nullable=True, index=True)
    emergency_contact_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    emergency_contact_phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    move_in_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Active", index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    property: Mapped[Optional["Property"]] = relationship("Property", back_populates="tenants")
    unit: Mapped[Optional["Unit"]] = relationship("Unit", back_populates="tenants")
    documents: Mapped[list["TenantDocument"]] = relationship("TenantDocument", back_populates="tenant")
    maintenance_tickets: Mapped[list["MaintenanceTicket"]] = relationship("MaintenanceTicket", back_populates="tenant")
    leases: Mapped[list["Lease"]] = relationship("Lease", back_populates="tenant")
    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="tenant")
