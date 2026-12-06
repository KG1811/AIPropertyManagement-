# Maintenance Operations SOP
1. **Submission**: Tenants or staff submit requests via Dashboard (`Maintenance Management`) or `POST /api/v1/maintenance`.
2. **AI Triage**: LangGraph classifies category, safety risk, and recommended action; Python Decision Engine enforces CRITICAL/HIGH/MEDIUM/LOW priority.
3. **Critical Escalations**: Electrical sparks, fire, gas leaks, or flooding immediately set status to `Escalated`, create an `ApprovalRequest`, and alert `ops-manager@propertyops.local` + Slack.
4. **Vendor Assignment**: Eligible non-critical tickets are auto-assigned to the highest-scoring available vendor.
5. **Resolution**: Staff update status to `Resolved` or `Closed`, recording human intervention seconds for KPI tracking.
