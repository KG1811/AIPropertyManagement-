"""ORM model registry exporting all database tables."""

from backend.models.auth import Role, User
from backend.models.lease_payment import Lease, LeaseRenewal, Payment
from backend.models.maintenance import MaintenanceCategory, MaintenanceTicket, Vendor, VendorAssignment
from backend.models.onboarding import OnboardingApplication, TenantDocument
from backend.models.operations import (
    ApprovalRequest,
    AuditLog,
    AutomationMetric,
    NotificationLog,
    PlatformSetting,
    SystemHealthLog,
    WorkflowExecution,
)
from backend.models.property import Property, Tenant, Unit

__all__ = [
    "Role",
    "User",
    "Property",
    "Unit",
    "Tenant",
    "OnboardingApplication",
    "TenantDocument",
    "MaintenanceCategory",
    "Vendor",
    "MaintenanceTicket",
    "VendorAssignment",
    "Lease",
    "LeaseRenewal",
    "Payment",
    "NotificationLog",
    "WorkflowExecution",
    "AuditLog",
    "ApprovalRequest",
    "AutomationMetric",
    "SystemHealthLog",
    "PlatformSetting",
]
