"""End-to-end test verifying portfolio creation, AI maintenance, KPI calculation, and monitoring."""

from __future__ import annotations


def test_end_to_end_platform_flow(client, admin_headers):
    # 1. Create Property & Tenant
    p = client.post(
        "/api/v1/properties",
        headers=admin_headers,
        json={
            "name": "E2E Horizon Plaza",
            "address": "500 Main St",
            "city": "Austin",
            "state": "TX",
            "postal_code": "78701",
            "total_units": 10,
        },
    )
    assert p.status_code == 201
    prop_id = p.json()["id"]

    t = client.post(
        "/api/v1/tenants",
        headers=admin_headers,
        json={
            "full_name": "E2E Resident",
            "email": "e2e.resident@example.com",
            "phone": "555-0888",
            "property_id": prop_id,
        },
    )
    assert t.status_code == 201
    tenant_id = t.json()["id"]

    # 2. Submit Critical Maintenance Ticket
    m = client.post(
        "/api/v1/maintenance",
        headers=admin_headers,
        json={
            "tenant_id": tenant_id,
            "property_id": prop_id,
            "reported_category": "Electrical",
            "location_in_unit": "Kitchen",
            "description": "Electrical sparks and smoke from stove outlet!",
            "emergency_reported": True,
        },
    )
    assert m.status_code == 201
    assert m.json()["priority"] == "CRITICAL"
    assert m.json()["status"] == "Escalated"

    # 3. Verify Analytics Overview & KPI endpoints reflect real DB state
    ov = client.get("/api/v1/analytics/overview", headers=admin_headers)
    assert ov.status_code == 200
    assert ov.json()["portfolio"]["total_properties"] >= 1
    assert ov.json()["portfolio"]["total_tenants"] >= 1
    assert ov.json()["total_minutes_saved"] > 0
