"""Generate realistic synthetic property management datasets and sample documents."""

from __future__ import annotations

import csv
import random
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

from faker import Faker
from PIL import Image, ImageDraw, PngImagePlugin
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SAMPLE_DOCS_DIR = BASE_DIR / "documents" / "sample_documents"

fake = Faker()
Faker.seed(42)
random.seed(42)


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def generate_sample_documents() -> None:
    SAMPLE_DOCS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Sample PDF Lease Agreement
    pdf_path = SAMPLE_DOCS_DIR / "sample_lease_agreement.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=letter)
    c.setFont("Helvetica", 12)
    lines = [
        "RESIDENTIAL LEASE AGREEMENT - SAMPLE",
        "Document Type: Signed Lease Agreement",
        "Tenant Name: Jordan Taylor",
        "Address: 742 Evergreen Terrace, Austin, TX 78701",
        "Property Name: Oakridge Commons",
        "Lease Start Date: 2026-01-01",
        "Lease End Date: 2026-12-31",
        "Monthly Rent: $1850.00",
        "Employer: Horizon Tech Solutions",
        "Email: jordan.taylor@example.com",
    ]
    y = 740
    for line in lines:
        c.drawString(72, y, line)
        y -= 24
    c.save()

    # 2. Sample PNG Proof of Income (with embedded metadata for local OCR fallback)
    png_path = SAMPLE_DOCS_DIR / "sample_proof_of_income.png"
    img = Image.new("RGB", (800, 300), color=(248, 250, 252))
    draw = ImageDraw.Draw(img)
    draw.text((30, 30), "PROOF OF INCOME - SAMPLE PAYSTUB", fill=(15, 23, 42))
    draw.text((30, 70), "Tenant Name: Jordan Taylor", fill=(15, 23, 42))
    draw.text((30, 100), "Employer: Horizon Tech Solutions", fill=(15, 23, 42))
    draw.text((30, 130), "Monthly Rent: $1850.00", fill=(15, 23, 42))
    meta = PngImagePlugin.PngInfo()
    meta.add_text(
        "ocr_text",
        "Document Type: Proof of Income\nTenant Name: Jordan Taylor\nEmployer: Horizon Tech Solutions\nMonthly Rent: $1850.00",
    )
    img.save(png_path, pnginfo=meta)

    # 3. Sample JPG Document
    jpg_path = SAMPLE_DOCS_DIR / "sample_id_card.jpg"
    img_jpg = Image.new("RGB", (600, 350), color=(241, 245, 249))
    draw_jpg = ImageDraw.Draw(img_jpg)
    draw_jpg.text((30, 40), "IDENTIFICATION CARD (FICTIONAL SAMPLE)", fill=(15, 23, 42))
    draw_jpg.text((30, 90), "Tenant Name: Jordan Taylor", fill=(15, 23, 42))
    img_jpg.save(jpg_path, format="JPEG")


