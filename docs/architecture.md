# System Architecture & KPI Definitions

## 1. Architecture Overview
1. **Input Sources**: Streamlit Dashboard, Tenant Portal, REST API, CSV/Excel imports, n8n Webhooks.
2. **FastAPI Backend**: JWT Authentication, RBAC (`ADMIN`, `PROPERTY_MANAGER`, `MAINTENANCE_STAFF`, `VIEWER`, `TENANT`), Pydantic validation, SQLAlchemy ORM transactions.
3. **AI Processing (`backend/ai/`)**: LangGraph multi-step maintenance triage (`sanitize_input` -> `ai_classify` -> `safety_guard`), OpenAI structured JSON outputs with Pydantic validation, and deterministic local simulation fallback. Untrusted tenant/OCR inputs are isolated in `<untrusted_data>` tags and scanned for prompt injection.
4. **Deterministic Python Decision Engine (`backend/services/decision_engine.py`)**: Enforces CRITICAL/HIGH/MEDIUM/LOW priority rules, SLA deadlines, RapidFuzz duplicate detection, and multi-factor vendor matching.
5. **Orchestration (`automation/`)**: Three importable n8n JSON workflows (`maintenance_workflow.json`, `onboarding_workflow.json`, `lease_rent_workflow.json`) plus `scripts/run_scheduler.py` APScheduler fallback.
6. **Database**: 20 normalized tables (PostgreSQL primary, SQLite local fallback) managed via Alembic.

## 2. KPI Formulas
- **Time Saved**: `Estimated Manual Processing Time - Automated Processing Time - Human Intervention Time`
  - Demonstration baseline assumptions: Maintenance = 12 min, Onboarding = 25 min, Rent Reminder = 5 min, Lease Renewal = 10 min.
- **Error Rate**: `Failed Workflow Executions / Completed Workflow Executions * 100` (distinguishing technical failures, validation failures, and AI outputs requiring human correction; retries increment `retry_count`, cancelled runs are excluded from completed denominators).
- **SLA Adherence**: `Eligible Resolved Tickets Meeting SLA / Eligible Resolved Tickets * 100` (calculated separately for Response SLA and Resolution SLA).
