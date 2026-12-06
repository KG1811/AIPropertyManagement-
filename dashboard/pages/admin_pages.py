"""Streamlit dashboard pages 6-10: Payments, Analytics, Audit Logs, System Monitoring, Settings."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.utils.api_client import api_get, api_post, api_put


def render_payments() -> None:
    st.title("Payment Management")
    if st.button("Run Daily Rent Reminder Sweep"):
        res = api_post("/api/v1/payments/run-sweep")
        st.success(f"Rent sweep complete: {res}")

    status_f = st.selectbox("Filter Status", ["All", "Pending", "Overdue", "Paid", "Partially Paid"])
    params = {"limit": 200}
    if status_f != "All":
        params["status"] = status_f
    payments = api_get("/api/v1/payments", params)
    if payments:
        df = pd.DataFrame(payments)
        st.dataframe(df[["payment_reference", "amount", "amount_paid", "due_date", "status", "days_overdue", "last_reminder_stage"]], use_container_width=True)
        sel_ref = st.selectbox("Select Payment", [p["payment_reference"] for p in payments])
        pay = next(p for p in payments if p["payment_reference"] == sel_ref)
        c1, c2 = st.columns(2)
        if pay["status"] != "Paid":
            if c1.button("Send Rent Reminder", key=f"rem_{pay['id']}"):
                r = api_post(f"/api/v1/payments/{pay['id']}/remind")
                st.success(f"Reminder {r['status']} to {r['recipient']}")
            if c2.button("Mark as Paid", key=f"paid_{pay['id']}"):
                api_post(f"/api/v1/payments/{pay['id']}/mark-paid", {"payment_method": "Bank Transfer"})
                st.success("Payment marked Paid.")
                st.rerun()
    else:
        st.info("No payment records found.")


def render_analytics() -> None:
    st.title("Automation Analytics & KPIs")
    ts = api_get("/api/v1/analytics/time-saved")
    err = api_get("/api/v1/analytics/error-rate")
    sla = api_get("/api/v1/analytics/sla")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Minutes Saved", ts["total_minutes_saved"])
    c2.metric("Avg Human Intervention", f"{ts['avg_intervention_seconds']}s")
    c3.metric("Workflow Error Rate", f"{err['error_rate_pct']}%")
    c4.metric("Overall SLA Adherence", f"{sla['overall_sla_adherence_pct']}%")

    st.caption(f"Formula: {ts['formula']}")

    if ts["by_workflow"]:
        df_ts = pd.DataFrame(ts["by_workflow"])
        fig = px.bar(df_ts, x="workflow_name", y="minutes_saved", color="workflow_name", title="Minutes Saved by Workflow")
        st.plotly_chart(fig, use_container_width=True)

    col1, col2 = st.columns(2)
    sla_df = pd.DataFrame(
        [{"Priority": k, "Adherence %": v["adherence_pct"], "Resolved": v["eligible_resolved"]} for k, v in sla["by_priority"].items()]
    )
    col1.plotly_chart(px.bar(sla_df, x="Priority", y="Adherence %", title="Resolution SLA Adherence by Priority"), use_container_width=True)

    payments = api_get("/api/v1/payments", {"limit": 200})
    if payments:
        col2.plotly_chart(px.pie(pd.DataFrame(payments), names="status", title="Payment Status Distribution"), use_container_width=True)


def render_audit_logs() -> None:
    st.title("Audit Logs")
    c1, c2 = st.columns(2)
    wf = c1.text_input("Filter by Workflow")
    actor = c2.text_input("Filter by Actor")
    params = {"limit": 200}
    if wf:
        params["workflow_name"] = wf
    if actor:
        params["actor"] = actor
    logs = api_get("/api/v1/audit-logs", params)
    if logs:
        st.dataframe(pd.DataFrame(logs)[["timestamp", "workflow_name", "entity_type", "action", "actor", "execution_status", "error_message"]], use_container_width=True)
    else:
        st.info("No audit logs found.")


def render_system_monitoring() -> None:
    st.title("System Monitoring & Cloud Ops")
    health = api_get("/api/v1/system/health")
    c1, c2, c3 = st.columns(3)
    c1.metric("Backend Status", health["backend"]["status"].upper())
    c2.metric("Database", f"{health['database']['status']} ({health['database']['backend']})")
    c3.metric("n8n Orchestrator", health["n8n"]["status"])

    st.subheader("Integration Modes")
    st.json(health["integrations"])

    st.subheader("Last Successful Execution")
    st.json(health["last_successful_execution"])

    st.subheader("Recent Failures")
    if health["recent_failures"]:
        st.dataframe(pd.DataFrame(health["recent_failures"]), use_container_width=True)
    else:
        st.success("No recent workflow failures.")


def render_settings() -> None:
    st.title("Platform Settings")
    cfg = api_get("/api/v1/system/settings")
    st.info("Secret credentials are masked and never displayed in the UI.")

    with st.form("settings_form"):
        st.subheader("SLA Thresholds (Minutes)")
        c1, c2 = st.columns(2)
        crit_resp = c1.number_input("Critical Response SLA (min)", value=int(cfg["sla_thresholds"]["CRITICAL"]["response"]), min_value=1)
        crit_res = c2.number_input("Critical Resolution SLA (min)", value=int(cfg["sla_thresholds"]["CRITICAL"]["resolution"]), min_value=5)

        st.subheader("Simulation Mode Toggles")
        email_sim = st.checkbox("Email Simulation Mode", value=bool(cfg["email"]["simulation_mode"]))
        slack_sim = st.checkbox("Slack Simulation Mode", value=bool(cfg["slack"]["simulation_mode"]))
        ai_sim = st.checkbox("AI Simulation Mode", value=bool(cfg["ai"]["simulation_mode"]))

        if st.form_submit_button("Save Settings"):
            try:
                api_put(
                    "/api/v1/system/settings",
                    {
                        "sla_critical_response_minutes": crit_resp,
                        "sla_critical_resolution_minutes": crit_res,
                        "email_simulation_mode": email_sim,
                        "slack_simulation_mode": slack_sim,
                        "ai_simulation_mode": ai_sim,
                    },
                )
                st.success("Settings updated.")
            except Exception as exc:
                st.error(f"Update failed (ADMIN role required): {exc}")
