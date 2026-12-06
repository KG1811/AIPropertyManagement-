"""AI Tenant Onboarding service: application intake, OCR/AI extraction, validation, and approval."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.ai.document_processor import extract_text_from_document
from backend.ai.llm_client import AIProcessingService
from backend.config import settings
from backend.integrations.email_adapter import EmailAdapter
from backend.models.lease_payment import Lease
from backend.models.onboarding import OnboardingApplication, TenantDocument
from backend.models.operations import ApprovalRequest
from backend.models.property import Property, Tenant, Unit
from backend.schemas.onboarding import OnboardingCreate, OnboardingReviewRequest
from backend.security.auth import validate_upload_file
from backend.services.audit_service import record_audit_log, record_workflow_execution

_ai = AIProcessingService()
_email = EmailAdapter()


def create_onboarding_application(
    db: Session,
    payload: OnboardingCreate,
    actor: str = "applicant_portal",
) -> OnboardingApplication:
    """Create a tenant onboarding application and run initial validation checks."""
    t_start = time.perf_counter()
    prop = db.query(Property).filter(Property.id == payload.property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found.")

    issues: List[str] = []
    if payload.lease_end_date <= payload.lease_start_date:
        issues.append("Lease end date must be after lease start date.")
    if not payload.emergency_contact_name or not payload.emergency_contact_phone:
        issues.append("Emergency contact name and phone are missing.")

    existing_tenant = db.query(Tenant).filter(Tenant.email == payload.email).first()
    if existing_tenant:
        issues.append(f"Potential duplicate: active tenant already exists with email {payload.email}.")

    existing_app = (
        db.query(OnboardingApplication)
        .filter(
            OnboardingApplication.email == payload.email,
            OnboardingApplication.status.in_(["Submitted", "Pending Review", "Info Requested"]),
        )
        .first()
    )
    if existing_app:
        issues.append(f"Potential duplicate application ({existing_app.application_code}).")

    # Documents are initially missing until uploaded
    issues.append("Supporting documents not yet uploaded.")

    app = OnboardingApplication(
        application_code=f"ONB-{uuid.uuid4().hex[:8].upper()}",
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        property_id=payload.property_id,
        unit_id=payload.unit_id,
        lease_start_date=payload.lease_start_date,
        lease_end_date=payload.lease_end_date,
        monthly_rent=payload.monthly_rent,
        emergency_contact_name=payload.emergency_contact_name,
        emergency_contact_phone=payload.emergency_contact_phone,
        status="Pending Review",
        validation_issues_json=json.dumps(issues),
        processing_seconds=round(time.perf_counter() - t_start, 3),
    )
    db.add(app)
    db.flush()

    db.add(
        ApprovalRequest(
            request_type="TENANT_ONBOARDING_APPROVAL",
            entity_type="onboarding_application",
            entity_id=app.id,
            requested_by=actor,
            assigned_role="PROPERTY_MANAGER",
            status="Pending",
            reason="Human review required before tenant registration (no automated legal KYC).",
        )
    )
    record_audit_log(
        db=db,
        workflow_name="tenant_onboarding",
        entity_type="onboarding_application",
        entity_id=app.id,
        action="APPLICATION_SUBMITTED",
        new_state={"status": app.status, "issues_count": len(issues)},
        actor=actor,
    )
    return app


def process_onboarding_document(
    db: Session,
    application_id: str,
    filename: str,
    content: bytes,
    mime_type: str,
    actor: str = "applicant_portal",
) -> TenantDocument:
    """Validate, store, OCR-extract, and AI-parse an onboarding document."""
    t_start = time.perf_counter()
    app = db.query(OnboardingApplication).filter(OnboardingApplication.id == application_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Onboarding application not found.")

    safe_name, _ext = validate_upload_file(filename, content)
    dest_path = settings.upload_path / safe_name
    dest_path.write_bytes(content)

    ocr_text, method = extract_text_from_document(dest_path)
    extracted, _used_live = _ai.extract_document_fields(ocr_text, filename=filename)

    doc_issues: List[str] = []
    if not extracted.readable:
        doc_issues.append("Document text is unreadable or too short.")
    if extracted.tenant_name and extracted.tenant_name.lower() not in app.full_name.lower() and app.full_name.lower() not in extracted.tenant_name.lower():
        doc_issues.append(
            f"Name mismatch: document='{extracted.tenant_name}' vs application='{app.full_name}'."
        )
    if extracted.rent_amount is not None and abs(extracted.rent_amount - app.monthly_rent) > 1.0:
        doc_issues.append(
            f"Rent mismatch: document=${extracted.rent_amount:.2f} vs application=${app.monthly_rent:.2f}."
        )

    validation_status = "Validated" if not doc_issues else "Needs Review"
    doc = TenantDocument(
        application_id=app.id,
        document_type=extracted.document_type,
        original_filename=Path(filename).name,
        stored_filename=safe_name,
        file_path=str(dest_path),
        mime_type=mime_type or "application/octet-stream",
        file_size_bytes=len(content),
        ocr_text=ocr_text[:8000],
        extracted_fields_json=extracted.model_dump_json(),
        validation_status=validation_status,
        validation_notes="; ".join(doc_issues) if doc_issues else f"Extracted via {method}.",
    )
    db.add(doc)
    db.flush()

    # Recompute application validation issues
    try:
        current_issues = [
            i for i in json.loads(app.validation_issues_json)
            if i != "Supporting documents not yet uploaded."
        ]
    except Exception:
        current_issues = []
    current_issues.extend(doc_issues)
    app.validation_issues_json = json.dumps(list(dict.fromkeys(current_issues)))
    app.extracted_summary_json = extracted.model_dump_json()
    app.processing_seconds = round(app.processing_seconds + (time.perf_counter() - t_start), 3)

    record_audit_log(
        db=db,
        workflow_name="tenant_onboarding",
        entity_type="tenant_document",
        entity_id=doc.id,
        action="DOCUMENT_PROCESSED",
        new_state={"validation_status": validation_status, "method": method},
        actor=actor,
    )
    return doc


def approve_onboarding_application(
    db: Session,
    application_id: str,
    payload: OnboardingReviewRequest,
    actor: str,
) -> OnboardingApplication:
    """Approve onboarding application, create Tenant + Lease, link documents, and send welcome email."""
    app = db.query(OnboardingApplication).filter(OnboardingApplication.id == application_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Onboarding application not found.")
    if app.status == "Approved":
        raise HTTPException(status_code=400, detail="Application is already approved.")

    now = datetime.now(timezone.utc)
    tenant = Tenant(
        tenant_code=f"TEN-{uuid.uuid4().hex[:8].upper()}",
        full_name=app.full_name,
        email=app.email,
        phone=app.phone,
        property_id=app.property_id,
        unit_id=app.unit_id,
        emergency_contact_name=app.emergency_contact_name,
        emergency_contact_phone=app.emergency_contact_phone,
        move_in_date=app.lease_start_date,
        status="Active",
        notes=payload.comments,
    )
    db.add(tenant)
    db.flush()

    unit_num = "TBD"
    if app.unit_id:
        unit = db.query(Unit).filter(Unit.id == app.unit_id).first()
        if unit:
            unit.occupancy_status = "Occupied"
            unit_num = unit.unit_number

        db.add(
            Lease(
                lease_number=f"LSE-{uuid.uuid4().hex[:8].upper()}",
                tenant_id=tenant.id,
                property_id=app.property_id,
                unit_id=app.unit_id,
                start_date=app.lease_start_date,
                end_date=app.lease_end_date,
                monthly_rent=app.monthly_rent,
                security_deposit=app.monthly_rent,
                status="Active",
                renewal_status="Active",
            )
        )

    for doc in app.documents:
        doc.tenant_id = tenant.id

    checklist = [
        {"item": "Tenant profile created", "completed": True},
        {"item": "Documents archived securely", "completed": len(app.documents) > 0},
        {"item": "Welcome email dispatched", "completed": True},
        {"item": "Keys & move-in inspection scheduled", "completed": False},
    ]

    app.status = "Approved"
    app.approved_tenant_id = tenant.id
    app.reviewer_comments = payload.comments
    app.reviewed_by = actor
    app.reviewed_at = now
    app.human_intervention_seconds += payload.human_intervention_seconds
    app.checklist_json = json.dumps(checklist)

    prop = db.query(Property).filter(Property.id == app.property_id).first()
    _email.send_welcome_email(
        db, tenant.email, tenant.full_name, prop.name if prop else "Property", unit_num, tenant.id
    )

    record_workflow_execution(
        db=db,
        workflow_name="tenant_onboarding",
        trigger_source="admin_review",
        entity_type="onboarding_application",
        entity_id=app.id,
        status="Success",
        automated_seconds=app.processing_seconds,
        human_intervention_seconds=app.human_intervention_seconds,
        estimated_manual_minutes=settings.baseline_manual_onboarding_minutes,
        metadata={"tenant_id": tenant.id},
    )
    record_audit_log(
        db=db,
        workflow_name="tenant_onboarding",
        entity_type="onboarding_application",
        entity_id=app.id,
        action="APPLICATION_APPROVED",
        previous_state={"status": "Pending Review"},
        new_state={"status": "Approved", "tenant_id": tenant.id},
        actor=actor,
    )
    return app


def reject_onboarding_application(
    db: Session,
    application_id: str,
    payload: OnboardingReviewRequest,
    actor: str,
) -> OnboardingApplication:
    """Reject an application or request missing documents."""
    app = db.query(OnboardingApplication).filter(OnboardingApplication.id == application_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Onboarding application not found.")

    prev_status = app.status
    now = datetime.now(timezone.utc)
    if payload.missing_items:
        app.status = "Info Requested"
        _email.send_missing_document_request(db, app.email, app.full_name, payload.missing_items, app.id)
    else:
        app.status = "Rejected"

    app.reviewer_comments = payload.comments
    app.reviewed_by = actor
    app.reviewed_at = now
    app.human_intervention_seconds += payload.human_intervention_seconds

    record_audit_log(
        db=db,
        workflow_name="tenant_onboarding",
        entity_type="onboarding_application",
        entity_id=app.id,
        action="APPLICATION_REJECTED" if app.status == "Rejected" else "MISSING_INFO_REQUESTED",
        previous_state={"status": prev_status},
        new_state={"status": app.status, "comments": payload.comments},
        actor=actor,
    )
    return app
