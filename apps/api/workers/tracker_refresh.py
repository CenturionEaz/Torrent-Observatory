"""
Tracker Refresh Worker
Refreshes health status for all known trackers in the database.
"""
from __future__ import annotations

import asyncio

import structlog

from database import get_db
from services.tracker_checker import check_trackers_batch

logger = structlog.get_logger(__name__)


async def refresh_all_trackers() -> None:
    """
    Background job: Check all trackers in the database and update their status.
    Runs every 5 minutes via APScheduler.
    """
    logger.info("Starting tracker refresh job")
    try:
        db = get_db()
        response = db.table("trackers").select("id, url").execute()
        tracker_rows = response.data or []

        if not tracker_rows:
            logger.info("No trackers to refresh")
            return

        urls = [row["url"] for row in tracker_rows]
        id_map = {row["url"]: row["id"] for row in tracker_rows}

        logger.info(f"Checking {len(urls)} trackers...")

        results = await check_trackers_batch(urls, max_concurrent=20)

        # Batch update
        updates = []
        history_entries = []

        for result in results:
            tracker_id = id_map.get(result.url)
            if not tracker_id:
                continue

            # Compute new uptime percentage
            # We'll update it using the running average
            try:
                current = (
                    db.table("trackers")
                    .select("check_count, success_count")
                    .eq("id", tracker_id)
                    .single()
                    .execute()
                )
                if current.data:
                    check_count = (current.data["check_count"] or 0) + 1
                    success_count = (current.data["success_count"] or 0) + (1 if result.is_online else 0)
                    uptime_pct = round((success_count / check_count) * 100, 2)
                else:
                    check_count = 1
                    success_count = 1 if result.is_online else 0
                    uptime_pct = 100.0 if result.is_online else 0.0
            except Exception:
                check_count = 1
                success_count = 1 if result.is_online else 0
                uptime_pct = 100.0 if result.is_online else 0.0

            updates.append(
                db.table("trackers").update(
                    {
                        "is_online": result.is_online,
                        "latency_ms": result.latency_ms,
                        "last_error": result.error,
                        "check_count": check_count,
                        "success_count": success_count,
                        "uptime_pct": uptime_pct,
                        "last_checked": "now()",
                    }
                ).eq("id", tracker_id)
            )

            history_entries.append(
                {
                    "tracker_id": tracker_id,
                    "is_online": result.is_online,
                    "latency_ms": result.latency_ms,
                    "seeders": result.seeders,
                    "leechers": result.leechers,
                }
            )

        # Execute updates
        for update in updates:
            try:
                update.execute()
            except Exception as e:
                logger.error("Failed to update tracker", error=str(e))

        # Batch insert history
        if history_entries:
            try:
                db.table("tracker_history").insert(history_entries).execute()
            except Exception as e:
                logger.error("Failed to insert tracker history", error=str(e))

        online_count = sum(1 for r in results if r.is_online)
        logger.info(f"Tracker refresh complete: {online_count}/{len(results)} online")

    except Exception as e:
        logger.error("Tracker refresh job failed", error=str(e))
