"""Security, authentication, RBAC, and untrusted input protection."""

from backend.security.auth import (
    ROLE_ADMIN,
    ROLE_MAINTENANCE_STAFF,
    ROLE_PERMISSIONS,
    ROLE_PROPERTY_MANAGER,
    ROLE_TENANT,
    ROLE_VIEWER,
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    mask_pii_for_logs,
    require_roles,
    sanitize_untrusted_text,
    validate_upload_file,
    verify_password,
)

__all__ = [
    "ROLE_ADMIN",
    "ROLE_PROPERTY_MANAGER",
    "ROLE_MAINTENANCE_STAFF",
    "ROLE_VIEWER",
    "ROLE_TENANT",
    "ROLE_PERMISSIONS",
    "hash_password",
    "verify_password",
    "create_access_token",
    "decode_access_token",
    "get_current_user",
    "require_roles",
    "sanitize_untrusted_text",
    "mask_pii_for_logs",
    "validate_upload_file",
]
