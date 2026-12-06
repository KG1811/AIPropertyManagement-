"""Seed the database with RBAC roles, demo users, synthetic datasets, and sample operational logs."""

from __future__ import annotations

import csv
import json
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.database.session import SessionLocal, init_db
from backend.models.auth import Role, User
from backend.models.lease_payment import Lease, Payment
from backend.models.maintenance import MaintenanceCategory, MaintenanceTicket, Vendor
from backend.models.onboarding import OnboardingApplication
from backend.models.operations import AuditLog, WorkflowExecution
from backend.models.property import Property, Tenant, Unit
from backend.security.auth import ROLE_PERMISSIONS, hash_password
from scripts.generate_data import generate_all_datasets

DATA_DIR = BASE_DIR / "data"


def _read_csv(name: str) -> list[dict]:
    with (DATA_DIR / name).open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def seed_all() -> None:
    init_db()
    if not (DATA_DIR / "tenants.csv").exists():
        generate_all_datasets()

    db = SessionLocal()
    try:
        # 1. Roles
        role_map: dict[str, Role] = {}
        for role_name, perms in ROLE_PERMISSIONS.items():
            role = db.query(Role).filter(Role.name == role_name).first()
            if not role:
                role = Role(
                    name=role_name,
                    description=f"{role_name} access role",
                    permissions_json=json.dumps(perms),
                )
                db.add(role)
                db.flush()
            role_map[role_name] = role

        # 2. Maintenance Categories
        categories = [
            ("Electrical", "Electrical Services", "HIGH", True),
            ("Plumbing", "Plumbing & Water Systems", "HIGH", False),
            ("HVAC", "HVAC & Climate Control", "MEDIUM", False),
            ("Fire & Gas Safety", "Emergency Safety Response", "CRITICAL", True),
            ("Security & Access", "Building Security & Locksmith", "HIGH", True),
            ("Appliances", "Appliance Repair", "MEDIUM", False),
            ("General Maintenance", "General Building Maintenance", "LOW", False),
        ]
        for name, dept, prio, sens in categories:
            if not db.query(MaintenanceCategory).filter(MaintenanceCategory.name == name).first():
                db.add(
                    MaintenanceCategory(
                        name=name,
                        department=dept,
                        default_priority=prio,
                        safety_sensitive=sens,
                    )
                )

        # 3. Properties, Units, Tenants, Vendors (idempotent check)
        if db.query(Property).count() == 0:
            for row in _read_csv("properties.csv"):
                db.add(
                    Property(
                        id=row["id"],
                        property_code=row["property_code"],
                        name=row["name"],
                        address=row["address"],
                        city=row["city"],
                        state=row["state"],
                        postal_code=row["postal_code"],
                        property_type=row["property_type"],
                        total_units=int(row["total_units"]),
                        manager_name=row["manager_name"],
                        manager_email=row["manager_email"],
                        status=row["status"],
                    )
                )
            db.flush()

            for row in _read_csv("units.csv"):
                db.add(
                    Unit(
                        id=row["id"],
                        property_id=row["property_id"],
                        unit_number=row["unit_number"],
                        floor=int(row["floor"]),
                        bedrooms=int(row["bedrooms"]),
                        bathrooms=float(row["bathrooms"]),
                        sqft=int(row["sqft"]),
                        monthly_rent=float(row["monthly_rent"]),
                        occupancy_status=row["occupancy_status"],
                    )
                )
            db.flush()

            for row in _read_csv("tenants.csv"):
                db.add(
                    Tenant(
                        id=row["id"],
                        tenant_code=row["tenant_code"],
                        full_name=row["full_name"],
                        email=row["email"],
                        phone=row["phone"],
                        property_id=row["property_id"],
                        unit_id=row["unit_id"],
                        emergency_contact_name=row["emergency_contact_name"],
                        emergency_contact_phone=row["emergency_contact_phone"],
                        move_in_date=date.fromisoformat(row["move_in_date"]),
                        status=row["status"],
                    )
                )
            db.flush()

            for row in _read_csv("vendors.csv"):
                db.add(
                    Vendor(
                        id=row["id"],
                        vendor_code=row["vendor_code"],
                        name=row["name"],
                        company_name=row["company_name"],
                        email=row["email"],
                        phone=row["phone"],
                        specialty=row["specialty"],
                        service_city=row["service_city"],
                        is_available=row["is_available"] == "True",
                        active_workload=int(row["active_workload"]),
                        max_workload=int(row["max_workload"]),
                        hourly_rate=float(row["hourly_rate"]),
                        rating=float(row["rating"]),
                        emergency_capable=row["emergency_capable"] == "True",
                    )
                )
            db.flush()

            now = datetime.now(timezone.utc)
            for row in _read_csv("maintenance.csv"):
                is_resolved = row["status"] in {"Resolved", "Closed"}
                db.add(
                    MaintenanceTicket(
                        id=row["id"],
                        ticket_number=row["ticket_number"],
                        tenant_id=row["tenant_id"],
                        property_id=row["property_id"],
                        unit_id=row["unit_id"],
                        reported_category=row["reported_category"],
                        classified_category=row["classified_category"],
                        location_in_unit=row["location_in_unit"],
                        description=row["description"],
                        priority=row["priority"],
                        status=row["status"],
                        emergency_reported=row["emergency_reported"] == "True",
                        first_response_at=now - timedelta(hours=2),
                        response_sla_due_at=now - timedelta(hours=1),
                        resolution_sla_due_at=now + timedelta(hours=24),
                        resolved_at=(now - timedelta(hours=1)) if is_resolved else None,
                        response_sla_met=True,
                        resolution_sla_met=True if is_resolved else None,
                        automated_processing_seconds=1.45,
                        human_intervention_seconds=35.0 if row["priority"] == "CRITICAL" else 0.0,
                    )
                )

            for row in _read_csv("leases.csv"):
                db.add(
                    Lease(
                        id=row["id"],
                        lease_number=row["lease_number"],
                        tenant_id=row["tenant_id"],
                        property_id=row["property_id"],
                        unit_id=row["unit_id"],
                        start_date=date.fromisoformat(row["start_date"]),
                        end_date=date.fromisoformat(row["end_date"]),
                        monthly_rent=float(row["monthly_rent"]),
                        security_deposit=float(row["security_deposit"]),
                        status=row["status"],
                        renewal_status=row["status"],
                    )
                )
            db.flush()

            for row in _read_csv("payments.csv"):
                db.add(
                    Payment(
                        id=row["id"],
                        payment_reference=row["payment_reference"],
                        tenant_id=row["tenant_id"],
                        lease_id=row["lease_id"],
                        amount=float(row["amount"]),
                        amount_paid=float(row["amount_paid"]),
                        due_date=date.fromisoformat(row["due_date"]),
                        paid_date=date.fromisoformat(row["paid_date"]) if row["paid_date"] else None,
                        status=row["status"],
                        days_overdue=int(row["days_overdue"]),
                    )
                )

        # 4. Demo Users (one per role)
        first_tenant = db.query(Tenant).first()
        demo_users = [
            ("admin@propertyops.com", "System Administrator", "Admin@123", "ADMIN", None),
            ("manager@propertyops.local", "Property Manager", "Manager@123", "PROPERTY_MANAGER", None),
            ("staff@propertyops.local", "Maintenance Coordinator", "Staff@123", "MAINTENANCE_STAFF", None),
            ("viewer@propertyops.local", "Operations Viewer", "Viewer@123", "VIEWER", None),
            ("tenant@propertyops.local", "Demo Tenant", "Tenant@123", "TENANT", first_tenant.id if first_tenant else None),
        ]
        for email, full_name, pwd, role_name, tenant_id in demo_users:
            if not db.query(User).filter(User.email == email).first():
                db.add(
                    User(
                        email=email,
                        full_name=full_name,
                        hashed_password=hash_password(pwd),
                        role_id=role_map[role_name].id,
                        tenant_id=tenant_id,
                        is_active=True,
                    )
                )

        # 5. Sample Onboarding Applications (including incomplete)
        first_prop = db.query(Property).first()
        if db.query(OnboardingApplication).count() == 0 and first_prop:
            db.add(
                OnboardingApplication(
                    application_code="ONB-DEMO01",
                    full_name="Jordan Taylor",
                    email="jordan.taylor@example.com",
                    phone="555-0192",
                    property_id=first_prop.id,
                    lease_start_date=date.today() + timedelta(days=10),
                    lease_end_date=date.today() + timedelta(days=375),
                    monthly_rent=1850.0,
                    status="Pending Review",
                    validation_issues_json=json.dumps(["Supporting documents not yet uploaded."]),
                )
            )

        # 6. Initial Workflow Executions & Audit Log
        if db.query(WorkflowExecution).count() == 0:
            for wf_name, manual_min in [
                ("maintenance_automation", 12.0),
                ("tenant_onboarding", 25.0),
                ("rent_reminder_automation", 5.0),
                ("lease_renewal_automation", 10.0),
            ]:
                db.add(
                    WorkflowExecution(
                        workflow_name=wf_name,
                        trigger_source="seed_bootstrap",
                        entity_type="system",
                        entity_id="initial",
                        status="Success",
                        automated_seconds=1.2,
                        human_intervention_seconds=15.0,
                        estimated_manual_minutes=manual_min,
                        time_saved_minutes=round(manual_min - (1.2 / 60.0) - (15.0 / 60.0), 4),
                    )
                )
            db.add(
                AuditLog(
                    workflow_name="database_seed",
                    entity_type="system",
                    entity_id="bootstrap",
                    action="DATABASE_SEEDED",
                    actor="seed_database.py",
                    execution_status="SUCCESS",
                )
            )

        db.commit()
        print("Database seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_all()
