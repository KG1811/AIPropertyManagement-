# Process Mapping: Existing vs. Automated Workflows

## 1. Maintenance Request Handling
- **Before (Manual)**: Tenant emails/texts -> Staff reads message -> Manually guesses urgency -> Checks spreadsheet for vendor -> Emails vendor -> Manually tracks SLA.
- **After (Automated)**: Tenant submits form/webhook -> LangGraph AI classifies & extracts fields -> Python Decision Engine enforces priority, checks duplicates, calculates SLA -> Auto-assigns best vendor OR escalates CRITICAL issues to Manager -> Sends Email/Slack notifications -> Logs audit & KPI timing.

## 2. Tenant Onboarding
- **Before (Manual)**: Applicant emails PDFs/images -> Staff manually reads documents -> Re-types fields into spreadsheet -> Manually checks for missing info -> Sends welcome email.
- **After (Automated)**: Application submitted -> Documents validated (type/size/magic bytes) -> PyPDF/Tesseract OCR extracts text -> AI extracts structured fields -> Validation engine flags mismatches/missing docs -> Manager reviews & approves in Dashboard -> Atomically creates Tenant, Lease, Unit occupancy, and sends Welcome Email.

## 3. Lease Renewal & Rent Reminders
- **Before (Manual)**: Staff checks Excel dates weekly -> Manually drafts 60/30/7-day lease emails and overdue rent reminders -> Risk of duplicate or missed reminders.
- **After (Automated)**: Daily n8n / APScheduler sweep -> Evaluates lease expiry (60/30/7/Expired) and rent due/overdue (-5/0/+3/+7 days) -> Strictly excludes Paid payments -> Prevents duplicate stage reminders -> Sends Email/Slack escalations -> Logs audit trail.
