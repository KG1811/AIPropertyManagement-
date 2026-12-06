"""Gmail / SMTP email notification adapter with local simulation mode."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import Optional

from sqlalchemy.orm import Session

from backend.config import settings
from backend.models.operations import NotificationLog

logger = logging.getLogger(__name__)


class EmailAdapter:
    """Modular email sender supporting SMTP and local simulation mode."""

    def send_email(
        self,
        db: Session,
        recipient: str,
        subject: str,
        body: str,
        template_name: str = "generic",
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        force_fail: bool = False,
    ) -> NotificationLog:
        """Send email via SMTP or simulate locally, persisting a NotificationLog entry."""
        sim_mode = settings.effective_email_simulation()
        status = "Simulated"
        error_msg: Optional[str] = None

        if force_fail:
            status = "Failed"
            error_msg = "Simulated SMTP transport failure."
        elif not sim_mode:
            try:
                msg = EmailMessage()
                msg["Subject"] = subject
                msg["From"] = settings.smtp_from
                msg["To"] = recipient
                msg.set_content(body)
                with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
                    server.starttls()
                    server.login(settings.smtp_user, settings.smtp_password)
                    server.send_message(msg)
                status = "Sent"
            except Exception as exc:
                status = "Failed"
                error_msg = str(exc)
                logger.error("SMTP send failed for template %s: %s", template_name, exc)

        log = NotificationLog(
            channel="email",
            recipient=recipient,
            subject=subject,
            body=body,
            template_name=template_name,
            entity_type=entity_type,
            entity_id=entity_id,
            status=status,
            simulation_mode=sim_mode,
            error_message=error_msg,
        )
        db.add(log)
        db.flush()
        return log

    def send_maintenance_acknowledgement(
        self, db: Session, recipient: str, tenant_name: str, ticket_number: str, priority: str, ticket_id: str
    ) -> NotificationLog:
        subject = f"[{ticket_number}] Maintenance Request Received ({priority})"
        body = (
            f"Hello {tenant_name},\n\n"
            f"We have logged your maintenance request ({ticket_number}) with priority {priority}.\n"
            "Our operations team will keep you updated as work progresses.\n\n"
            "Regards,\nAI PropertyOps Team"
        )
        return self.send_email(db, recipient, subject, body, "maintenance_acknowledgement", "maintenance_ticket", ticket_id)

    def send_vendor_assignment(
        self, db: Session, recipient: str, vendor_name: str, ticket_number: str, property_name: str, description: str, ticket_id: str
    ) -> NotificationLog:
        subject = f"Work Order Assigned: {ticket_number} - {property_name}"
        body = (
            f"Hello {vendor_name},\n\n"
            f"You have been assigned maintenance ticket {ticket_number} at {property_name}.\n"
            f"Summary: {description}\n\n"
            "Please confirm arrival and update status once resolved."
        )
        return self.send_email(db, recipient, subject, body, "vendor_assignment", "maintenance_ticket", ticket_id)

    def send_critical_escalation(
        self, db: Session, ticket_number: str, property_name: str, reason: str, ticket_id: str
    ) -> NotificationLog:
        subject = f"URGENT ESCALATION: {ticket_number} ({property_name})"
        body = (
            f"CRITICAL MAINTENANCE ALERT\n\n"
            f"Ticket: {ticket_number}\nProperty: {property_name}\nReason: {reason}\n\n"
            "Immediate human intervention is required."
        )
        return self.send_email(db, settings.manager_email, subject, body, "critical_escalation", "maintenance_ticket", ticket_id)

    def send_welcome_email(
        self, db: Session, recipient: str, tenant_name: str, property_name: str, unit_number: str, tenant_id: str
    ) -> NotificationLog:
        subject = f"Welcome to {property_name} - Onboarding Approved"
        body = (
            f"Hello {tenant_name},\n\n"
            f"Welcome! Your onboarding for {property_name}, Unit {unit_number} has been approved.\n"
            "Your move-in checklist and portal access details are ready.\n\n"
            "Regards,\nAI PropertyOps Team"
        )
        return self.send_email(db, recipient, subject, body, "welcome_email", "tenant", tenant_id)

    def send_missing_document_request(
        self, db: Session, recipient: str, applicant_name: str, missing_items: list[str], application_id: str
    ) -> NotificationLog:
        items_str = "\n".join(f"- {item}" for item in missing_items) or "- Updated supporting documents"
        subject = "Action Required: Missing Onboarding Information"
        body = (
            f"Hello {applicant_name},\n\n"
            f"To complete your tenant onboarding application, please provide:\n{items_str}\n\n"
            "Thank you,\nAI PropertyOps Team"
        )
        return self.send_email(db, recipient, subject, body, "missing_document_request", "onboarding_application", application_id)

    def send_lease_renewal_reminder(
        self, db: Session, recipient: str, tenant_name: str, lease_number: str, end_date: str, stage: str, lease_id: str
    ) -> NotificationLog:
        subject = f"Lease Renewal Notice ({stage}): {lease_number}"
        body = (
            f"Hello {tenant_name},\n\n"
            f"Your lease ({lease_number}) is scheduled to end on {end_date}.\n"
            f"Reminder stage: {stage}. Please reply to confirm your renewal preference.\n\n"
            "Regards,\nAI PropertyOps Team"
        )
        return self.send_email(db, recipient, subject, body, "lease_renewal", "lease", lease_id)

    def send_rent_reminder(
        self, db: Session, recipient: str, tenant_name: str, payment_ref: str, amount: float, due_date: str, stage: str, payment_id: str, overdue: bool = False
    ) -> NotificationLog:
        template = "overdue_reminder" if overdue else "rent_reminder"
        subject = f"{'Overdue ' if overdue else ''}Rent Payment Reminder ({stage}): {payment_ref}"
        body = (
            f"Hello {tenant_name},\n\n"
            f"Reference: {payment_ref}\nAmount Due: ${amount:,.2f}\nDue Date: {due_date}\nStage: {stage}\n\n"
            "Please arrange payment or contact property management if you have already paid.\n\n"
            "Regards,\nAI PropertyOps Team"
        )
        return self.send_email(db, recipient, subject, body, template, "payment", payment_id)

    def send_workflow_failure_alert(
        self, db: Session, workflow_name: str, error_details: str, execution_id: str
    ) -> NotificationLog:
        subject = f"Workflow Failure Alert: {workflow_name}"
        body = (
            f"Workflow '{workflow_name}' encountered a failure.\n"
            f"Execution ID: {execution_id}\nDetails: {error_details}\n"
        )
        return self.send_email(db, settings.manager_email, subject, body, "workflow_failure", "workflow_execution", execution_id)
