"""Authentication and registration API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from backend.config import settings
from backend.database.session import get_db
from backend.models.auth import Role, User
from backend.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from backend.security.auth import (
    ALL_ROLES,
    ROLE_ADMIN,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from backend.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.email == payload.email.lower(), User.is_active.is_(True))
        .first()
    )
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    role_name = user.role.name if user.role else "VIEWER"
    token = create_access_token(
        subject=user.id,
        role=role_name,
        tenant_id=user.tenant_id,
    )
    record_audit_log(
        db=db,
        workflow_name="authentication",
        entity_type="user",
        entity_id=user.id,
        action="USER_LOGIN",
        actor=user.email,
    )
    db.commit()
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserOut(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=role_name,
            tenant_id=user.tenant_id,
            is_active=user.is_active,
        ),
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> UserOut:
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered.")

    requested_role = payload.role.upper()
    if requested_role not in ALL_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {ALL_ROLES}")
    # Prevent self-registration as ADMIN unless no admin exists yet
    if requested_role == ROLE_ADMIN:
        admin_exists = (
            db.query(User)
            .join(Role)
            .filter(Role.name == ROLE_ADMIN)
            .first()
        )
        if admin_exists:
            raise HTTPException(
                status_code=403,
                detail="Self-registration as ADMIN is disabled.",
            )

    role_obj = db.query(Role).filter(Role.name == requested_role).first()
    if not role_obj:
        role_obj = Role(name=requested_role, description=f"{requested_role} role")
        db.add(role_obj)
        db.flush()

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role_id=role_obj.id,
        tenant_id=payload.tenant_id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db=db,
        workflow_name="authentication",
        entity_type="user",
        entity_id=user.id,
        action="USER_REGISTERED",
        new_state={"role": requested_role},
        actor=user.email,
    )
    db.commit()
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=requested_role,
        tenant_id=user.tenant_id,
        is_active=user.is_active,
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role.name if current_user.role else "VIEWER",
        tenant_id=current_user.tenant_id,
        is_active=current_user.is_active,
    )
