"""Maintenance request automation API routes."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.auth import User
from backend.models.maintenance import MaintenanceTicket
from backend.schemas.maintenance import (
    MaintenanceAssignRequest,
    MaintenanceCreate,
    MaintenanceEscalateRequest,
    MaintenanceOut,
    MaintenanceUpdate,
)
from backend.security.auth import (
    ROLE_ADMIN,
    ROLE_MAINTENANCE_STAFF,
    ROLE_PROPERTY_MANAGER,
    ROLE_TENANT,
    get_current_user,
    require_roles,
)
from backend.services.maintenance_service import (
    assign_vendor_to_ticket,
    escalate_maintenance_ticket,
    submit_maintenance_request,
    update_maintenance_ticket,
)

router = APIRouter(prefix="/maintenance", tags=["Maintenance"])


@router.get("", response_model=List[MaintenanceOut])
def list_maintenance_tickets(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[MaintenanceOut]:
    query = db.query(MaintenanceTicket)
    role_name = current_user.role.name if current_user.role else ""
    if role_name == ROLE_TENANT:
        if not current_user.tenant_id:
            return []
        query = query.filter(MaintenanceTicket.tenant_id == current_user.tenant_id)
    if status_filter:
        query = query.filter(MaintenanceTicket.status == status_filter)
    if priority:
        query = query.filter(MaintenanceTicket.priority == priority.upper())
    if category:
        query = query.filter(MaintenanceTicket.classified_category.ilike(f"%{category}%"))
    return query.order_by(MaintenanceTicket.created_at.desc()).limit(limit).all()


@router.post("", response_model=MaintenanceOut, status_code=status.HTTP_201_CREATED)
def create_maintenance_ticket(
    payload: MaintenanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceOut:
    role_name = current_user.role.name if current_user.role else ""
    if role_name == ROLE_TENANT and current_user.tenant_id != payload.tenant_id:
        raise HTTPException(status_code=403, detail="Tenants can only submit tickets for themselves.")
    ticket = submit_maintenance_request(db, payload, actor=current_user.email)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/{ticket_id}", response_model=MaintenanceOut)
def get_maintenance_ticket(
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceOut:
    ticket = db.query(MaintenanceTicket).filter(MaintenanceTicket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Maintenance ticket not found.")
    role_name = current_user.role.name if current_user.role else ""
    if role_name == ROLE_TENANT and current_user.tenant_id != ticket.tenant_id:
        raise HTTPException(status_code=403, detail="Tenants can only view their own tickets.")
    return ticket


@router.put("/{ticket_id}", response_model=MaintenanceOut)
def update_ticket(
    ticket_id: str,
    payload: MaintenanceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER, ROLE_MAINTENANCE_STAFF)),
) -> MaintenanceOut:
    ticket = update_maintenance_ticket(db, ticket_id, payload, actor=current_user.email)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.post("/{ticket_id}/assign", response_model=MaintenanceOut)
def assign_vendor(
    ticket_id: str,
    payload: MaintenanceAssignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER, ROLE_MAINTENANCE_STAFF)),
) -> MaintenanceOut:
    ticket = assign_vendor_to_ticket(db, ticket_id, payload, actor=current_user.email)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.post("/{ticket_id}/escalate", response_model=MaintenanceOut)
def escalate_ticket(
    ticket_id: str,
    payload: MaintenanceEscalateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER, ROLE_MAINTENANCE_STAFF)),
) -> MaintenanceOut:
    ticket = escalate_maintenance_ticket(db, ticket_id, payload, actor=current_user.email)
    db.commit()
    db.refresh(ticket)
    return ticket