def generate_all_datasets() -> dict[str, int]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cities = [("Austin", "TX", "78701"), ("Dallas", "TX", "75201"), ("Denver", "CO", "80202"), ("Phoenix", "AZ", "85001")]

    # 1. 20 Properties
    properties = []
    for i in range(1, 21):
        city, state, zip_code = cities[(i - 1) % len(cities)]
        properties.append(
            {
                "id": str(uuid.uuid4()),
                "property_code": f"PROP-{i:03d}",
                "name": f"{fake.last_name()} {random.choice(['Commons', 'Residences', 'Towers', 'Villas', 'Apartments'])}",
                "address": fake.street_address(),
                "city": city,
                "state": state,
                "postal_code": zip_code,
                "property_type": random.choice(["Residential", "Mixed-Use", "Townhome"]),
                "total_units": 5,
                "manager_name": fake.name(),
                "manager_email": f"manager{i}@propertyops.local",
                "status": "Active",
            }
        )
    _write_csv(DATA_DIR / "properties.csv", list(properties[0].keys()), properties)

    # 2. 100 Units (5 per property)
    units = []
    for p in properties:
        for u in range(1, 6):
            units.append(
                {
                    "id": str(uuid.uuid4()),
                    "property_id": p["id"],
                    "unit_number": f"{u}0{random.randint(1, 9)}",
                    "floor": u,
                    "bedrooms": random.choice([1, 2, 3]),
                    "bathrooms": random.choice([1.0, 1.5, 2.0]),
                    "sqft": random.randint(650, 1450),
                    "monthly_rent": round(random.uniform(1200, 2800), 2),
                    "occupancy_status": "Occupied",
                }
            )
    _write_csv(DATA_DIR / "units.csv", list(units[0].keys()), units)

    # 3. 100 Tenants
    tenants = []
    for i in range(100):
        unit = units[i]
        tenants.append(
            {
                "id": str(uuid.uuid4()),
                "tenant_code": f"TEN-{i+1:04d}",
                "full_name": fake.name(),
                "email": f"tenant{i+1}@example.com",
                "phone": fake.phone_number()[:20],
                "property_id": unit["property_id"],
                "unit_id": unit["id"],
                "emergency_contact_name": fake.name(),
                "emergency_contact_phone": fake.phone_number()[:20],
                "move_in_date": str(date.today() - timedelta(days=random.randint(30, 500))),
                "status": "Active",
            }
        )
    _write_csv(DATA_DIR / "tenants.csv", list(tenants[0].keys()), tenants)

    # 4. 15 Vendors
    specialties = ["Electrical", "Plumbing", "HVAC", "Appliances", "Security & Access", "General", "Fire & Gas Safety"]
    vendors = []
    for i in range(1, 16):
        spec = specialties[(i - 1) % len(specialties)]
        city, _, _ = cities[(i - 1) % len(cities)]
        vendors.append(
            {
                "id": str(uuid.uuid4()),
                "vendor_code": f"VND-{i:03d}",
                "name": fake.name(),
                "company_name": f"{fake.company()} {spec.split()[0]}",
                "email": f"vendor{i}@vendors.local",
                "phone": fake.phone_number()[:20],
                "specialty": spec,
                "service_city": city,
                "is_available": True,
                "active_workload": random.randint(0, 2),
                "max_workload": 5,
                "hourly_rate": round(random.uniform(75, 165), 2),
                "rating": round(random.uniform(4.2, 5.0), 2),
                "emergency_capable": spec in {"Electrical", "Plumbing", "Fire & Gas Safety", "HVAC"},
            }
        )
    _write_csv(DATA_DIR / "vendors.csv", list(vendors[0].keys()), vendors)

    # 5. 100 Maintenance Tickets
    sample_issues = [
        ("Electrical", "CRITICAL", "Electrical sparks coming from kitchen breaker panel with burning smell."),
        ("Plumbing", "HIGH", "Major water leakage under bathroom sink flooding the floor."),
        ("HVAC", "MEDIUM", "AC malfunction in living room, blowing warm air since yesterday."),
        ("General", "LOW", "Minor cosmetic paint peeling near hallway closet door."),
        ("Appliances", "MEDIUM", "Dishwasher not draining properly after cycle completes."),
        ("Security & Access", "HIGH", "Front door deadbolt lock jammed and will not secure properly."),
    ]
    maintenance = []
    for i in range(100):
        t = tenants[i]
        cat, prio, desc = sample_issues[i % len(sample_issues)]
        status = random.choice(["Assigned", "In Progress", "Resolved", "Closed", "Awaiting Review", "Escalated"])
        maintenance.append(
            {
                "id": str(uuid.uuid4()),
                "ticket_number": f"MNT-{1000+i}",
                "tenant_id": t["id"],
                "property_id": t["property_id"],
                "unit_id": t["unit_id"],
                "reported_category": cat,
                "classified_category": cat,
                "location_in_unit": random.choice(["Kitchen", "Bathroom", "Living Room", "Bedroom", "Hallway"]),
                "description": desc,
                "priority": prio,
                "status": status,
                "emergency_reported": prio == "CRITICAL",
            }
        )
    _write_csv(DATA_DIR / "maintenance.csv", list(maintenance[0].keys()), maintenance)

    # 6. 100 Leases (mix of expired, expiring soon, active)
    leases = []
    today = date.today()
    for i in range(100):
        t = tenants[i]
        u = units[i]
        if i < 10:
            end_dt = today - timedelta(days=random.randint(1, 20))
            status = "Expired"
        elif i < 25:
            end_dt = today + timedelta(days=random.choice([5, 25, 55]))
            status = "Active"
        else:
            end_dt = today + timedelta(days=random.randint(90, 330))
            status = "Active"
        start_dt = end_dt - timedelta(days=365)
        leases.append(
            {
                "id": str(uuid.uuid4()),
                "lease_number": f"LSE-{2000+i}",
                "tenant_id": t["id"],
                "property_id": t["property_id"],
                "unit_id": u["id"],
                "start_date": str(start_dt),
                "end_date": str(end_dt),
                "monthly_rent": u["monthly_rent"],
                "security_deposit": u["monthly_rent"],
                "status": status,
            }
        )
    _write_csv(DATA_DIR / "leases.csv", list(leases[0].keys()), leases)

    # 7. 100 Payments (mix of Paid, Pending upcoming, Overdue)
    payments = []
    for i in range(100):
        lse = leases[i]
        if i < 50:
            due_dt = today - timedelta(days=random.randint(5, 25))
            status = "Paid"
            paid_dt = str(due_dt)
            amt_paid = lse["monthly_rent"]
            days_over = 0
        elif i < 75:
            days_over = random.choice([2, 4, 9])
            due_dt = today - timedelta(days=days_over)
            status = "Overdue"
            paid_dt = ""
            amt_paid = 0.0
        else:
            due_dt = today + timedelta(days=random.choice([0, 3, 5, 12]))
            status = "Pending"
            paid_dt = ""
            amt_paid = 0.0
            days_over = 0
        payments.append(
            {
                "id": str(uuid.uuid4()),
                "payment_reference": f"PAY-{3000+i}",
                "tenant_id": lse["tenant_id"],
                "lease_id": lse["id"],
                "amount": lse["monthly_rent"],
                "amount_paid": amt_paid,
                "due_date": str(due_dt),
                "paid_date": paid_dt,
                "status": status,
                "days_overdue": days_over,
            }
        )
    _write_csv(DATA_DIR / "payments.csv", list(payments[0].keys()), payments)

    generate_sample_documents()
    return {
        "properties": len(properties),
        "units": len(units),
        "tenants": len(tenants),
        "vendors": len(vendors),
        "maintenance": len(maintenance),
        "leases": len(leases),
        "payments": len(payments),
    }


if __name__ == "__main__":
    counts = generate_all_datasets()
    print("Generated synthetic datasets:", counts)
