"""Audit log, analytics, system monitoring, and settings schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AuditLogOut(BaseModel):
    id: str
    workflow_name: str
    entity_type: str
    entity_id: str
    action: str
    previous_state: Optional[str] = None
    new_state: Optional[str] = None
    actor: str
    execution_status: str
    error_message: Optional[str] = None
    timestamp: datetime

    model_config = {"from_attributes": True}


class SettingsUpdateRequest(BaseModel):
    sla_critical_response_minutes: Optional[int] = Field(default=None, ge=1)
    sla_critical_resolution_minutes: Optional[int] = Field(default=None, ge=5)
    sla_high_response_minutes: Optional[int] = Field(default=None, ge=5)
    sla_high_resolution_minutes: Optional[int] = Field(default=None, ge=15)
    sla_medium_response_minutes: Optional[int] = Field(default=None, ge=15)
    sla_medium_resolution_minutes: Optional[int] = Field(default=None, ge=30)
    sla_low_response_minutes: Optional[int] = Field(default=None, ge=30)
    sla_low_resolution_minutes: Optional[int] = Field(default=None, ge=60)
    lease_reminder_days: Optional[str] = None
    rent_upcoming_days: Optional[int] = Field(default=None, ge=1, le=30)
    rent_overdue_first_days: Optional[int] = Field(default=None, ge=1, le=30)
    rent_overdue_escalation_days: Optional[int] = Field(default=None, ge=1, le=60)
    baseline_manual_maintenance_minutes: Optional[float] = Field(default=None, ge=0.5)
    baseline_manual_onboarding_minutes: Optional[float] = Field(default=None, ge=0.5)
    baseline_manual_rent_reminder_minutes: Optional[float] = Field(default=None, ge=0.5)
    baseline_manual_lease_renewal_minutes: Optional[float] = Field(default=None, ge=0.5)
    email_simulation_mode: Optional[bool] = None
    slack_simulation_mode: Optional[bool] = None
    ai_simulation_mode: Optional[bool] = None
    pms_saas_simulation_mode: Optional[bool] = None
    manager_email: Optional[str] = None
    slack_default_channel: Optional[str] = None
    openai_model: Optional[str] = None
    pms_saas_base_url: Optional[str] = None
