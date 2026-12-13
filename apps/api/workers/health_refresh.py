"""
Health Refresh Worker
Re-checks health for recently accessed torrents.
"""
from __future__ import annotations

import asyncio

import structlog

from database import get_db
from services.health_scorer import score_torrent_health
from services.tracker_checker import check_trackers_batch

logger = structlog.get_logger(__name__)


async def refresh_recent_health() -> None:
    """
    Background job: Re-check health for torrents with recent health checks.
    Runs every 15 minutes. Processes up to 20 torrents per run.
    """
    logger.info("Starting health refresh job")
    try:
        db = get_db()

        # Get recently checked torrents (last 24 hours)
        response = (
            db.table("torrent_health")
            .select("info_hash")
            .order("checked_at", desc=True)
            .limit(20)
            .execute()
        )
        if not response.data:
            logger.info("No recent torrents to refresh health for")
            return

        # Deduplicate
        hashes = list({row["info_hash"] for row in response.data})
        logger.info(f"Refreshing health for {len(hashes)} torrents")

        for info_hash in hashes:
            try:
                # Get stored trackers
                torrent_resp = (
                    db.table("torrents")
                    .select("trackers, creation_date, raw_files")
                    .eq("info_hash", info_hash)
                    .single()
                    .execute()
                )

                trackers: list[str] = []
                creation_date = None
                metadata_available = False

                if torrent_resp.data:
                    trackers = torrent_resp.data.get("trackers") or []
                    creation_date = torrent_resp.data.get("creation_date")
                    metadata_available = bool(torrent_resp.data.get("raw_files"))

                if not trackers:
                    # Use online public trackers
                    tr_resp = (
                        db.table("trackers")
                        .select("url")
                        .eq("is_online", True)
                        .limit(5)
                        .execute()
                    )
                    trackers = [r["url"] for r in (tr_resp.data or [])]

                if not trackers:
                    continue

                # Quick check
                results = await check_trackers_batch(trackers, info_hash=info_hash, max_concurrent=5)

                total_seeders = 0
                total_leechers = 0
                active_trackers = 0
                latencies: list[int] = []

                for r in results:
                    if r.is_online:
                        active_trackers += 1
                        if r.latency_ms:
                            latencies.append(r.latency_ms)
                        if r.seeders:
                            total_seeders = max(total_seeders, r.seeders)
                        if r.leechers:
                            total_leechers = max(total_leechers, r.leechers)

                health_result = score_torrent_health(
                    info_hash=info_hash,
                    seeders=total_seeders,
                    leechers=total_leechers,
                    active_trackers=active_trackers,
                    total_trackers=len(trackers),
                    metadata_available=metadata_available,
                    creation_date=creation_date,
                    tracker_latencies=latencies,
                )

                db.table("torrent_health").insert(
                    {
                        "info_hash": info_hash,
                        "health_score": health_result.health_score,
                        "confidence": health_result.confidence,
                        "active_trackers": health_result.active_trackers,
                        "total_trackers": health_result.total_trackers,
                        "seeders": health_result.seeders,
                        "leechers": health_result.leechers,
                        "seeder_leecher_ratio": health_result.seeder_leecher_ratio,
                        "metadata_available": health_result.metadata_available,
                        "warnings": health_result.warnings,
                        "recommendations": health_result.recommendations,
                    }
                ).execute()

            except Exception as e:
                logger.error("Failed to refresh health", info_hash=info_hash, error=str(e))
                continue

        logger.info("Health refresh complete")

    except Exception as e:
        logger.error("Health refresh job failed", error=str(e))
