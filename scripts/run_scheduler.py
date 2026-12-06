"""Python APScheduler fallback for daily lease renewal and rent reminder workflows when n8n is offline."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.database.session import SessionLocal
from backend.services.lease_rent_service import run_lease_renewal_sweep, run_rent_reminder_sweep

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("propertyops.scheduler")


def daily_operations_job() -> None:
    db = SessionLocal()
    try:
        lease_res = run_lease_renewal_sweep(db, actor="python_scheduler")
        rent_res = run_rent_reminder_sweep(db, actor="python_scheduler")
        db.commit()
        logger.info("Daily sweeps completed | lease=%s | rent=%s", lease_res, rent_res)
    except Exception as exc:
        db.rollback()
        logger.error("Daily scheduler job failed: %s", exc)
    finally:
        db.close()


if __name__ == "__main__":
    logger.info("Starting AI PropertyOps Python Scheduler fallback (daily 08:00 UTC)...")
    daily_operations_job()
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(daily_operations_job, "cron", hour=8, minute=0)
    scheduler.start()
