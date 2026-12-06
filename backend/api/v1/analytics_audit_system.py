"""Analytics, Audit Logs, System Monitoring, and Settings API routes."""

from __future__ import annotations

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database.session import get_db
from backend.models.auth import User
from backend.models.lease_payment import Lease, Payment
from backend.models.maintenance import MaintenanceTicket
from backend.models.onboarding import OnboardingApplication
from backend.models.operations import AuditLog, PlatformSetting, WorkflowExecution
from backend.models.property import Property, Tenant
from backend.schemas.operations import AuditLogOut, SettingsUpdateRequest
from backend.security.auth import ROLE_ADMIN, get_current_user, require_roles
from backend.services.audit_service import record_audit_log
from backend.services.kpi_service import (
    compute_error_and_success_metrics,
    compute_sla_adherence_metrics,
    compute_time_saved_metrics,
)
from backend.services.monitoring_service import get_system_health_report

analytics_router = APIRouter(prefix="/analytics", tags=["Analytics"])
audit_router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])
system_router = APIRouter(prefix="/system", tags=["System Monitoring"])


@analytics_router.get("/overview")
def get_analytics_overview(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    time_saved = compute_time_saved_metrics(db)
    err = compute_error_and_success_metrics(db)
    sla = compute_sla_adherence_metrics(db)
    return {
        "portfolio": {
            "total_properties": db.query(Property).count(),
            "total_tenants": db.query(Tenant).count(),
            "active_leases": db.query(Lease).filter(Lease.status.in_(["Active", "Reminder Sent", "Renewal Due"])).count(),
            "open_tickets": db.query(MaintenanceTicket).filter(MaintenanceTicket.status.notin_(["Resolved", "Closed"])).count(),
            "pending_onboarding": db.query(OnboardingApplication).filter(OnboardingApplication.status.in_(["Submitted", "Pending Review", "Info Requested"])).count(),
            "overdue_payments": db.query(Payment).filter(Payment.status == "Overdue").count(),
        },
        "automation_success_rate_pct": err["automation_success_rate_pct"],
        "error_rate_pct": err["error_rate_pct"],
        "total_minutes_saved": time_saved["total_minutes_saved"],
        "total_hours_saved": time_saved["total_hours_saved"],
        "overall_sla_adherence_pct": sla["overall_sla_adherence_pct"],
        "avg_intervention_seconds": time_saved["avg_intervention_seconds"],
    }


@analytics_router.get("/time-saved")
def get_time_saved(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return compute_time_saved_metrics(db)


@analytics_router.get("/error-rate")
def get_error_rate(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return compute_error_and_success_metrics(db)


@analytics_router.get("/sla")
def get_sla_metrics(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return compute_sla_adherence_metrics(db)


@analytics_router.get("/workflows")
def get_workflow_executions(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = db.query(WorkflowExecution).order_by(WorkflowExecution.started_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "workflow_name": r.workflow_name,
            "trigger_source": r.trigger_source,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "status": r.status,
            "failure_type": r.failure_type,
            "retry_count": r.retry_count,
            "automated_seconds": r.automated_seconds,
            "human_intervention_seconds": r.human_intervention_seconds,
            "estimated_manual_minutes": r.estimated_manual_minutes,
            "time_saved_minutes": r.time_saved_minutes,
            "started_at": r.started_at.isoformat() if r.started_at else None,
        }
        for r in rows
    ]


@audit_router.get("", response_model=List[AuditLogOut])
def list_audit_logs(
    workflow_name: Optional[str] = Query(default=None),
    actor: Optional[str] = Query(default=None),
    execution_status: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> List[AuditLogOut]:
    query = db.query(AuditLog)
    if workflow_name:
        query = query.filter(AuditLog.workflow_name.ilike(f"%{workflow_name}%"))
    if actor:
        query = query.filter(AuditLog.actor.ilike(f"%{actor}%"))
    if execution_status:
        query = query.filter(AuditLog.execution_status == execution_status.upper())
    return query.order_by(AuditLog.timestamp.desc()).limit(limit).all()


@system_router.get("/health")
def system_health(db: Session = Depends(get_db)):
    report = get_system_health_report(db)
    db.commit()
    return report


@system_router.get("/metrics")
def system_metrics(db: Session = Depends(get_db)):
    return {
        "time_saved": compute_time_saved_metrics(db),
        "error_rate": compute_error_and_success_metrics(db),
        "sla": compute_sla_adherence_metrics(db),
    }


@system_router.get("/settings")
def get_public_settings(
    _user: User = Depends(get_current_user),
):
    return settings.masked_public_config()


@system_router.put("/settings")
def update_platform_settings(
    payload: SettingsUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN)),
):
    updates = payload.model_dump(exclude_unset=True)
    for key, val in updates.items():
        if hasattr(settings, key):
            setattr(settings, key, val)
        existing = db.query(PlatformSetting).filter(PlatformSetting.key == key).first()
        val_json = json.dumps(val)
        if existing:
            existing.value_json = val_json
            existing.updated_by = current_user.email
        else:
            db.add(PlatformSetting(key=key, value_json=val_json, updated_by=current_user.email))

    record_audit_log(
        db=db,
        workflow_name="system_settings",
        entity_type="platform_setting",
        entity_id="global",
        action="SETTINGS_UPDATED",
        new_state={"updated_keys": list(updates.keys())},
        actor=current_user.email,
    )
    db.commit()
    return settings.masked_public_config()
