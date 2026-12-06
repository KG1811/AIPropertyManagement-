"""Slack notification adapter with Webhook/Bot API support and simulation mode."""

from __future__ import annotations

import logging
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from backend.config import settings
from backend.models.operations import NotificationLog

logger = logging.getLogger(__name__)


class SlackAdapter:
    """Sends operational alerts to Slack or records simulated Slack dispatches."""

    def send_alert(
        self,
        db: Session,
        message: str,
        template_name: str = "slack_alert",
        channel: Optional[str] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
    ) -> NotificationLog:
        target_channel = channel or settings.slack_default_channel
        sim_mode = settings.effective_slack_simulation()
        status = "Simulated"
        error_msg: Optional[str] = None

        if not sim_mode:
            try:
                if settings.slack_webhook_url.strip():
                    resp = httpx.post(
                        settings.slack_webhook_url.strip(),
                        json={"text": f"[{target_channel}] {message}"},
                        timeout=8.0,
                    )
                    resp.raise_for_status()
                elif settings.slack_bot_token.strip():
                    resp = httpx.post(
                        "https://slack.com/api/chat.postMessage",
                        headers={"Authorization": f"Bearer {settings.slack_bot_token.strip()}"},
                        json={"channel": target_channel, "text": message},
                        timeout=8.0,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    if not data.get("ok"):
                        raise RuntimeError(data.get("error", "Slack API returned ok=false"))
                status = "Sent"
            except Exception as exc:
                status = "Failed"
                error_msg = str(exc)
                logger.error("Slack notification failed: %s", exc)

        log = NotificationLog(
            channel="slack",
            recipient=target_channel,
            subject=f"Slack: {template_name}",
            body=message,
            template_name=template_name,
            entity_type=entity_type,
            entity_id=entity_id,
            status=status,
            simulation_mode=sim_mode,
            error_message=error_msg,
        )
        db.add(log)
        db.flush()
        return log
