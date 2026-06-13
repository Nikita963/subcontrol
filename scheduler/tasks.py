"""Background scheduler for daily notification checks."""

from __future__ import annotations

import asyncio
import logging

from apscheduler.schedulers.background import BackgroundScheduler

from config import SCHEDULER_HOUR, SCHEDULER_MINUTE
from services.notification_service import run_daily_notifications

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def _run_notification_job() -> None:
    """Bridge sync scheduler job to async notification runner."""
    try:
        asyncio.run(run_daily_notifications())
    except Exception:
        logger.exception("Daily notification job failed")


def start_scheduler() -> BackgroundScheduler:
    """Start the APScheduler daily notification job."""
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    _scheduler = BackgroundScheduler()
    _scheduler.add_job(
        _run_notification_job,
        trigger="cron",
        hour=SCHEDULER_HOUR,
        minute=SCHEDULER_MINUTE,
        id="daily_notifications",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("Scheduler started: daily notifications at %02d:%02d", SCHEDULER_HOUR, SCHEDULER_MINUTE)
    return _scheduler


def stop_scheduler() -> None:
    """Shut down the scheduler."""
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
