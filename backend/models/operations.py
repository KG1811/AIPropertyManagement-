"""Operational ORM models: notifications, workflows, audit logs, approvals, metrics, health, settings."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.session import Base
from backend.models.base import TimestampMixin, gen_uuid, utcnow


class NotificationLog(Base, TimestampMixin):
    __tablename__ = "notification_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    template_name: Mapped[str] = mapped_column(String(80), nullable=False, default="generic")
    entity_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Simulated", index=True)
    simulation_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class WorkflowExecution(Base, TimestampMixin):
    __tablename__ = "workflow_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    workflow_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    trigger_source: Mapped[str] = mapped_column(String(60), nullable=False, default="fastapi")
    entity_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Success", index=True)
    failure_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    automated_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    human_intervention_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_manual_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    time_saved_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    workflow_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    previous_state: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    new_state: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actor: Mapped[str] = mapped_column(String(150), nullable=False, default="system", index=True)
    execution_status: Mapped[str] = mapped_column(String(30), nullable=False, default="SUCCESS", index=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class ApprovalRequest(Base, TimestampMixin):
    __tablename__ = "approval_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    request_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    requested_by: Mapped[str] = mapped_column(String(150), nullable=False, default="ai_automation")
    assigned_role: Mapped[str] = mapped_column(String(50), nullable=False, default="PROPERTY_MANAGER")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Pending", index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    decision_by: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    decision_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AutomationMetric(Base, TimestampMixin):
    __tablename__ = "automation_metrics"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    metric_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    workflow_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    total_executions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    successful_executions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_executions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    minutes_saved: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    avg_intervention_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    sla_adherence_pct: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    error_rate_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)


class SystemHealthLog(Base):
    __tablename__ = "system_health_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    component: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class PlatformSetting(Base, TimestampMixin):
    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text, nullable=False)
    updated_by: Mapped[str] = mapped_column(String(150), nullable=False, default="system")
