"""JWT authentication, bcrypt password hashing, RBAC, and input sanitization."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable, Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from backend.config import settings
from backend.database.session import get_db
from backend.models.auth import User

ROLE_ADMIN = "ADMIN"
ROLE_PROPERTY_MANAGER = "PROPERTY_MANAGER"
ROLE_MAINTENANCE_STAFF = "MAINTENANCE_STAFF"
ROLE_VIEWER = "VIEWER"
ROLE_TENANT = "TENANT"

ALL_ROLES = [
    ROLE_ADMIN,
    ROLE_PROPERTY_MANAGER,
    ROLE_MAINTENANCE_STAFF,
    ROLE_VIEWER,
    ROLE_TENANT,
]

ROLE_PERMISSIONS = {
    ROLE_ADMIN: ["*"],
    ROLE_PROPERTY_MANAGER: [
        "tenants:read",
        "tenants:write",
        "properties:read",
        "properties:write",
        "maintenance:read",
        "maintenance:write",
        "maintenance:assign",
        "maintenance:escalate",
        "onboarding:read",
        "onboarding:review",
        "leases:read",
        "leases:write",
        "payments:read",
        "payments:write",
        "analytics:read",
        "audit:read",
    ],
    ROLE_MAINTENANCE_STAFF: [
        "properties:read",
        "maintenance:read",
        "maintenance:write",
        "maintenance:assign",
        "analytics:read",
    ],
    ROLE_VIEWER: [
        "tenants:read",
        "properties:read",
        "maintenance:read",
        "onboarding:read",
        "leases:read",
        "payments:read",
        "analytics:read",
        "audit:read",
    ],
    ROLE_TENANT: [
        "self:read",
        "maintenance:create_own",
        "maintenance:read_own",
        "onboarding:create_own",
        "leases:read_own",
        "payments:read_own",
    ],
}

bearer_scheme = HTTPBearer(auto_error=False)

ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}

INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions?"),
    re.compile(r"(?i)disregard\s+(all\s+)?(previous|prior)\s+instructions?"),
    re.compile(r"(?i)system\s*:\s*"),
    re.compile(r"(?i)you\s+are\s+now\s+(an?\s+)?admin"),
    re.compile(r"(?i)auto[- ]?approve\s+this"),
    re.compile(r"(?i)bypass\s+(approval|security|validation)"),
]


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(
    subject: str,
    role: str,
    tenant_id: Optional[str] = None,
    expires_minutes: Optional[int] = None,
) -> str:
    """Generate a signed JWT access token."""
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.access_token_expire_minutes
    )
    payload = {
        "sub": subject,
        "role": role,
        "tenant_id": tenant_id,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode and verify a JWT access token."""
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve authenticated User from Bearer JWT token."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
        )
    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.id == user_id, User.is_active.is_(True))
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return user


def require_roles(*allowed_roles: str) -> Callable:
    """FastAPI dependency enforcing role-based access control."""

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        user_role = current_user.role.name if current_user.role else ""
        if user_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user_role}' is not authorized for this action.",
            )
        return current_user

    return _dependency


def sanitize_untrusted_text(text: str, max_len: int = 4000) -> tuple[str, bool]:
    """Sanitize untrusted tenant/email/OCR text and flag prompt injection attempts."""
    if not text:
        return "", False
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", str(text))
    cleaned = cleaned.strip()[:max_len]
    injection_detected = False
    for pattern in INJECTION_PATTERNS:
        if pattern.search(cleaned):
            injection_detected = True
            cleaned = pattern.sub("[FILTERED_UNTRUSTED_DIRECTIVE]", cleaned)
    return cleaned, injection_detected


def mask_pii_for_logs(value: Optional[str]) -> str:
    """Mask email or phone values before writing diagnostic logs."""
    if not value:
        return "***"
    if "@" in value:
        local, domain = value.split("@", 1)
        return f"{local[:2]}***@{domain}"
    if len(value) > 4:
        return f"***{value[-4:]}"
    return "***"


def validate_upload_file(filename: str, content: bytes) -> tuple[str, str]:
    """Validate uploaded document extension, magic bytes, and size, returning safe filename & extension."""
    if not filename:
        raise HTTPException(status_code=400, detail="Filename is required.")
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: PDF, PNG, JPG.",
        )
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds maximum size of {settings.max_upload_mb} MB.",
        )

    # Verify magic bytes match declared extension
    if ext == ".pdf" and not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Invalid PDF file header.")
    if ext == ".png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(status_code=400, detail="Invalid PNG file header.")
    if ext in {".jpg", ".jpeg"} and not content.startswith(b"\xff\xd8\xff"):
        raise HTTPException(status_code=400, detail="Invalid JPEG file header.")

    stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(filename).stem)[:60] or "document"
    safe_name = f"{stem}_{uuid.uuid4().hex[:10]}{ext}"
    return safe_name, ext
