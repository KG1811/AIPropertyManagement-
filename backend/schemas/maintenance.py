"""Maintenance request, AI structured classification, and vendor schemas."""

from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


ALLOWED_TICKET_STATUSES = [
    "New",
    "Classified",
    "Awaiting Review",
    "Approved",
    "Assigned",
    "In Progress",
    "Waiting for Tenant",
    "Resolved",
    "Closed",
    "Escalated",
]

ALLOWED_PRIORITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]


class AIClassificationResult(BaseModel):
    """Strict Pydantic validation schema for LLM maintenance classification outputs."""

    issue_category: str = Field(..., min_length=2, max_length=80)
    issue_description: str = Field(..., min_length=5, max_length=1000)
    location: str = Field(..., min_length=2, max_length=120)
    priority_recommendation: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    safety_risk: Literal["Critical", "High", "Moderate", "Low"]
    recommended_department: str = Field(..., min_length=2, max_length=80)
    recommended_action: str = Field(..., min_length=5, max_length=500)
    estimated_cost: float = Field(default=150.0, ge=0.0, le=50000.0)
    missing_information: List[str] = Field(default_factory=list)
    human_approval_required: bool = False
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    tenant_reply_draft: str = Field(default="", max_length=1000)
    prompt_injection_flagged: bool = False


class MaintenanceCreate(BaseModel):
    tenant_id: str
    property_id: str
    unit_id: Optional[str] = None
    reported_category: str = Field(default="General", max_length=80)
    location_in_unit: str = Field(default="General Area", max_length=120)
    description: str = Field(..., min_length=5, max_length=3000)
    preferred_time: Optional[str] = Field(default=None, max_length=120)
    emergency_reported: bool = False
    attachment_path: Optional[str] = Field(default=None, max_length=500)
    trigger_source: str = Field(default="api", max_length=60)


class MaintenanceUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    comment: Optional[str] = Field(default=None, max_length=1000)
    human_approved: Optional[bool] = None
    ai_requires_correction: Optional[bool] = None
    human_intervention_seconds: Optional[float] = Field(default=None, ge=0.0, le=86400.0)
    resolution_notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("status")
    @classmethod
    def check_status(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and value not in ALLOWED_TICKET_STATUSES:
            raise ValueError(f"Invalid status. Allowed: {ALLOWED_TICKET_STATUSES}")
        return value

    @field_validator("priority")
    @classmethod
    def check_priority(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and value.upper() not in ALLOWED_PRIORITIES:
            raise ValueError(f"Invalid priority. Allowed: {ALLOWED_PRIORITIES}")
        return value.upper() if value else None


class MaintenanceAssignRequest(BaseModel):
    vendor_id: Optional[str] = None
    notes: Optional[str] = Field(default=None, max_length=500)
    human_intervention_seconds: float = Field(default=20.0, ge=0.0, le=86400.0)


class MaintenanceEscalateRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)
    human_intervention_seconds: float = Field(default=30.0, ge=0.0, le=86400.0)


class MaintenanceOut(BaseModel):
    id: str
    ticket_number: str
    tenant_id: str
    property_id: str
    unit_id: Optional[str] = None
    reported_category: str
    classified_category: str
    location_in_unit: str
    description: str
    preferred_time: Optional[str] = None
    emergency_reported: bool
    priority: str
    safety_risk: str
    recommended_department: str
    recommended_action: Optional[str] = None
    estimated_cost: float
    ai_classification_json: str
    ai_requires_correction: bool
    requires_human_approval: bool
    human_approved: Optional[bool] = None
    is_potential_duplicate: bool
    duplicate_of_ticket_id: Optional[str] = None
    status: str
    assigned_vendor_id: Optional[str] = None
    escalated: bool
    escalation_reason: Optional[str] = None
    comments_json: str
    status_history_json: str
    first_response_at: Optional[datetime] = None
    assigned_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    response_sla_due_at: Optional[datetime] = None
    resolution_sla_due_at: Optional[datetime] = None
    response_sla_met: Optional[bool] = None
    resolution_sla_met: Optional[bool] = None
    automated_processing_seconds: float
    human_intervention_seconds: float
    created_at: datetime

    model_config = {"from_attributes": True}
