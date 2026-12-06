"""System health monitoring and cloud-ops extensibility service."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict

import httpx
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database.session import check_db_connection
from backend.models.operations import SystemHealthLog, WorkflowExecution


def check_n8n_health() -> Dict[str, Any]:
    """Probe n8n health endpoint if running."""
    t0 = time.perf_counter()
    try:
        resp = httpx.get(f"{settings.n8n_base_url.rstrip('/')}/healthz", timeout=2.0)
        latency = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "status": "healthy" if resp.status_code == 200 else "degraded",
            "reachable": resp.status_code == 200,
            "latency_ms": latency,
            "url": settings.n8n_base_url,
        }
    except Exception as exc:
        return {
            "status": "offline_fallback_active",
            "reachable": False,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "url": settings.n8n_base_url,
            "note": f"n8n not reachable ({exc}); Python APScheduler fallback active.",
        }


def get_system_health_report(db: Session) -> Dict[str, Any]:
    """Collect live backend, database, n8n, integration, and workflow failure status."""
    db_status = check_db_connection()
    n8n_status = check_n8n_health()

    last_success = (
        db.query(WorkflowExecution)
        .filter(WorkflowExecution.status == "Success")
        .order_by(WorkflowExecution.completed_at.desc())
        .first()
    )
    recent_failures = (
        db.query(WorkflowExecution)
        .filter(WorkflowExecution.status == "Failed")
        .order_by(WorkflowExecution.started_at.desc())
        .limit(10)
        .all()
    )

    db.add(
        SystemHealthLog(
            component="api_and_database",
            status=db_status["status"],
            latency_ms=0.0,
            details=f"db_backend={db_status['backend']}, n8n={n8n_status['status']}",
        )
    )
    db.flush()

    return {
        "status": "healthy" if db_status["connected"] else "degraded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "backend": {"status": "healthy", "version": "1.0.0"},
        "database": db_status,
        "n8n": n8n_status,
        "integrations": {
            "ai_mode": "simulation" if settings.effective_ai_simulation() else "live_openai",
            "email_mode": "simulation" if settings.effective_email_simulation() else "live_smtp",
            "slack_mode": "simulation" if settings.effective_slack_simulation() else "live_slack",
            "google_sheets_mode": "simulation" if settings.effective_sheets_simulation() else "live_sheets",
            "pms_saas_mode": "simulation" if settings.effective_pms_simulation() else "live_rest",
        },
        "last_successful_execution": (
            {
                "id": last_success.id,
                "workflow_name": last_success.workflow_name,
                "completed_at": last_success.completed_at.isoformat() if last_success.completed_at else None,
            }
            if last_success
            else None
        ),
        "recent_failures": [
            {
                "id": f.id,
                "workflow_name": f.workflow_name,
                "failure_type": f.failure_type,
                "error_message": f.error_message,
                "started_at": f.started_at.isoformat() if f.started_at else None,
            }
            for f in recent_failures
        ],
    }
