"""Lease renewal and rent payment reminder automation services."""

from __future__ import annotations

import json
import time
from datetime import date, datetime, timezone
from typing import Any, Dict

from sqlalchemy.orm import Session

from backend.config import settings
from backend.integrations.email_adapter import EmailAdapter
from backend.integrations.slack_adapter import SlackAdapter
from backend.models.lease_payment import Lease, Payment
from backend.models.property import Tenant
from backend.services.audit_service import record_audit_log, record_workflow_execution

_email = EmailAdapter()
_slack = SlackAdapter()


def _append_reminder(history_json: str, stage: str, channel: str) -> str:
    try:
        items = json.loads(history_json) if history_json else []
    except Exception:
        items = []
    items.append(
        {
            "stage": stage,
            "channel": channel,
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    return json.dumps(items)


def _has_stage(history_json: str, stage: str) -> bool:
    try:
        items = json.loads(history_json) if history_json else []
    except Exception:
        return False
    return any(item.get("stage") == stage for item in items)


def run_lease_renewal_sweep(db: Session, actor: str = "scheduler") -> Dict[str, Any]:
    """Scan active/expiring leases and send 60/30/7-day or expired notifications without duplicates."""
    t_start = time.perf_counter()
    today = date.today()
    leases = db.query(Lease).filter(Lease.status.notin_(["Renewed"])).all()

    reminders_sent = 0
    expired_flagged = 0
    skipped_duplicates = 0

    for lease in leases:
        days_remaining = (lease.end_date - today).days
        stage: str | None = None

        if days_remaining < 0:
            stage = "EXPIRED"
            if lease.status != "Expired":
                lease.status = "Expired"
                lease.renewal_status = "Expired"
                expired_flagged += 1
        elif days_remaining <= 7:
            stage = "7_DAYS"
        elif days_remaining <= 30:
            stage = "30_DAYS"
        elif days_remaining <= 60:
            stage = "60_DAYS"

        if not stage:
            continue

        if lease.last_reminder_stage == stage or _has_stage(lease.reminder_history_json, stage):
            skipped_duplicates += 1
            continue

        tenant = db.query(Tenant).filter(Tenant.id == lease.tenant_id).first()
        if not tenant:
            continue

        if stage == "EXPIRED":
            _slack.send_alert(
                db,
                f"EXPIRED LEASE: {lease.lease_number} for {tenant.full_name} ended {lease.end_date}.",
                template_name="lease_expired_alert",
                entity_type="lease",
                entity_id=lease.id,
            )
            _email.send_lease_renewal_reminder(
                db, settings.manager_email, tenant.full_name, lease.lease_number, str(lease.end_date), stage, lease.id
            )
        else:
            lease.status = "Reminder Sent"
            lease.renewal_status = "Awaiting Tenant"
            _email.send_lease_renewal_reminder(
                db, tenant.email, tenant.full_name, lease.lease_number, str(lease.end_date), stage, lease.id
            )
            if stage == "7_DAYS":
                _slack.send_alert(
                    db,
                    f"URGENT LEASE EXPIRY (<=7d): {lease.lease_number} ({tenant.full_name}) ends {lease.end_date}.",
                    template_name="lease_urgent_escalation",
                    entity_type="lease",
                    entity_id=lease.id,
                )

        lease.last_reminder_stage = stage
        lease.last_reminder_sent_at = datetime.now(timezone.utc)
        lease.reminder_history_json = _append_reminder(lease.reminder_history_json, stage, "email")
        reminders_sent += 1

        record_audit_log(
            db=db,
            workflow_name="lease_renewal_automation",
            entity_type="lease",
            entity_id=lease.id,
            action="LEASE_REMINDER_SENT",
            new_state={"stage": stage, "days_remaining": days_remaining},
            actor=actor,
        )

    elapsed = time.perf_counter() - t_start
    record_workflow_execution(
        db=db,
        workflow_name="lease_renewal_automation",
        trigger_source=actor,
        entity_type="lease_sweep",
        entity_id="daily_sweep",
        status="Success",
        automated_seconds=elapsed,
        human_intervention_seconds=0.0,
        estimated_manual_minutes=max(1, reminders_sent) * settings.baseline_manual_lease_renewal_minutes,
        metadata={"reminders_sent": reminders_sent, "skipped_duplicates": skipped_duplicates},
    )
    return {
        "leases_scanned": len(leases),
        "reminders_sent": reminders_sent,
        "expired_flagged": expired_flagged,
        "skipped_duplicates": skipped_duplicates,
    }


def run_rent_reminder_sweep(db: Session, actor: str = "scheduler") -> Dict[str, Any]:
    """Scan unpaid rent records, send upcoming/due/overdue reminders, and strictly exclude Paid records."""
    t_start = time.perf_counter()
    today = date.today()
    payments = db.query(Payment).filter(Payment.status != "Paid").all()

    reminders_sent = 0
    escalations = 0
    skipped_duplicates = 0

    for payment in payments:
        # Extra defensive guard: never send reminders for verified paid payments
        if payment.status == "Paid" or payment.amount_paid >= payment.amount:
            continue

        days_delta = (today - payment.due_date).days  # positive = overdue, negative = upcoming
        stage: str | None = None
        overdue = False

        if days_delta >= settings.rent_overdue_escalation_days:
            stage = "OVERDUE_7_DAYS"
            overdue = True
            payment.status = "Overdue"
            payment.days_overdue = days_delta
        elif days_delta >= settings.rent_overdue_first_days:
            stage = "OVERDUE_3_DAYS"
            overdue = True
            payment.status = "Overdue"
            payment.days_overdue = days_delta
        elif days_delta > 0:
            payment.status = "Overdue"
            payment.days_overdue = days_delta
        elif days_delta == 0:
            stage = "DUE_TODAY"
            payment.days_overdue = 0
        elif -settings.rent_upcoming_days <= days_delta < 0:
            stage = "UPCOMING_5_DAYS"
            payment.days_overdue = 0

        if not stage:
            continue

        if payment.last_reminder_stage == stage or _has_stage(payment.reminder_history_json, stage):
            skipped_duplicates += 1
            continue

        tenant = db.query(Tenant).filter(Tenant.id == payment.tenant_id).first()
        if not tenant:
            continue

        remaining = max(0.0, payment.amount - payment.amount_paid)
        _email.send_rent_reminder(
            db,
            tenant.email,
            tenant.full_name,
            payment.payment_reference,
            remaining,
            str(payment.due_date),
            stage,
            payment.id,
            overdue=overdue,
        )

        if stage == "OVERDUE_7_DAYS":
            escalations += 1
            _slack.send_alert(
                db,
                f"OVERDUE RENT ESCALATION ({days_delta}d): {payment.payment_reference} ({tenant.full_name}) ${remaining:,.2f}",
                template_name="rent_overdue_escalation",
                entity_type="payment",
                entity_id=payment.id,
            )

        payment.last_reminder_stage = stage
        payment.last_reminder_at = datetime.now(timezone.utc)
        payment.reminder_history_json = _append_reminder(payment.reminder_history_json, stage, "email")
        reminders_sent += 1

        record_audit_log(
            db=db,
            workflow_name="rent_reminder_automation",
            entity_type="payment",
            entity_id=payment.id,
            action="RENT_REMINDER_SENT",
            new_state={"stage": stage, "days_overdue": payment.days_overdue},
            actor=actor,
        )

    elapsed = time.perf_counter() - t_start
    record_workflow_execution(
        db=db,
        workflow_name="rent_reminder_automation",
        trigger_source=actor,
        entity_type="payment_sweep",
        entity_id="daily_sweep",
        status="Success",
        automated_seconds=elapsed,
        human_intervention_seconds=0.0,
        estimated_manual_minutes=max(1, reminders_sent) * settings.baseline_manual_rent_reminder_minutes,
        metadata={"reminders_sent": reminders_sent, "escalations": escalations},
    )
    return {
        "payments_scanned": len(payments),
        "reminders_sent": reminders_sent,
        "escalations": escalations,
        "skipped_duplicates": skipped_duplicates,
    }
