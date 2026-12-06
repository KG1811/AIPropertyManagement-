"""Audit logging and workflow execution tracking services."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.config import settings
from backend.integrations.slack_adapter import SlackAdapter
from backend.models.operations import AuditLog, WorkflowExecution

logger = logging.getLogger(__name__)
_slack = SlackAdapter()


def record_audit_log(
    db: Session,
    workflow_name: str,
    entity_type: str,
    entity_id: str,
    action: str,
    actor: str = "system",
    previous_state: Optional[Any] = None,
    new_state: Optional[Any] = None,
    execution_status: str = "SUCCESS",
    error_message: Optional[str] = None,
) -> AuditLog:
    """Persist an immutable audit log entry."""
    prev_str = (
        json.dumps(previous_state, default=str)
        if isinstance(previous_state, (dict, list))
        else (str(previous_state) if previous_state is not None else None)
    )
    new_str = (
        json.dumps(new_state, default=str)
        if isinstance(new_state, (dict, list))
        else (str(new_state) if new_state is not None else None)
    )
    entry = AuditLog(
        workflow_name=workflow_name,
        entity_type=entity_type,
        entity_id=str(entity_id),
        action=action,
        previous_state=prev_str,
        new_state=new_str,
        actor=actor,
        execution_status=execution_status,
        error_message=error_message,
    )
    db.add(entry)
    db.flush()
    return entry


def record_workflow_execution(
    db: Session,
    workflow_name: str,
    trigger_source: str,
    entity_type: Optional[str],
    entity_id: Optional[str],
    status: str,
    automated_seconds: float,
    human_intervention_seconds: float,
    estimated_manual_minutes: float,
    failure_type: Optional[str] = None,
    retry_count: int = 0,
    error_message: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> WorkflowExecution:
    """Record a workflow execution and compute dynamic time saved."""
    now = datetime.now(timezone.utc)
    auto_min = max(0.0, automated_seconds / 60.0)
    human_min = max(0.0, human_intervention_seconds / 60.0)
    time_saved = round(max(0.0, estimated_manual_minutes - auto_min - human_min), 4)

    wf = WorkflowExecution(
        workflow_name=workflow_name,
        trigger_source=trigger_source,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id else None,
        status=status,
        failure_type=failure_type,
        retry_count=retry_count,
        started_at=now,
        completed_at=now,
        automated_seconds=round(automated_seconds, 3),
        human_intervention_seconds=round(human_intervention_seconds, 3),
        estimated_manual_minutes=estimated_manual_minutes,
        time_saved_minutes=time_saved if status == "Success" else 0.0,
        error_message=error_message,
        metadata_json=json.dumps(metadata or {}, default=str),
    )
    db.add(wf)
    db.flush()

    if status == "Failed":
        window_start = now - timedelta(hours=24)
        recent_failures = (
            db.query(WorkflowExecution)
            .filter(
                WorkflowExecution.workflow_name == workflow_name,
                WorkflowExecution.status == "Failed",
                WorkflowExecution.started_at >= window_start,
            )
            .count()
        )
        if recent_failures >= settings.repeated_failure_alert_threshold:
            _slack.send_alert(
                db=db,
                message=(
                    f"Repeated workflow failures detected for '{workflow_name}': "
                    f"{recent_failures} failures in the last 24h. Latest error: {error_message}"
                ),
                template_name="repeated_workflow_failure",
                entity_type="workflow_execution",
                entity_id=wf.id,
            )

    return wf
