"""Generic Property Management SaaS REST API adapter with retries and simulation mode."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

import httpx

from backend.config import settings

logger = logging.getLogger(__name__)


class PropertyManagementSaaSAdapter:
    """Generic REST API client for external property management systems."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        max_retries: int = 3,
    ) -> None:
        self.base_url = (base_url or settings.pms_saas_base_url).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.pms_saas_api_key
        self.max_retries = max_retries

    def sync_entity(self, resource: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Push a record to an external PMS SaaS REST endpoint with retry handling."""
        if settings.effective_pms_simulation():
            return {
                "status": "simulated",
                "simulation_mode": True,
                "endpoint": f"{self.base_url}/{resource.lstrip('/')}",
                "payload_keys": sorted(payload.keys()),
                "note": "Generic PMS SaaS adapter running in local simulation mode. Provide PMS_SAAS_BASE_URL and PMS_SAAS_API_KEY for live sync.",
            }

        url = f"{self.base_url}/{resource.lstrip('/')}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        last_error: Optional[str] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = httpx.post(url, json=payload, headers=headers, timeout=10.0)
                resp.raise_for_status()
                return {
                    "status": "synced",
                    "simulation_mode": False,
                    "attempt": attempt,
                    "response": resp.json() if resp.content else {},
                }
            except Exception as exc:
                last_error = str(exc)
                logger.warning("PMS SaaS sync attempt %d/%d failed: %s", attempt, self.max_retries, exc)
                if attempt < self.max_retries:
                    time.sleep(0.25 * attempt)

        return {
            "status": "failed",
            "simulation_mode": False,
            "attempts": self.max_retries,
            "error": last_error,
        }
