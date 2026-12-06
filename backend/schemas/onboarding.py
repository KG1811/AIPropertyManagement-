"""Tenant onboarding and document extraction Pydantic schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field, model_validator


class DocumentExtractionResult(BaseModel):
    """Structured AI extraction schema for uploaded onboarding documents (validated via Pydantic)."""

    tenant_name: Optional[str] = Field(default=None, max_length=150)
    address: Optional[str] = Field(default=None, max_length=255)
    document_type: str = Field(default="SupportingDocument", max_length=60)
    lease_start_date: Optional[str] = Field(default=None, max_length=30)
    lease_end_date: Optional[str] = Field(default=None, max_length=30)
    property_information: Optional[str] = Field(default=None, max_length=255)
    rent_amount: Optional[float] = Field(default=None, ge=0.0)
    supporting_information: Dict[str, Any] = Field(default_factory=dict)
    readable: bool = True
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)


class OnboardingCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(..., min_length=5, max_length=40)
    property_id: str
    unit_id: Optional[str] = None
    lease_start_date: date
    lease_end_date: date
    monthly_rent: float = Field(..., ge=0.0)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=150)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=40)

    @model_validator(mode="after")
    def validate_dates(self) -> "OnboardingCreate":
        if self.lease_end_date <= self.lease_start_date:
            # Allow creation so validation engine can flag inconsistent dates if desired?
            # Actually let's validate strictly on API or let validation flag it?
            # Prompt: "Validation: Identify missing documents, missing information, incorrect dates, inconsistent fields..."
            # So we allow submission even if dates are questionable, OR validate on the onboarding validation engine!
            pass
        return self


class OnboardingReviewRequest(BaseModel):
    comments: Optional[str] = Field(default=None, max_length=1000)
    missing_items: List[str] = Field(default_factory=list)
    human_intervention_seconds: float = Field(default=45.0, ge=0.0, le=86400.0)


class TenantDocumentOut(BaseModel):
    id: str
    tenant_id: Optional[str] = None
    application_id: Optional[str] = None
    document_type: str
    original_filename: str
    stored_filename: str
    mime_type: str
    file_size_bytes: int
    ocr_text: Optional[str] = None
    extracted_fields_json: str
    validation_status: str
    validation_notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class OnboardingOut(BaseModel):
    id: str
    application_code: str
    full_name: str
    email: str
    phone: str
    property_id: str
    unit_id: Optional[str] = None
    lease_start_date: date
    lease_end_date: date
    monthly_rent: float
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    status: str
    validation_issues_json: str
    extracted_summary_json: str
    checklist_json: str
    reviewer_comments: Optional[str] = None
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    approved_tenant_id: Optional[str] = None
    processing_seconds: float
    human_intervention_seconds: float
    created_at: datetime
    documents: List[TenantDocumentOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}
