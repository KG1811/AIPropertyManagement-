"""API v1 router aggregation."""

from fastapi import APIRouter

from backend.api.v1.analytics_audit_system import analytics_router, audit_router, system_router
from backend.api.v1.auth import router as auth_router
from backend.api.v1.leases_payments import leases_router, payments_router
from backend.api.v1.maintenance import router as maintenance_router
from backend.api.v1.onboarding import router as onboarding_router
from backend.api.v1.tenants_properties import properties_router, tenants_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(tenants_router)
api_v1_router.include_router(properties_router)
api_v1_router.include_router(maintenance_router)
api_v1_router.include_router(onboarding_router)
api_v1_router.include_router(leases_router)
api_v1_router.include_router(payments_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(system_router)
