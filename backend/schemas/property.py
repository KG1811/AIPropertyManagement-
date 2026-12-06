"""Property, unit, and tenant Pydantic schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class PropertyCreate(BaseModel):
    property_code: Optional[str] = Field(default=None, max_length=30)
    name: str = Field(..., min_length=2, max_length=150)
    address: str = Field(..., min_length=3, max_length=255)
    city: str = Field(..., min_length=2, max_length=100)
    state: str = Field(..., min_length=2, max_length=50)
    postal_code: str = Field(..., min_length=3, max_length=20)
    property_type: str = Field(default="Residential", max_length=50)
    total_units: int = Field(default=1, ge=0)
    manager_name: str = Field(default="Portfolio Manager", max_length=120)
    manager_email: EmailStr = "ops-manager@propertyops.local"


class PropertyOut(BaseModel):
    id: str
    property_code: str
    name: str
    address: str
    city: str
    state: str
    postal_code: str
    property_type: str
    total_units: int
    manager_name: str
    manager_email: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class UnitCreate(BaseModel):
    property_id: str
    unit_number: str = Field(..., min_length=1, max_length=30)
    floor: int = Field(default=1, ge=0)
    bedrooms: int = Field(default=1, ge=0)
    bathrooms: float = Field(default=1.0, ge=0.5)
    sqft: int = Field(default=750, ge=100)
    monthly_rent: float = Field(default=1500.0, ge=0)
    occupancy_status: str = Field(default="Vacant")


class UnitOut(BaseModel):
    id: str
    property_id: str
    unit_number: str
    floor: int
    bedrooms: int
    bathrooms: float
    sqft: int
    monthly_rent: float
    occupancy_status: str

    model_config = {"from_attributes": True}


class TenantCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(..., min_length=5, max_length=40)
    property_id: Optional[str] = None
    unit_id: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    move_in_date: Optional[date] = None
    status: str = Field(default="Active")
    notes: Optional[str] = None


class TenantUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    phone: Optional[str] = Field(default=None, min_length=5, max_length=40)
    property_id: Optional[str] = None
    unit_id: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class TenantOut(BaseModel):
    id: str
    tenant_code: str
    full_name: str
    email: str
    phone: str
    property_id: Optional[str] = None
    unit_id: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    move_in_date: Optional[date] = None
    status: str
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
