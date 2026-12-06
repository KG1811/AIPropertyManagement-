# Tenant Onboarding SOP
1. **Application**: Submit applicant details via `Tenant Onboarding` page or `POST /api/v1/onboarding`.
2. **Document Upload**: Upload PDF/PNG/JPG documents. System validates file headers, runs PyPDF/Tesseract OCR, and extracts structured fields.
3. **Validation Review**: Review flagged mismatches (name, rent, dates, unreadable files).
4. **Human Approval**: Property Manager clicks `Approve & Register Tenant` (creating Tenant, Lease, Unit occupancy, and Welcome Email) or `Request Missing Info / Reject`. Note: No automated legal KYC is claimed.
