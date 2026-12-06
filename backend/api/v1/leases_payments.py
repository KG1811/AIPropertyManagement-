"""Lease renewal and rent payment automation API routes."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.integrations.email_adapter import EmailAdapter
from backend.models.auth import User
from backend.models.lease_payment import Lease, Payment
from backend.models.property import Tenant
from backend.schemas.lease_payment import (
    LeaseCreate,
    LeaseOut,
    PaymentCreate,
    PaymentMarkPaidRequest,
    PaymentOut,
)
from backend.security.auth import (
    ROLE_ADMIN,
    ROLE_PROPERTY_MANAGER,
    ROLE_TENANT,
    get_current_user,
    require_roles,
)
from backend.services.audit_service import record_audit_log
from backend.services.lease_rent_service import run_lease_renewal_sweep, run_rent_reminder_sweep

leases_router = APIRouter(prefix="/leases", tags=["Leases"])
payments_router = APIRouter(prefix="/payments", tags=["Payments"])
_email = EmailAdapter()


@leases_router.get("", response_model=List[LeaseOut])
def list_leases(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[LeaseOut]:
    query = db.query(Lease)
    role_name = current_user.role.name if current_user.role else ""
    if role_name == ROLE_TENANT:
        if not current_user.tenant_id:
            return []
        query = query.filter(Lease.tenant_id == current_user.tenant_id)
    if status_filter:
        query = query.filter(Lease.status == status_filter)
    return query.order_by(Lease.end_date.asc()).limit(limit).all()


@leases_router.post("", response_model=LeaseOut, status_code=status.HTTP_201_CREATED)
def create_lease(
    payload: LeaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
) -> LeaseOut:
    lease = Lease(
        lease_number=f"LSE-{uuid.uuid4().hex[:8].upper()}",
        tenant_id=payload.tenant_id,
        property_id=payload.property_id,
        unit_id=payload.unit_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        monthly_rent=payload.monthly_rent,
        security_deposit=payload.security_deposit,
        status=payload.status,
        renewal_status=payload.status,
    )
    db.add(lease)
    db.flush()
    record_audit_log(
        db=db,
        workflow_name="lease_management",
        entity_type="lease",
        entity_id=lease.id,
        action="LEASE_CREATED",
        new_state={"lease_number": lease.lease_number, "end_date": str(lease.end_date)},
        actor=current_user.email,
    )
    db.commit()
    db.refresh(lease)
    return lease


@leases_router.get("/expiring", response_model=List[LeaseOut])
def list_expiring_leases(
    within_days: int = Query(default=60, ge=1, le=365),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> List[LeaseOut]:
    cutoff = date.today() + timedelta(days=within_days)
    return (
        db.query(Lease)
        .filter(Lease.end_date <= cutoff, Lease.status != "Renewed")
        .order_by(Lease.end_date.asc())
        .all()
    )


@leases_router.post("/run-sweep")
def trigger_lease_sweep(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
):
    result = run_lease_renewal_sweep(db, actor=current_user.email)
    db.commit()
    return result


@payments_router.get("", response_model=List[PaymentOut])
def list_payments(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[PaymentOut]:
    query = db.query(Payment)
    role_name = current_user.role.name if current_user.role else ""
    if role_name == ROLE_TENANT:
        if not current_user.tenant_id:
            return []
        query = query.filter(Payment.tenant_id == current_user.tenant_id)
    if status_filter:
        query = query.filter(Payment.status == status_filter)
    return query.order_by(Payment.due_date.desc()).limit(limit).all()


@payments_router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def create_payment(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
) -> PaymentOut:
    payment = Payment(
        payment_reference=f"PAY-{uuid.uuid4().hex[:8].upper()}",
        tenant_id=payload.tenant_id,
        lease_id=payload.lease_id,
        amount=payload.amount,
        amount_paid=payload.amount_paid,
        due_date=payload.due_date,
        paid_date=payload.paid_date,
        status=payload.status,
        payment_method=payload.payment_method,
        notes=payload.notes,
    )
    db.add(payment)
    db.flush()
    record_audit_log(
        db=db,
        workflow_name="payment_management",
        entity_type="payment",
        entity_id=payment.id,
        action="PAYMENT_CREATED",
        new_state={"reference": payment.payment_reference, "status": payment.status},
        actor=current_user.email,
    )
    db.commit()
    db.refresh(payment)
    return payment


@payments_router.get("/overdue", response_model=List[PaymentOut])
def list_overdue_payments(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> List[PaymentOut]:
    return (
        db.query(Payment)
        .filter(Payment.status == "Overdue")
        .order_by(Payment.due_date.asc())
        .all()
    )


@payments_router.post("/{payment_id}/remind")
def remind_payment(
    payment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
):
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found.")
    if payment.status == "Paid" or payment.amount_paid >= payment.amount:
        raise HTTPException(status_code=400, detail="Cannot send reminder for a verified Paid payment.")

    tenant = db.query(Tenant).filter(Tenant.id == payment.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")

    remaining = max(0.0, payment.amount - payment.amount_paid)
    overdue = payment.status == "Overdue"
    log = _email.send_rent_reminder(
        db,
        tenant.email,
        tenant.full_name,
        payment.payment_reference,
        remaining,
        str(payment.due_date),
        "MANUAL_REMINDER",
        payment.id,
        overdue=overdue,
    )
    record_audit_log(
        db=db,
        workflow_name="rent_reminder_automation",
        entity_type="payment",
        entity_id=payment.id,
        action="MANUAL_RENT_REMINDER_SENT",
        actor=current_user.email,
    )
    db.commit()
    return {"status": log.status, "recipient": tenant.email, "payment_reference": payment.payment_reference}


@payments_router.post("/{payment_id}/mark-paid", response_model=PaymentOut)
def mark_payment_paid(
    payment_id: str,
    payload: PaymentMarkPaidRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
) -> PaymentOut:
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found.")
    payment.amount_paid = payload.amount_paid if payload.amount_paid is not None else payment.amount
    payment.status = "Paid"
    payment.paid_date = date.today()
    payment.days_overdue = 0
    payment.payment_method = payload.payment_method
    payment.notes = payload.notes
    record_audit_log(
        db=db,
        workflow_name="payment_management",
        entity_type="payment",
        entity_id=payment.id,
        action="PAYMENT_MARKED_PAID",
        new_state={"status": "Paid", "amount_paid": payment.amount_paid},
        actor=current_user.email,
    )
    db.commit()
    db.refresh(payment)
    return payment


@payments_router.post("/run-sweep")
def trigger_rent_sweep(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
):
    result = run_rent_reminder_sweep(db, actor=current_user.email)
    db.commit()
    return result
