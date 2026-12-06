"""Lease renewal and rent payment Pydantic schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator


LEASE_STATUSES = [
    "Active",
    "Renewal Due",
    "Reminder Sent",
    "Awaiting Tenant",
    "Under Review",
    "Renewed",
    "Expired",
]

PAYMENT_STATUSES = [
    "Pending",
    "Paid",
    "Overdue",
    "Partially Paid",
    "Disputed",
]


class LeaseCreate(BaseModel):
    tenant_id: str
    property_id: str
    unit_id: str
    start_date: date
    end_date: date
    monthly_rent: float = Field(..., ge=0.0)
    security_deposit: float = Field(default=1500.0, ge=0.0)
    status: str = Field(default="Active")

    @field_validator("status")
    @classmethod
    def check_status(cls, value: str) -> str:
        if value not in LEASE_STATUSES:
            raise ValueError(f"Invalid lease status. Allowed: {LEASE_STATUSES}")
        return value


class LeaseOut(BaseModel):
    id: str
    lease_number: str
    tenant_id: str
    property_id: str
    unit_id: str
    start_date: date
    end_date: date
    monthly_rent: float
    security_deposit: float
    status: str
    renewal_status: str
    tenant_response: Optional[str] = None
    reminder_history_json: str
    last_reminder_sent_at: Optional[datetime] = None
    last_reminder_stage: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class LeaseRenewalDecisionRequest(BaseModel):
    proposed_rent: Optional[float] = Field(default=None, ge=0.0)
    tenant_response: Optional[str] = Field(default=None, max_length=120)
    approve: bool = True
    notes: Optional[str] = Field(default=None, max_length=500)


class PaymentCreate(BaseModel):
    tenant_id: str
    lease_id: str
    amount: float = Field(..., ge=0.0)
    amount_paid: float = Field(default=0.0, ge=0.0)
    due_date: date
    paid_date: Optional[date] = None
    status: str = Field(default="Pending")
    payment_method: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("status")
    @classmethod
    def check_status(cls, value: str) -> str:
        if value not in PAYMENT_STATUSES:
            raise ValueError(f"Invalid payment status. Allowed: {PAYMENT_STATUSES}")
        return value


class PaymentMarkPaidRequest(BaseModel):
    amount_paid: Optional[float] = Field(default=None, ge=0.0)
    payment_method: str = Field(default="Bank Transfer", max_length=50)
    notes: Optional[str] = Field(default=None, max_length=500)


class PaymentOut(BaseModel):
    id: str
    payment_reference: str
    tenant_id: str
    lease_id: str
    amount: float
    amount_paid: float
    due_date: date
    paid_date: Optional[date] = None
    status: str
    days_overdue: int
    last_reminder_at: Optional[datetime] = None
    last_reminder_stage: Optional[str] = None
    reminder_history_json: str
    payment_method: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
