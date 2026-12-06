"""AI PropertyOps Automation Platform - Enterprise Streamlit Dashboard."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from dashboard.pages.admin_pages import (
    render_analytics,
    render_audit_logs,
    render_payments,
    render_settings,
    render_system_monitoring,
)
from dashboard.pages.ops_pages import (
    render_leases,
    render_maintenance,
    render_onboarding,
    render_overview,
    render_tenants,
)
from dashboard.utils.api_client import api_login

st.set_page_config(
    page_title="AI PropertyOps Automation Platform",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)


def render_login() -> None:
    st.title("AI PropertyOps Automation Platform")
    st.caption("Enterprise Property Management & AI Workflow Automation (Project ID 40845917)")

    col1, col2 = st.columns([1, 1])
    with col1:
        with st.form("login_form"):
            email = st.text_input("Email", value="admin@propertyops.com")
            password = st.text_input("Password", type="password", value="Admin@123")
            if st.form_submit_button("Sign In"):
                try:
                    data = api_login(email, password)
                    st.session_state["access_token"] = data["access_token"]
                    st.session_state["user"] = data["user"]
                    st.rerun()
                except Exception as exc:
                    st.error(f"Login failed: {exc}")

    with col2:
        st.markdown(
            """
            **Demo Accounts (Local Development):**
            - `admin@propertyops.com` / `Admin@123` (`ADMIN`)
            - `manager@propertyops.local` / `Manager@123` (`PROPERTY_MANAGER`)
            - `staff@propertyops.local` / `Staff@123` (`MAINTENANCE_STAFF`)
            - `viewer@propertyops.local` / `Viewer@123` (`VIEWER`)
            - `tenant@propertyops.local` / `Tenant@123` (`TENANT`)
            """
        )


def main() -> None:
    if "access_token" not in st.session_state:
        render_login()
        return

    user = st.session_state.get("user", {})
    with st.sidebar:
        st.markdown(f"### AI PropertyOps")
        st.caption(f"Signed in as **{user.get('full_name', '')}** (`{user.get('role', '')}`)")
        page = st.radio(
            "Navigation",
            [
                "Overview",
                "Tenant Management",
                "Maintenance Management",
                "Tenant Onboarding",
                "Lease Management",
                "Payment Management",
                "Analytics",
                "Audit Logs",
                "System Monitoring",
                "Settings",
            ],
        )
        if st.button("Sign Out"):
            st.session_state.clear()
            st.rerun()

    pages = {
        "Overview": render_overview,
        "Tenant Management": render_tenants,
        "Maintenance Management": render_maintenance,
        "Tenant Onboarding": render_onboarding,
        "Lease Management": render_leases,
        "Payment Management": render_payments,
        "Analytics": render_analytics,
        "Audit Logs": render_audit_logs,
        "System Monitoring": render_system_monitoring,
        "Settings": render_settings,
    }
    pages[page]()


if __name__ == "__main__":
    main()
