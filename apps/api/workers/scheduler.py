"""
Background Scheduler — APScheduler setup
"""
from __future__ import annotations

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config import settings

logger = structlog.get_logger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def start_scheduler() -> None:
    """Initialize and start the APScheduler."""
    global _scheduler
    from workers.tracker_refresh import refresh_all_trackers
    from workers.health_refresh import refresh_recent_health

    _scheduler = AsyncIOScheduler(timezone="UTC")

    # Refresh all trackers every 5 minutes
    _scheduler.add_job(
        refresh_all_trackers,
        trigger=IntervalTrigger(seconds=settings.tracker_check_interval_seconds),
        id="tracker_refresh",
        name="Refresh all tracker statuses",
        replace_existing=True,
        max_instances=1,
    )

    # Refresh health for recently active torrents every 15 minutes
    _scheduler.add_job(
        refresh_recent_health,
        trigger=IntervalTrigger(seconds=900),
        id="health_refresh",
        name="Refresh health for active torrents",
        replace_existing=True,
        max_instances=1,
    )

    _scheduler.start()
    logger.info("Scheduler started", jobs=len(_scheduler.get_jobs()))


async def stop_scheduler() -> None:
    """Stop the scheduler on shutdown."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
