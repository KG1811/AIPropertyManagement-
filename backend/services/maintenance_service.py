"""End-to-end AI Maintenance Request Automation service."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.ai.maintenance_graph import run_maintenance_ai_workflow
from backend.config import settings
from backend.integrations.email_adapter import EmailAdapter
from backend.integrations.slack_adapter import SlackAdapter
from backend.models.maintenance import MaintenanceTicket, Vendor, VendorAssignment
from backend.models.operations import ApprovalRequest
from backend.models.property import Property, Tenant
from backend.schemas.maintenance import (
    MaintenanceAssignRequest,
    MaintenanceCreate,
    MaintenanceEscalateRequest,
    MaintenanceUpdate,
)
from backend.services.audit_service import record_audit_log, record_workflow_execution
from backend.services.decision_engine import (
    calculate_sla_deadlines,
    detect_duplicate_ticket,
    determine_priority_and_escalation,
    evaluate_sla_compliance,
    find_best_vendor,
)

_email = EmailAdapter()
_slack = SlackAdapter()


def _append_history(history_json: str, status: str, actor: str, note: str) -> str:
    try:
        items = json.loads(history_json) if history_json else []
    except Exception:
        items = []
    items.append(
        {
            "status": status,
            "actor": actor,
            "note": note,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    return json.dumps(items)


def _append_comment(comments_json: str, author: str, comment: str) -> str:
    try:
        items = json.loads(comments_json) if comments_json else []
    except Exception:
        items = []
    items.append(
        {
            "author": author,
            "comment": comment,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    return json.dumps(items)


def submit_maintenance_request(
    db: Session,
    payload: MaintenanceCreate,
    actor: str = "tenant_portal",
) -> MaintenanceTicket:
    """Execute the full maintenance intake -> AI triage -> decision engine -> vendor/escalation pipeline."""
    t_start = time.perf_counter()

    tenant = db.query(Tenant).filter(Tenant.id == payload.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    prop = db.query(Property).filter(Property.id == payload.property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found.")

    # 1. AI Classification via LangGraph
    ai_result, used_live_llm = run_maintenance_ai_workflow(
        description=payload.description,
        reported_category=payload.reported_category,
        location=payload.location_in_unit,
        emergency_reported=payload.emergency_reported,
    )

    # 2. Deterministic Python Priority & Escalation Engine
    priority, escalate_now, requires_approval, rule_reason = determine_priority_and_escalation(
        description=payload.description,
        emergency_reported=payload.emergency_reported,
        ai_result=ai_result,
    )

    # 3. Duplicate Detection (flags potential duplicate without discarding)
    duplicate_ticket = detect_duplicate_ticket(
        db=db,
        tenant_id=tenant.id,
        property_id=prop.id,
        unit_id=payload.unit_id or tenant.unit_id,
        description=payload.description,
        category=ai_result.issue_category,
    )

    now = datetime.now(timezone.utc)
    resp_due, res_due = calculate_sla_deadlines(priority, now)
    ticket_num = f"MNT-{uuid.uuid4().hex[:8].upper()}"

    history = _append_history("[]", "New", actor, "Maintenance request submitted.")
    history = _append_history(
        history,
        "Classified",
        "ai_triage",
        f"Category={ai_result.issue_category}, Priority={priority} ({rule_reason})",
    )

    ticket = MaintenanceTicket(
        ticket_number=ticket_num,
        tenant_id=tenant.id,
        property_id=prop.id,
        unit_id=payload.unit_id or tenant.unit_id,
        reported_category=payload.reported_category,
        classified_category=ai_result.issue_category,
        location_in_unit=ai_result.location,
        description=payload.description,
        preferred_time=payload.preferred_time,
        emergency_reported=payload.emergency_reported,
        attachment_path=payload.attachment_path,
        priority=priority,
        safety_risk=ai_result.safety_risk,
        recommended_department=ai_result.recommended_department,
        recommended_action=ai_result.recommended_action,
        estimated_cost=ai_result.estimated_cost,
        ai_classification_json=ai_result.model_dump_json(),
        requires_human_approval=requires_approval,
        is_potential_duplicate=duplicate_ticket is not None,
        duplicate_of_ticket_id=duplicate_ticket.id if duplicate_ticket else None,
        status="Classified",
        escalated=escalate_now,
        escalation_reason=rule_reason if escalate_now else None,
        first_response_at=now,
        response_sla_due_at=resp_due,
        resolution_sla_due_at=res_due,
        response_sla_met=True,
        status_history_json=history,
    )
    db.add(ticket)
    db.flush()

    # 4. Routing: Critical Escalation vs Human Approval vs Auto Vendor Assignment
    if escalate_now:
        ticket.status = "Escalated"
        ticket.status_history_json = _append_history(
            ticket.status_history_json,
            "Escalated",
            "decision_engine",
            f"Immediate critical escalation: {rule_reason}",
        )
        db.add(
            ApprovalRequest(
                request_type="CRITICAL_MAINTENANCE_ESCALATION",
                entity_type="maintenance_ticket",
                entity_id=ticket.id,
                requested_by="decision_engine",
                assigned_role="PROPERTY_MANAGER",
                status="Pending",
                reason=rule_reason,
            )
        )
        _email.send_critical_escalation(db, ticket.ticket_number, prop.name, rule_reason, ticket.id)
        _slack.send_alert(
            db,
            f"CRITICAL MAINTENANCE: {ticket.ticket_number} at {prop.name} ({ai_result.issue_category}). {rule_reason}",
            template_name="critical_maintenance_alert",
            entity_type="maintenance_ticket",
            entity_id=ticket.id,
        )
    elif requires_approval:
        ticket.status = "Awaiting Review"
        ticket.status_history_json = _append_history(
            ticket.status_history_json,
            "Awaiting Review",
            "decision_engine",
            "Routed for human approval (high cost or sensitive/flagged request).",
        )
        db.add(
            ApprovalRequest(
                request_type="MAINTENANCE_APPROVAL",
                entity_type="maintenance_ticket",
                entity_id=ticket.id,
                requested_by="decision_engine",
                assigned_role="PROPERTY_MANAGER",
                status="Pending",
                reason=f"Estimated cost ${ai_result.estimated_cost:.2f} or safety/policy review required.",
            )
        )
    else:
        vendor, score = find_best_vendor(db, ai_result.issue_category, prop, priority)
        if vendor:
            ticket.assigned_vendor_id = vendor.id
            ticket.assigned_at = now
            ticket.status = "Assigned"
            vendor.active_workload += 1
            ticket.status_history_json = _append_history(
                ticket.status_history_json,
                "Assigned",
                "decision_engine",
                f"Auto-assigned vendor {vendor.name} (score={score}).",
            )
            db.add(
                VendorAssignment(
                    ticket_id=ticket.id,
                    vendor_id=vendor.id,
                    assignment_mode="Automated",
                    assigned_by="decision_engine",
                    match_score=score,
                    status="Assigned",
                )
            )
            _email.send_vendor_assignment(
                db, vendor.email, vendor.name, ticket.ticket_number, prop.name, ticket.description, ticket.id
            )
            _slack.send_alert(
                db,
                f"Vendor Assigned: {vendor.name} -> {ticket.ticket_number} ({priority})",
                template_name="vendor_assignment",
                entity_type="maintenance_ticket",
                entity_id=ticket.id,
            )

    # 5. Tenant acknowledgement
    _email.send_maintenance_acknowledgement(
        db, tenant.email, tenant.full_name, ticket.ticket_number, priority, ticket.id
    )

    elapsed = time.perf_counter() - t_start
    ticket.automated_processing_seconds = round(elapsed, 3)

    record_workflow_execution(
        db=db,
        workflow_name="maintenance_automation",
        trigger_source=payload.trigger_source,
        entity_type="maintenance_ticket",
        entity_id=ticket.id,
        status="Success",
        automated_seconds=elapsed,
        human_intervention_seconds=0.0,
        estimated_manual_minutes=settings.baseline_manual_maintenance_minutes,
        metadata={
            "priority": priority,
            "used_live_llm": used_live_llm,
            "duplicate_detected": ticket.is_potential_duplicate,
        },
    )
    record_audit_log(
        db=db,
        workflow_name="maintenance_automation",
        entity_type="maintenance_ticket",
        entity_id=ticket.id,
        action="TICKET_CREATED_AND_TRIAGED",
        new_state={"status": ticket.status, "priority": priority, "vendor_id": ticket.assigned_vendor_id},
        actor=actor,
    )
    return ticket


def update_maintenance_ticket(
    db: Session,
    ticket_id: str,
    payload: MaintenanceUpdate,
    actor: str,
) -> MaintenanceTicket:
    """Update ticket status, priority, comments, or resolution and record human intervention time."""
    ticket = db.query(MaintenanceTicket).filter(MaintenanceTicket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Maintenance ticket not found.")

    prev_state = {"status": ticket.status, "priority": ticket.priority}
    now = datetime.now(timezone.utc)

    if payload.priority:
        ticket.priority = payload.priority
    if payload.human_approved is not None:
        ticket.human_approved = payload.human_approved
        if payload.human_approved and ticket.status == "Awaiting Review":
            ticket.status = "Approved"
    if payload.ai_requires_correction is not None:
        ticket.ai_requires_correction = payload.ai_requires_correction
    if payload.comment:
        ticket.comments_json = _append_comment(ticket.comments_json, actor, payload.comment)
    if payload.human_intervention_seconds is not None:
        ticket.human_intervention_seconds += payload.human_intervention_seconds
    if payload.status:
        ticket.status = payload.status
        if payload.status in {"Resolved", "Closed"} and not ticket.resolved_at:
            ticket.resolved_at = now
            if ticket.assigned_vendor_id:
                vendor = db.query(Vendor).filter(Vendor.id == ticket.assigned_vendor_id).first()
                if vendor and vendor.active_workload > 0:
                    vendor.active_workload -= 1
        resp_met, res_met = evaluate_sla_compliance(ticket)
        ticket.response_sla_met = resp_met
        ticket.resolution_sla_met = res_met
        ticket.status_history_json = _append_history(
            ticket.status_history_json,
            payload.status,
            actor,
            payload.resolution_notes or payload.comment or f"Status updated to {payload.status}",
        )

    record_audit_log(
        db=db,
        workflow_name="maintenance_automation",
        entity_type="maintenance_ticket",
        entity_id=ticket.id,
        action="TICKET_UPDATED",
        previous_state=prev_state,
        new_state={"status": ticket.status, "priority": ticket.priority},
        actor=actor,
    )
    return ticket


def assign_vendor_to_ticket(
    db: Session,
    ticket_id: str,
    payload: MaintenanceAssignRequest,
    actor: str,
) -> MaintenanceTicket:
    """Assign a specific or best-matching vendor to a maintenance ticket."""
    ticket = db.query(MaintenanceTicket).filter(MaintenanceTicket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Maintenance ticket not found.")
    prop = db.query(Property).filter(Property.id == ticket.property_id).first()

    if payload.vendor_id:
        vendor = db.query(Vendor).filter(Vendor.id == payload.vendor_id).first()
        if not vendor:
            raise HTTPException(status_code=404, detail="Vendor not found.")
        score = 100.0
    else:
        vendor, score = find_best_vendor(db, ticket.classified_category, prop, ticket.priority)
        if not vendor:
            raise HTTPException(status_code=400, detail="No available vendor found.")

    now = datetime.now(timezone.utc)
    ticket.assigned_vendor_id = vendor.id
    ticket.assigned_at = now
    ticket.status = "Assigned"
    ticket.human_intervention_seconds += payload.human_intervention_seconds
    vendor.active_workload += 1
    ticket.status_history_json = _append_history(
        ticket.status_history_json,
        "Assigned",
        actor,
        payload.notes or f"Assigned to {vendor.name}",
    )
    db.add(
        VendorAssignment(
            ticket_id=ticket.id,
            vendor_id=vendor.id,
            assignment_mode="Manual" if payload.vendor_id else "Automated",
            assigned_by=actor,
            match_score=score,
            status="Assigned",
            notes=payload.notes,
        )
    )
    _email.send_vendor_assignment(
        db, vendor.email, vendor.name, ticket.ticket_number, prop.name if prop else "Property", ticket.description, ticket.id
    )
    record_audit_log(
        db=db,
        workflow_name="maintenance_automation",
        entity_type="maintenance_ticket",
        entity_id=ticket.id,
        action="VENDOR_ASSIGNED",
        new_state={"vendor_id": vendor.id, "vendor_name": vendor.name},
        actor=actor,
    )
    return ticket


def escalate_maintenance_ticket(
    db: Session,
    ticket_id: str,
    payload: MaintenanceEscalateRequest,
    actor: str,
) -> MaintenanceTicket:
    """Escalate a maintenance ticket to management."""
    ticket = db.query(MaintenanceTicket).filter(MaintenanceTicket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Maintenance ticket not found.")
    prop = db.query(Property).filter(Property.id == ticket.property_id).first()

    ticket.escalated = True
    ticket.escalation_reason = payload.reason
    ticket.status = "Escalated"
    ticket.human_intervention_seconds += payload.human_intervention_seconds
    ticket.status_history_json = _append_history(
        ticket.status_history_json, "Escalated", actor, payload.reason
    )
    _email.send_critical_escalation(
        db, ticket.ticket_number, prop.name if prop else "Property", payload.reason, ticket.id
    )
    _slack.send_alert(
        db,
        f"ESCALATED TICKET {ticket.ticket_number}: {payload.reason}",
        template_name="manual_escalation",
        entity_type="maintenance_ticket",
        entity_id=ticket.id,
    )
    record_audit_log(
        db=db,
        workflow_name="maintenance_automation",
        entity_type="maintenance_ticket",
        entity_id=ticket.id,
        action="TICKET_ESCALATED",
        new_state={"status": "Escalated", "reason": payload.reason},
        actor=actor,
    )
    return ticket
