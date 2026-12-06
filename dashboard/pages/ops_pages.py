"""Streamlit dashboard pages 1-5: Overview, Tenants, Maintenance, Onboarding, Leases."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.utils.api_client import api_get, api_post, api_put, api_upload_file


def render_overview() -> None:
    st.title("Operations Overview")
    overview = api_get("/api/v1/analytics/overview")
    p = overview["portfolio"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Properties", p["total_properties"])
    c2.metric("Total Tenants", p["total_tenants"])
    c3.metric("Active Leases", p["active_leases"])
    c4.metric("Open Tickets", p["open_tickets"])

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Pending Onboarding", p["pending_onboarding"])
    c6.metric("Overdue Payments", p["overdue_payments"])
    c7.metric("Automation Success Rate", f"{overview['automation_success_rate_pct']}%")
    c8.metric("Total Time Saved", f"{overview['total_hours_saved']} hrs ({overview['total_minutes_saved']} min)")

    st.divider()
    col_l, col_r = st.columns(2)

    tickets = api_get("/api/v1/maintenance", {"limit": 200})
    if tickets:
        df_t = pd.DataFrame(tickets)
        fig_prio = px.pie(df_t, names="priority", title="Maintenance Tickets by Priority", hole=0.4)
        col_l.plotly_chart(fig_prio, use_container_width=True)

    workflows = api_get("/api/v1/analytics/workflows", {"limit": 100})
    if workflows:
        df_w = pd.DataFrame(workflows)
        fig_wf = px.bar(
            df_w.groupby("workflow_name", as_index=False)["time_saved_minutes"].sum(),
            x="workflow_name",
            y="time_saved_minutes",
            title="Time Saved by Workflow (Minutes)",
            color="workflow_name",
        )
        col_r.plotly_chart(fig_wf, use_container_width=True)

    st.subheader("Recent Audit Activity")
    logs = api_get("/api/v1/audit-logs", {"limit": 10})
    if logs:
        st.dataframe(pd.DataFrame(logs)[["timestamp", "workflow_name", "action", "actor", "execution_status"]], use_container_width=True)


def render_tenants() -> None:
    st.title("Tenant Management")
    col1, col2 = st.columns([2, 1])
    search = col1.text_input("Search by name, email, or tenant code")
    status_f = col2.selectbox("Status", ["All", "Active", "Inactive"])

    params = {"limit": 200}
    if search:
        params["search"] = search
    if status_f != "All":
        params["status"] = status_f

    tenants = api_get("/api/v1/tenants", params)
    if tenants:
        df = pd.DataFrame(tenants)
        st.dataframe(df[["tenant_code", "full_name", "email", "phone", "status", "move_in_date"]], use_container_width=True)
    else:
        st.info("No tenants matched your filters.")

    with st.expander("Add New Tenant"):
        props = api_get("/api/v1/properties")
        prop_map = {f"{p['property_code']} - {p['name']}": p["id"] for p in props}
        with st.form("create_tenant_form"):
            name = st.text_input("Full Name")
            email = st.text_input("Email")
            phone = st.text_input("Phone")
            prop_label = st.selectbox("Property", list(prop_map.keys())) if prop_map else None
            if st.form_submit_button("Create Tenant"):
                if name and email and phone:
                    api_post(
                        "/api/v1/tenants",
                        {
                            "full_name": name,
                            "email": email,
                            "phone": phone,
                            "property_id": prop_map[prop_label] if prop_label else None,
                        },
                    )
                    st.success("Tenant created.")
                    st.rerun()
                else:
                    st.error("Name, email, and phone are required.")


def render_maintenance() -> None:
    st.title("AI Maintenance Management")

    with st.expander("Submit New Maintenance Request (AI Triage)", expanded=False):
        tenants = api_get("/api/v1/tenants", {"limit": 100})
        props = api_get("/api/v1/properties", {"limit": 50})
        t_map = {f"{t['tenant_code']} - {t['full_name']}": t for t in tenants}
        p_map = {f"{p['property_code']} - {p['name']}": p["id"] for p in props}
        with st.form("new_ticket_form"):
            t_label = st.selectbox("Tenant", list(t_map.keys())) if t_map else None
            p_label = st.selectbox("Property", list(p_map.keys())) if p_map else None
            cat = st.selectbox("Reported Category", ["General", "Electrical", "Plumbing", "HVAC", "Appliances", "Security & Access"])
            loc = st.text_input("Location in Unit", value="Kitchen")
            desc = st.text_area("Issue Description", placeholder="e.g., Electrical sparks coming from kitchen outlet...")
            emergency = st.checkbox("Tenant Marked as Emergency")
            if st.form_submit_button("Submit & Run AI Triage"):
                if t_label and p_label and desc.strip():
                    res = api_post(
                        "/api/v1/maintenance",
                        {
                            "tenant_id": t_map[t_label]["id"],
                            "property_id": p_map[p_label],
                            "reported_category": cat,
                            "location_in_unit": loc,
                            "description": desc,
                            "emergency_reported": emergency,
                            "trigger_source": "streamlit_dashboard",
                        },
                    )
                    st.success(f"Ticket {res['ticket_number']} created! Priority: {res['priority']} | Status: {res['status']}")
                    st.rerun()
                else:
                    st.error("Please select tenant, property, and enter a description.")

    c1, c2 = st.columns(2)
    prio_f = c1.selectbox("Filter Priority", ["All", "CRITICAL", "HIGH", "MEDIUM", "LOW"])
    stat_f = c2.selectbox("Filter Status", ["All", "New", "Classified", "Awaiting Review", "Assigned", "In Progress", "Escalated", "Resolved", "Closed"])
    params = {"limit": 200}
    if prio_f != "All":
        params["priority"] = prio_f
    if stat_f != "All":
        params["status"] = stat_f

    tickets = api_get("/api/v1/maintenance", params)
    if tickets:
        df = pd.DataFrame(tickets)
        st.dataframe(
            df[["ticket_number", "classified_category", "priority", "status", "safety_risk", "is_potential_duplicate", "escalated", "created_at"]],
            use_container_width=True,
        )

        selected_num = st.selectbox("Select Ticket to Manage", [t["ticket_number"] for t in tickets])
        ticket = next(t for t in tickets if t["ticket_number"] == selected_num)
        st.markdown(f"**Description:** {ticket['description']}")
        col_a, col_b, col_c = st.columns(3)
        if col_a.button("Auto-Assign Vendor", key=f"assign_{ticket['id']}"):
            api_post(f"/api/v1/maintenance/{ticket['id']}/assign", {"human_intervention_seconds": 15.0})
            st.success("Vendor assigned.")
            st.rerun()
        if col_b.button("Escalate to Manager", key=f"esc_{ticket['id']}"):
            api_post(f"/api/v1/maintenance/{ticket['id']}/escalate", {"reason": "Escalated from dashboard", "human_intervention_seconds": 20.0})
            st.warning("Ticket escalated.")
            st.rerun()
        if col_c.button("Mark Resolved", key=f"res_{ticket['id']}"):
            api_put(f"/api/v1/maintenance/{ticket['id']}", {"status": "Resolved", "human_intervention_seconds": 30.0})
            st.success("Ticket marked Resolved.")
            st.rerun()
    else:
        st.info("No maintenance tickets found.")


def render_onboarding() -> None:
    st.title("AI Tenant Onboarding")

    with st.expander("Submit New Onboarding Application"):
        props = api_get("/api/v1/properties")
        p_map = {f"{p['property_code']} - {p['name']}": p["id"] for p in props}
        with st.form("onboarding_form"):
            full_name = st.text_input("Applicant Full Name")
            email = st.text_input("Applicant Email")
            phone = st.text_input("Phone")
            p_label = st.selectbox("Property", list(p_map.keys())) if p_map else None
            start_dt = st.date_input("Lease Start Date", value=date.today() + timedelta(days=7))
            end_dt = st.date_input("Lease End Date", value=date.today() + timedelta(days=372))
            rent = st.number_input("Monthly Rent ($)", min_value=100.0, value=1850.0)
            if st.form_submit_button("Submit Application"):
                if full_name and email and phone and p_label:
                    app = api_post(
                        "/api/v1/onboarding",
                        {
                            "full_name": full_name,
                            "email": email,
                            "phone": phone,
                            "property_id": p_map[p_label],
                            "lease_start_date": str(start_dt),
                            "lease_end_date": str(end_dt),
                            "monthly_rent": rent,
                        },
                    )
                    st.success(f"Application {app['application_code']} created!")
                    st.rerun()

    apps = api_get("/api/v1/onboarding", {"limit": 100})
    if apps:
        df = pd.DataFrame(apps)
        st.dataframe(df[["application_code", "full_name", "email", "monthly_rent", "status", "created_at"]], use_container_width=True)

        sel_code = st.selectbox("Review Application", [a["application_code"] for a in apps])
        app = next(a for a in apps if a["application_code"] == sel_code)
        st.write("**Validation Issues:**", json.loads(app["validation_issues_json"]))

        uploaded = st.file_uploader("Upload Supporting Document (PDF/PNG/JPG)", type=["pdf", "png", "jpg", "jpeg"])
        if uploaded and st.button("Process Document with OCR & AI"):
            doc = api_upload_file(
                f"/api/v1/onboarding/{app['id']}/documents",
                uploaded.name,
                uploaded.getvalue(),
                uploaded.type or "application/octet-stream",
            )
            st.success(f"Document processed: {doc['document_type']} ({doc['validation_status']})")
            st.rerun()

        c1, c2 = st.columns(2)
        if c1.button("Approve & Register Tenant", key=f"app_ok_{app['id']}"):
            api_post(f"/api/v1/onboarding/{app['id']}/approve", {"comments": "Approved via dashboard", "human_intervention_seconds": 45.0})
            st.success("Application approved and tenant registered!")
            st.rerun()
        if c2.button("Request Missing Info / Reject", key=f"app_rej_{app['id']}"):
            api_post(f"/api/v1/onboarding/{app['id']}/reject", {"comments": "Missing required documents", "missing_items": ["Government ID", "Proof of Income"], "human_intervention_seconds": 30.0})
            st.warning("Missing document request sent.")
            st.rerun()


def render_leases() -> None:
    st.title("Lease Management")
    if st.button("Run Daily Lease Renewal Sweep"):
        res = api_post("/api/v1/leases/run-sweep")
        st.success(f"Lease sweep complete: {res}")

    leases = api_get("/api/v1/leases", {"limit": 200})
    if leases:
        df = pd.DataFrame(leases)
        st.dataframe(df[["lease_number", "start_date", "end_date", "monthly_rent", "status", "renewal_status", "last_reminder_stage"]], use_container_width=True)
    else:
        st.info("No leases found.")
