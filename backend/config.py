"""Central configuration management for AI PropertyOps Automation Platform."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "AI PropertyOps Automation Platform"
    app_env: str = "development"
    debug: bool = True
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    dashboard_port: int = 8501
    secret_key: str = "propertyops-dev-secret-key-change-in-production-64-chars-min"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    # Database
    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'propertyops.db').as_posix()}"
    postgres_user: str = "propertyops"
    postgres_password: str = "propertyops_secure_pass"
    postgres_db: str = "propertyops_db"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # AI / LLM
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    ai_simulation_mode: bool = True

    # Automation / n8n
    n8n_base_url: str = "http://localhost:5678"
    n8n_api_key: str = ""
    n8n_webhook_secret: str = "propertyops-webhook-secret"
    enable_local_scheduler: bool = True

    # Email / Gmail / SMTP
    email_simulation_mode: bool = True
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@propertyops.local"
    manager_email: str = "ops-manager@propertyops.local"

    # Slack
    slack_simulation_mode: bool = True
    slack_bot_token: str = ""
    slack_webhook_url: str = ""
    slack_default_channel: str = "#property-ops"

    # Google Sheets
    google_sheets_simulation_mode: bool = True
    google_service_account_json: str = ""
    google_spreadsheet_id: str = ""

    # External Property Management SaaS Adapter
    pms_saas_simulation_mode: bool = True
    pms_saas_base_url: str = "https://api.example-pms.local/v1"
    pms_saas_api_key: str = ""

    # Document Upload & OCR
    upload_dir: str = str(BASE_DIR / "documents" / "uploaded")
    max_upload_mb: int = 10
    tesseract_cmd: str = ""

    # SLA Thresholds (minutes)
    sla_critical_response_minutes: int = 15
    sla_critical_resolution_minutes: int = 240
    sla_high_response_minutes: int = 60
    sla_high_resolution_minutes: int = 1440
    sla_medium_response_minutes: int = 240
    sla_medium_resolution_minutes: int = 2880
    sla_low_response_minutes: int = 1440
    sla_low_resolution_minutes: int = 10080

    # Manual Processing Time Assumptions (minutes)
    baseline_manual_maintenance_minutes: float = 12.0
    baseline_manual_onboarding_minutes: float = 25.0
    baseline_manual_rent_reminder_minutes: float = 5.0
    baseline_manual_lease_renewal_minutes: float = 10.0

    # Lease & Rent Reminder Schedules (days)
    lease_reminder_days: str = "60,30,7"
    rent_upcoming_days: int = 5
    rent_overdue_first_days: int = 3
    rent_overdue_escalation_days: int = 7

    # High-cost / Sensitive maintenance threshold requiring human approval
    maintenance_approval_cost_threshold: float = 500.0
    repeated_failure_alert_threshold: int = 3

    @property
    def data_dir(self) -> Path:
        path = BASE_DIR / "data"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def logs_dir(self) -> Path:
        path = BASE_DIR / "logs"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        if not path.is_absolute():
            path = BASE_DIR / path
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def lease_reminder_schedule(self) -> List[int]:
        values: List[int] = []
        for item in self.lease_reminder_days.split(","):
            item = item.strip()
            if item.isdigit():
                values.append(int(item))
        return sorted(values, reverse=True) or [60, 30, 7]

    def effective_ai_simulation(self) -> bool:
        return self.ai_simulation_mode or not bool(self.openai_api_key.strip())

    def effective_email_simulation(self) -> bool:
        return self.email_simulation_mode or not (bool(self.smtp_user.strip()) and bool(self.smtp_password.strip()))

    def effective_slack_simulation(self) -> bool:
        return self.slack_simulation_mode or not (bool(self.slack_bot_token.strip()) or bool(self.slack_webhook_url.strip()))

    def effective_sheets_simulation(self) -> bool:
        return self.google_sheets_simulation_mode or not bool(self.google_service_account_json.strip())

    def effective_pms_simulation(self) -> bool:
        return self.pms_saas_simulation_mode or not bool(self.pms_saas_api_key.strip())

    def get_sla_minutes(self, priority: str) -> Dict[str, int]:
        p = priority.upper()
        mapping = {
            "CRITICAL": {
                "response": self.sla_critical_response_minutes,
                "resolution": self.sla_critical_resolution_minutes,
            },
            "HIGH": {
                "response": self.sla_high_response_minutes,
                "resolution": self.sla_high_resolution_minutes,
            },
            "MEDIUM": {
                "response": self.sla_medium_response_minutes,
                "resolution": self.sla_medium_resolution_minutes,
            },
            "LOW": {
                "response": self.sla_low_response_minutes,
                "resolution": self.sla_low_resolution_minutes,
            },
        }
        return mapping.get(p, mapping["MEDIUM"])

    def masked_public_config(self) -> Dict[str, Any]:
        """Return safe configuration without exposing secret credentials."""
        return {
            "app_name": self.app_name,
            "app_env": self.app_env,
            "database_backend": "postgresql" if "postgresql" in self.database_url else "sqlite",
            "ai": {
                "model": self.openai_model,
                "simulation_mode": self.effective_ai_simulation(),
                "api_key_configured": bool(self.openai_api_key.strip()),
            },
            "email": {
                "smtp_host": self.smtp_host,
                "smtp_port": self.smtp_port,
                "smtp_from": self.smtp_from,
                "manager_email": self.manager_email,
                "simulation_mode": self.effective_email_simulation(),
                "credentials_configured": bool(self.smtp_user.strip() and self.smtp_password.strip()),
            },
            "slack": {
                "channel": self.slack_default_channel,
                "simulation_mode": self.effective_slack_simulation(),
                "credentials_configured": bool(self.slack_bot_token.strip() or self.slack_webhook_url.strip()),
            },
            "google_sheets": {
                "simulation_mode": self.effective_sheets_simulation(),
                "spreadsheet_configured": bool(self.google_spreadsheet_id.strip()),
            },
            "pms_saas": {
                "base_url": self.pms_saas_base_url,
                "simulation_mode": self.effective_pms_simulation(),
                "api_key_configured": bool(self.pms_saas_api_key.strip()),
            },
            "n8n": {
                "base_url": self.n8n_base_url,
                "local_scheduler_enabled": self.enable_local_scheduler,
            },
            "sla_thresholds": {
                "CRITICAL": self.get_sla_minutes("CRITICAL"),
                "HIGH": self.get_sla_minutes("HIGH"),
                "MEDIUM": self.get_sla_minutes("MEDIUM"),
                "LOW": self.get_sla_minutes("LOW"),
            },
            "lease_reminder_days": self.lease_reminder_schedule,
            "rent_thresholds": {
                "upcoming_days": self.rent_upcoming_days,
                "overdue_first_days": self.rent_overdue_first_days,
                "overdue_escalation_days": self.rent_overdue_escalation_days,
            },
            "baseline_manual_minutes": {
                "maintenance": self.baseline_manual_maintenance_minutes,
                "onboarding": self.baseline_manual_onboarding_minutes,
                "rent_reminder": self.baseline_manual_rent_reminder_minutes,
                "lease_renewal": self.baseline_manual_lease_renewal_minutes,
            },
        }


settings = Settings()
