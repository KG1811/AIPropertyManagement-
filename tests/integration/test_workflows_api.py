"""Integration tests for API endpoints, RBAC, maintenance, onboarding, leases, payments, and health."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from backend.models.lease_payment import Lease, Payment
from backend.models.maintenance import Vendor
from backend.models.property import Property, Tenant, Unit


def _seed_portfolio(db_session):
    prop = Property(
        property_code="PROP-T1",
        name="Test Commons",
        address="100 Test Way",
        city="Austin",
        state="TX",
        postal_code="78701",
        total_units=1,
    )
    db_session.add(prop)
    db_session.flush()
    unit = Unit(property_id=prop.id, unit_number="101", monthly_rent=1850.0)
    db_session.add(unit)
    db_session.flush()
    tenant = Tenant(
        tenant_code="TEN-T1",
        full_name="Jordan Taylor",
        email="jordan.test@example.com",
        phone="555-0101",
        property_id=prop.id,
        unit_id=unit.id,
    )
    vendor = Vendor(
        vendor_code="VND-T1",
        name="Alex Plumber",
        company_name="Austin Plumbing Co",
        email="alex@vendors.local",
        phone="555-0202",
        specialty="Plumbing",
        service_city="Austin",
        is_available=True,
        active_workload=0,
        max_workload=5,
        emergency_capable=True,
    )
    db_session.add_all([tenant, vendor])
    db_session.commit()
    return prop, unit, tenant, vendor


def test_rbac_blocks_viewer_from_creating_property(client, viewer_headers):
    resp = client.post(
        "/api/v1/properties",
        headers=viewer_headers,
        json={
            "name": "Unauthorized Prop",
            "address": "1 Way",
            "city": "Austin",
            "state": "TX",
            "postal_code": "78701",
        },
    )
    assert resp.status_code == 403


def test_maintenance_workflow_vendor_assignment_and_duplicate_detection(client, db_session, admin_headers):
    prop, unit, tenant, _vendor = _seed_portfolio(db_session)

    # First plumbing leak ticket -> auto-assigned
    r1 = client.post(
        "/api/v1/maintenance",
        headers=admin_headers,
        json={
            "tenant_id": tenant.id,
            "property_id": prop.id,
            "unit_id": unit.id,
            "reported_category": "Plumbing",
            "location_in_unit": "Bathroom",
            "description": "Major water leak under bathroom sink.",
        },
    )
    assert r1.status_code == 201
    d1 = r1.json()
    assert d1["priority"] == "HIGH"
    assert d1["status"] == "Assigned"
    assert d1["assigned_vendor_id"] is not None

    # Second similar ticket -> flagged as potential duplicate without discarding
    r2 = client.post(
        "/api/v1/maintenance",
        headers=admin_headers,
        json={
            "tenant_id": tenant.id,
            "property_id": prop.id,
            "unit_id": unit.id,
            "reported_category": "Plumbing",
            "location_in_unit": "Bathroom",
            "description": "Major water leak under bathroom sink again.",
        },
    )
    assert r2.status_code == 201
    assert r2.json()["is_potential_duplicate"] is True


def test_onboarding_ocr_validation_and_approval(client, db_session, admin_headers):
    prop, unit, _t, _v = _seed_portfolio(db_session)
    r_app = client.post(
        "/api/v1/onboarding",
        headers=admin_headers,
        json={
            "full_name": "Jordan Taylor",
            "email": "new.applicant@example.com",
            "phone": "555-0999",
            "property_id": prop.id,
            "unit_id": unit.id,
            "lease_start_date": str(date.today()),
            "lease_end_date": str(date.today() + timedelta(days=365)),
            "monthly_rent": 1850.0,
        },
    )
    assert r_app.status_code == 201
    app_id = r_app.json()["id"]

    sample_pdf = Path(__file__).resolve().parent.parent.parent / "documents" / "sample_documents" / "sample_lease_agreement.pdf"
    r_doc = client.post(
        f"/api/v1/onboarding/{app_id}/documents",
        headers=admin_headers,
        files={"file": ("sample_lease_agreement.pdf", sample_pdf.read_bytes(), "application/pdf")},
    )
    assert r_doc.status_code == 201
    assert r_doc.json()["validation_status"] == "Validated"

    r_ok = client.post(
        f"/api/v1/onboarding/{app_id}/approve",
        headers=admin_headers,
        json={"comments": "All docs verified", "human_intervention_seconds": 40.0},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "Approved"
    assert r_ok.json()["approved_tenant_id"] is not None


def test_lease_and_rent_sweeps_prevent_duplicates_and_exclude_paid(client, db_session, admin_headers):
    prop, unit, tenant, _v = _seed_portfolio(db_session)
    lease = Lease(
        lease_number="LSE-TEST1",
        tenant_id=tenant.id,
        property_id=prop.id,
        unit_id=unit.id,
        start_date=date.today() - timedelta(days=335),
        end_date=date.today() + timedelta(days=30),
        monthly_rent=1850.0,
        status="Active",
    )
    db_session.add(lease)
    db_session.flush()

    paid_pmt = Payment(
        payment_reference="PAY-PAID1",
        tenant_id=tenant.id,
        lease_id=lease.id,
        amount=1850.0,
        amount_paid=1850.0,
        due_date=date.today() - timedelta(days=5),
        paid_date=date.today() - timedelta(days=5),
        status="Paid",
    )
    overdue_pmt = Payment(
        payment_reference="PAY-OVR1",
        tenant_id=tenant.id,
        lease_id=lease.id,
        amount=1850.0,
        amount_paid=0.0,
        due_date=date.today() - timedelta(days=4),
        status="Pending",
    )
    db_session.add_all([paid_pmt, overdue_pmt])
    db_session.commit()

    # First sweep sends reminders
    r1 = client.post("/api/v1/leases/run-sweep", headers=admin_headers)
    assert r1.status_code == 200
    assert r1.json()["reminders_sent"] == 1

    # Second sweep skips duplicate
    r2 = client.post("/api/v1/leases/run-sweep", headers=admin_headers)
    assert r2.json()["reminders_sent"] == 0
    assert r2.json()["skipped_duplicates"] == 1

    # Rent sweep sends only for overdue_pmt, never paid_pmt
    p1 = client.post("/api/v1/payments/run-sweep", headers=admin_headers)
    assert p1.status_code == 200
    assert p1.json()["reminders_sent"] == 1

    # Attempting manual remind on Paid payment is blocked
    p_paid = client.post(f"/api/v1/payments/{paid_pmt.id}/remind", headers=admin_headers)
    assert p_paid.status_code == 400


def test_health_and_audit_logs(client, admin_headers):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    sh = client.get("/api/v1/system/health", headers=admin_headers)
    assert sh.status_code == 200
    assert sh.json()["database"]["connected"] is True

    al = client.get("/api/v1/audit-logs", headers=admin_headers)
    assert al.status_code == 200


def test_login_validation_and_authentication(client, db_session):
    from backend.models.auth import Role, User
    from backend.security.auth import hash_password

    admin_role = db_session.query(Role).filter(Role.name == "ADMIN").first()
    db_session.add(
        User(
            email="admin@propertyops.com",
            full_name="Demo Admin",
            hashed_password=hash_password("Admin@123"),
            role_id=admin_role.id,
            is_active=True,
        )
    )
    db_session.commit()

    # 1. Valid login succeeds
    ok = client.post("/api/v1/auth/login", json={"email": "admin@propertyops.com", "password": "Admin@123"})
    assert ok.status_code == 200
    assert "access_token" in ok.json()
    assert ok.json()["user"]["email"] == "admin@propertyops.com"

    # 2. Invalid credentials rejected (401)
    bad_pwd = client.post("/api/v1/auth/login", json={"email": "admin@propertyops.com", "password": "WrongPassword!"})
    assert bad_pwd.status_code == 401

    # 3. Invalid email format rejected with 422 validation error
    bad_email = client.post("/api/v1/auth/login", json={"email": "not-an-email", "password": "Admin@123"})
    assert bad_email.status_code == 422
    local_email = client.post("/api/v1/auth/login", json={"email": "admin@propertyops.local", "password": "Admin@123"})
    assert local_email.status_code == 422
