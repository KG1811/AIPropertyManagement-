"""Database-backed KPI and automation metrics calculation service."""

from __future__ import annotations

import statistics
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.models.maintenance import MaintenanceTicket
from backend.models.operations import WorkflowExecution


def compute_time_saved_metrics(db: Session) -> Dict[str, Any]:
    """Calculate dynamic time saved and human intervention duration metrics from workflow executions.

    Formula:
        Time Saved = Estimated Manual Processing Time - Automated Processing Time - Human Intervention Time
    """
    executions = db.query(WorkflowExecution).all()
    successful = [e for e in executions if e.status == "Success"]

    total_minutes_saved = 0.0
    by_workflow: Dict[str, Dict[str, Any]] = {}
    intervention_seconds_list: List[float] = []

    for ex in successful:
        auto_min = ex.automated_seconds / 60.0
        human_min = ex.human_intervention_seconds / 60.0
        saved = max(0.0, ex.estimated_manual_minutes - auto_min - human_min)
        total_minutes_saved += saved

        bucket = by_workflow.setdefault(
            ex.workflow_name,
            {
                "workflow_name": ex.workflow_name,
                "executions": 0,
                "manual_minutes": 0.0,
                "automated_minutes": 0.0,
                "human_intervention_minutes": 0.0,
                "minutes_saved": 0.0,
            },
        )
        bucket["executions"] += 1
        bucket["manual_minutes"] += ex.estimated_manual_minutes
        bucket["automated_minutes"] += auto_min
        bucket["human_intervention_minutes"] += human_min
        bucket["minutes_saved"] += saved

        if ex.human_intervention_seconds > 0:
            intervention_seconds_list.append(ex.human_intervention_seconds)

    for bucket in by_workflow.values():
        for key in ("manual_minutes", "automated_minutes", "human_intervention_minutes", "minutes_saved"):
            bucket[key] = round(bucket[key], 2)

    avg_intervention_sec = (
        round(sum(intervention_seconds_list) / len(intervention_seconds_list), 2)
        if intervention_seconds_list
        else 0.0
    )
    median_intervention_sec = (
        round(statistics.median(intervention_seconds_list), 2)
        if intervention_seconds_list
        else 0.0
    )

    return {
        "formula": "Time Saved = Estimated Manual Processing Time - Automated Processing Time - Human Intervention Time",
        "total_minutes_saved": round(total_minutes_saved, 2),
        "total_hours_saved": round(total_minutes_saved / 60.0, 2),
        "by_workflow": list(by_workflow.values()),
        "avg_intervention_seconds": avg_intervention_sec,
        "avg_intervention_minutes": round(avg_intervention_sec / 60.0, 2),
        "median_intervention_seconds": median_intervention_sec,
        "median_intervention_minutes": round(median_intervention_sec / 60.0, 2),
        "manual_intervention_count": len(intervention_seconds_list),
        "target_under_2_min_met": (avg_intervention_sec / 60.0) < 2.0,
    }


def compute_error_and_success_metrics(db: Session) -> Dict[str, Any]:
    """Calculate workflow error rates, distinguishing technical, validation, and AI correction events.

    Retries are tracked on `retry_count` without inflating total execution denominators;
    cancelled executions are excluded from completed execution denominators.
    """
    executions = db.query(WorkflowExecution).all()
    total_executions = len(executions)
    completed = [e for e in executions if e.status in {"Success", "Failed"}]
    failed = [e for e in completed if e.status == "Failed"]
    succeeded = [e for e in completed if e.status == "Success"]
    cancelled = [e for e in executions if e.status == "Cancelled"]

    technical_failures = sum(1 for e in failed if (e.failure_type or "technical") == "technical")
    validation_failures = sum(1 for e in failed if e.failure_type == "validation")
    ai_corrections = db.query(MaintenanceTicket).filter(MaintenanceTicket.ai_requires_correction.is_(True)).count()
    total_retries = sum(e.retry_count for e in executions)

    error_rate_pct = round((len(failed) / len(completed) * 100.0), 2) if completed else 0.0
    success_rate_pct = round((len(succeeded) / len(completed) * 100.0), 2) if completed else 100.0

    return {
        "total_executions": total_executions,
        "completed_executions": len(completed),
        "successful_executions": len(succeeded),
        "failed_executions": len(failed),
        "cancelled_executions": len(cancelled),
        "total_retries": total_retries,
        "error_rate_pct": error_rate_pct,
        "automation_success_rate_pct": success_rate_pct,
        "breakdown": {
            "technical_failures": technical_failures,
            "validation_failures": validation_failures,
            "ai_outputs_requiring_correction": ai_corrections,
        },
        "counting_policy": (
            "Retries increment retry_count on a single workflow execution record; "
            "Cancelled executions are excluded from completed execution denominators."
        ),
    }


def compute_sla_adherence_metrics(db: Session) -> Dict[str, Any]:
    """Calculate response and resolution SLA adherence separately from ticket records."""
    tickets = db.query(MaintenanceTicket).all()
    responded = [t for t in tickets if t.response_sla_met is not None]
    resolved = [t for t in tickets if t.status in {"Resolved", "Closed"} and t.resolution_sla_met is not None]

    resp_met = sum(1 for t in responded if t.response_sla_met)
    res_met = sum(1 for t in resolved if t.resolution_sla_met)

    resp_pct = round((resp_met / len(responded) * 100.0), 2) if responded else 100.0
    res_pct = round((res_met / len(resolved) * 100.0), 2) if resolved else 100.0
    overall_pct = round((resp_pct + res_pct) / 2.0, 2) if (responded or resolved) else 100.0

    by_priority: Dict[str, Dict[str, Any]] = {}
    for prio in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
        p_tickets = [t for t in resolved if t.priority == prio]
        p_met = sum(1 for t in p_tickets if t.resolution_sla_met)
        by_priority[prio] = {
            "eligible_resolved": len(p_tickets),
            "sla_met": p_met,
            "adherence_pct": round((p_met / len(p_tickets) * 100.0), 2) if p_tickets else 100.0,
        }

    return {
        "response_sla_eligible": len(responded),
        "response_sla_met": resp_met,
        "response_sla_adherence_pct": resp_pct,
        "resolution_sla_eligible": len(resolved),
        "resolution_sla_met": res_met,
        "resolution_sla_adherence_pct": res_pct,
        "overall_sla_adherence_pct": overall_pct,
        "by_priority": by_priority,
    }
