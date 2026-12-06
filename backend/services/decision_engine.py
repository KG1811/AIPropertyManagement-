"""Deterministic Python decision engine for priority, SLA, duplicate detection, and vendor matching."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from backend.config import settings
from backend.models.maintenance import MaintenanceTicket, Vendor
from backend.models.property import Property
from backend.schemas.maintenance import AIClassificationResult


CRITICAL_TERMS = (
    "spark",
    "electrical spark",
    "fire",
    "smoke",
    "gas leak",
    "smell gas",
    "burning smell",
    "flooding",
    "serious flood",
    "burst pipe",
    "exposed wire",
    "carbon monoxide",
    "immediate safety",
)

HIGH_TERMS = (
    "water leak",
    "major leak",
    "plumbing failure",
    "sewage",
    "no water",
    "security",
    "broken lock",
    "door won't lock",
    "broken window",
    "no heat",
)

MEDIUM_TERMS = (
    "ac ",
    "air condition",
    "hvac",
    "appliance",
    "refrigerator",
    "dishwasher",
    "washer",
    "dryer",
    "minor plumbing",
    "dripping",
    "slow drain",
)


def determine_priority_and_escalation(
    description: str,
    emergency_reported: bool,
    ai_result: AIClassificationResult,
) -> Tuple[str, bool, bool, str]:
    """Deterministically enforce business priority & human approval rules.

    Returns: (final_priority, escalate_immediately, requires_human_approval, reason)
    """
    text = f"{description} {ai_result.issue_category} {ai_result.issue_description}".lower()

    if any(term in text for term in CRITICAL_TERMS) or ai_result.safety_risk == "Critical":
        return (
            "CRITICAL",
            True,
            True,
            "Critical safety/hazard keywords detected; mandatory human escalation.",
        )

    if any(term in text for term in HIGH_TERMS) or emergency_reported:
        requires_approval = (
            ai_result.estimated_cost >= settings.maintenance_approval_cost_threshold
            or ai_result.prompt_injection_flagged
        )
        return (
            "HIGH",
            False,
            requires_approval,
            "High-priority water/plumbing/security rule matched.",
        )

    if any(term in text for term in MEDIUM_TERMS) or ai_result.priority_recommendation == "MEDIUM":
        requires_approval = (
            ai_result.estimated_cost >= settings.maintenance_approval_cost_threshold
            or ai_result.prompt_injection_flagged
        )
        return (
            "MEDIUM",
            False,
            requires_approval,
            "Standard HVAC/appliance/minor repair SLA applied.",
        )

    final_prio = ai_result.priority_recommendation if ai_result.priority_recommendation in {"LOW", "MEDIUM", "HIGH"} else "LOW"
    requires_approval = (
        ai_result.human_approval_required
        or ai_result.estimated_cost >= settings.maintenance_approval_cost_threshold
        or ai_result.prompt_injection_flagged
    )
    return final_prio, False, requires_approval, "Routine priority assigned by deterministic engine."


def calculate_sla_deadlines(priority: str, created_at: Optional[datetime] = None) -> Tuple[datetime, datetime]:
    """Compute response and resolution SLA due timestamps from configurable rules."""
    base = created_at or datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    sla = settings.get_sla_minutes(priority)
    return (
        base + timedelta(minutes=sla["response"]),
        base + timedelta(minutes=sla["resolution"]),
    )


def evaluate_sla_compliance(ticket: MaintenanceTicket) -> Tuple[Optional[bool], Optional[bool]]:
    """Evaluate response and resolution SLA compliance safely handling timezone awareness."""
    def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
        if dt is None:
            return None
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt

    resp_met = ticket.response_sla_met
    if ticket.first_response_at and ticket.response_sla_due_at:
        resp_met = _ensure_utc(ticket.first_response_at) <= _ensure_utc(ticket.response_sla_due_at)

    res_met = ticket.resolution_sla_met
    if ticket.resolved_at and ticket.resolution_sla_due_at:
        res_met = _ensure_utc(ticket.resolved_at) <= _ensure_utc(ticket.resolution_sla_due_at)

    return resp_met, res_met


def detect_duplicate_ticket(
    db: Session,
    tenant_id: str,
    property_id: str,
    unit_id: Optional[str],
    description: str,
    category: str,
) -> Optional[MaintenanceTicket]:
    """Identify potential open duplicate maintenance requests without discarding the submission."""
    closed_statuses = {"Resolved", "Closed"}
    query = db.query(MaintenanceTicket).filter(
        MaintenanceTicket.property_id == property_id,
        MaintenanceTicket.status.notin_(closed_statuses),
    )
    if unit_id:
        query = query.filter(MaintenanceTicket.unit_id == unit_id)
    else:
        query = query.filter(MaintenanceTicket.tenant_id == tenant_id)

    candidates = query.order_by(MaintenanceTicket.created_at.desc()).limit(25).all()
    desc_norm = description.strip().lower()
    for candidate in candidates:
        score = fuzz.token_set_ratio(desc_norm, candidate.description.strip().lower())
        same_cat = candidate.classified_category.lower() == category.lower()
        if score >= 72 or (same_cat and score >= 55):
            return candidate
    return None


def find_best_vendor(
    db: Session,
    category: str,
    property_obj: Property,
    priority: str,
) -> Tuple[Optional[Vendor], float]:
    """Score available vendors by specialty, city, workload, emergency capability, and rating."""
    vendors = (
        db.query(Vendor)
        .filter(
            Vendor.is_available.is_(True),
            Vendor.active_workload < Vendor.max_workload,
        )
        .all()
    )
    if not vendors:
        return None, 0.0

    cat_lower = category.lower()
    city_lower = property_obj.city.lower()
    needs_emergency = priority in {"CRITICAL", "HIGH"}

    best_vendor: Optional[Vendor] = None
    best_score = -1.0

    for vendor in vendors:
        score = 0.0
        spec = vendor.specialty.lower()
        if spec == cat_lower or spec in cat_lower or cat_lower in spec:
            score += 50.0
        elif spec == "general" or "general" in spec:
            score += 20.0
        else:
            score += 5.0

        if vendor.service_city.lower() == city_lower:
            score += 20.0

        if needs_emergency and vendor.emergency_capable:
            score += 15.0

        capacity_ratio = max(0.0, (vendor.max_workload - vendor.active_workload) / max(1, vendor.max_workload))
        score += capacity_ratio * 10.0
        score += min(5.0, vendor.rating)

        if score > best_score:
            best_score = score
            best_vendor = vendor

    return best_vendor, round(best_score, 2)
