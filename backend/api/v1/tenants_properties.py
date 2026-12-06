"""Tenant and Property management API routes with RBAC enforcement."""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.auth import User
from backend.models.property import Property, Tenant, Unit
from backend.schemas.property import (
    PropertyCreate,
    PropertyOut,
    TenantCreate,
    TenantOut,
    TenantUpdate,
    UnitOut,
)
from backend.security.auth import (
    ROLE_ADMIN,
    ROLE_MAINTENANCE_STAFF,
    ROLE_PROPERTY_MANAGER,
    ROLE_TENANT,
    ROLE_VIEWER,
    get_current_user,
    require_roles,
)
from backend.services.audit_service import record_audit_log

tenants_router = APIRouter(prefix="/tenants", tags=["Tenants"])
properties_router = APIRouter(prefix="/properties", tags=["Properties"])


@tenants_router.get("", response_model=List[TenantOut])
def list_tenants(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    property_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[TenantOut]:
    query = db.query(Tenant)
    role_name = current_user.role.name if current_user.role else ""
    if role_name == ROLE_TENANT:
        if not current_user.tenant_id:
            return []
        query = query.filter(Tenant.id == current_user.tenant_id)

    if status_filter:
        query = query.filter(Tenant.status == status_filter)
    if property_id:
        query = query.filter(Tenant.property_id == property_id)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            (Tenant.full_name.ilike(like))
            | (Tenant.email.ilike(like))
            | (Tenant.tenant_code.ilike(like))
        )
    return query.order_by(Tenant.created_at.desc()).limit(limit).all()


@tenants_router.post("", response_model=TenantOut, status_code=status.HTTP_201_CREATED)
def create_tenant(
    payload: TenantCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
) -> TenantOut:
    if db.query(Tenant).filter(Tenant.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="Tenant with this email already exists.")

    tenant = Tenant(
        tenant_code=f"TEN-{uuid.uuid4().hex[:8].upper()}",
        full_name=payload.full_name,
        email=payload.email.lower(),
        phone=payload.phone,
        property_id=payload.property_id,
        unit_id=payload.unit_id,
        emergency_contact_name=payload.emergency_contact_name,
        emergency_contact_phone=payload.emergency_contact_phone,
        move_in_date=payload.move_in_date,
        status=payload.status,
        notes=payload.notes,
    )
    db.add(tenant)
    db.flush()
    record_audit_log(
        db=db,
        workflow_name="tenant_management",
        entity_type="tenant",
        entity_id=tenant.id,
        action="TENANT_CREATED",
        new_state={"tenant_code": tenant.tenant_code, "status": tenant.status},
        actor=current_user.email,
    )
    db.commit()
    db.refresh(tenant)
    return tenant


@tenants_router.get("/{tenant_id}", response_model=TenantOut)
def get_tenant(
    tenant_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TenantOut:
    role_name = current_user.role.name if current_user.role else ""
    if role_name == ROLE_TENANT and current_user.tenant_id != tenant_id:
        raise HTTPException(status_code=403, detail="Tenants can only access their own record.")

    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    return tenant


@tenants_router.put("/{tenant_id}", response_model=TenantOut)
def update_tenant(
    tenant_id: str,
    payload: TenantUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
) -> TenantOut:
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")

    prev = {"status": tenant.status, "property_id": tenant.property_id, "unit_id": tenant.unit_id}
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(tenant, field, val)
    db.flush()
    record_audit_log(
        db=db,
        workflow_name="tenant_management",
        entity_type="tenant",
        entity_id=tenant.id,
        action="TENANT_UPDATED",
        previous_state=prev,
        new_state={"status": tenant.status, "property_id": tenant.property_id, "unit_id": tenant.unit_id},
        actor=current_user.email,
    )
    db.commit()
    db.refresh(tenant)
    return tenant


@properties_router.get("", response_model=List[PropertyOut])
def list_properties(
    city: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER, ROLE_MAINTENANCE_STAFF, ROLE_VIEWER)),
) -> List[PropertyOut]:
    query = db.query(Property)
    if city:
        query = query.filter(Property.city.ilike(f"%{city.strip()}%"))
    return query.order_by(Property.name.asc()).limit(limit).all()


@properties_router.post("", response_model=PropertyOut, status_code=status.HTTP_201_CREATED)
def create_property(
    payload: PropertyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROPERTY_MANAGER)),
) -> PropertyOut:
    code = payload.property_code or f"PROP-{uuid.uuid4().hex[:6].upper()}"
    if db.query(Property).filter(Property.property_code == code).first():
        raise HTTPException(status_code=400, detail="Property code already exists.")

    prop = Property(
        property_code=code,
        name=payload.name,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        postal_code=payload.postal_code,
        property_type=payload.property_type,
        total_units=payload.total_units,
        manager_name=payload.manager_name,
        manager_email=payload.manager_email,
        status="Active",
    )
    db.add(prop)
    db.flush()
    record_audit_log(
        db=db,
        workflow_name="property_management",
        entity_type="property",
        entity_id=prop.id,
        action="PROPERTY_CREATED",
        new_state={"property_code": prop.property_code, "name": prop.name},
        actor=current_user.email,
    )
    db.commit()
    db.refresh(prop)
    return prop


@properties_router.get("/{property_id}", response_model=PropertyOut)
def get_property(
    property_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> PropertyOut:
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found.")
    return prop


@properties_router.get("/{property_id}/units", response_model=List[UnitOut])
def list_property_units(
    property_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> List[UnitOut]:
    return db.query(Unit).filter(Unit.property_id == property_id).order_by(Unit.unit_number.asc()).all()
