"""Tenant onboarding and document OCR/AI extraction API routes."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from backend.database.session import get_db
from backend.models.auth import User
from backend.models.onboarding import OnboardingApplication
from backend.schemas.onboarding import (
    OnboardingCreate,
    OnboardingOut,
    OnboardingReviewRequest,
    TenantDocumentOut,
)
from backend.security.auth import (
    ROLE_ADMIN,
    ROLE_PROPERTY_MANAGER,
    ROLE_VIEWER,
    get_current_user,
    require_roles,
)
from backend.services.onboarding_service import (
    approve_onboarding_application,
    create_onboarding_application,
    process_onboarding_document,
    reject_onboarding_application,
)

router = APIRouter(prefix="/onboarding", tags=["Onboarding"])


@router.get("", response_model=List[OnboardingOut])
def list_applications(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER, ROLE_VIEWER)),
) -> List[OnboardingOut]:
    query = db.query(OnboardingApplication).options(joinedload(OnboardingApplication.documents))
    if status_filter:
        query = query.filter(OnboardingApplication.status == status_filter)
    return query.order_by(OnboardingApplication.created_at.desc()).limit(limit).all()


@router.post("", response_model=OnboardingOut, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: OnboardingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OnboardingOut:
    app = create_onboarding_application(db, payload, actor=current_user.email)
    db.commit()
    db.refresh(app)
    return app


@router.post("/{application_id}/documents", response_model=TenantDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    application_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TenantDocumentOut:
    content = await file.read()
    doc = process_onboarding_document(
        db=db,
        application_id=application_id,
        filename=file.filename or "document.pdf",
        content=content,
        mime_type=file.content_type or "application/octet-stream",
        actor=current_user.email,
    )
    db.commit()
    db.refresh(doc)
    return doc


@router.post("/{application_id}/approve", response_model=OnboardingOut)
def approve_application(
    application_id: str,
    payload: OnboardingReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
) -> OnboardingOut:
    app = approve_onboarding_application(db, application_id, payload, actor=current_user.email)
    db.commit()
    db.refresh(app)
    return app


@router.post("/{application_id}/reject", response_model=OnboardingOut)
def reject_application(
    application_id: str,
    payload: OnboardingReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
) -> OnboardingOut:
    app = reject_onboarding_application(db, application_id, payload, actor=current_user.email)
    db.commit()
    db.refresh(app)
    return app
