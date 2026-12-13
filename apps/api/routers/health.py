"""
Health Router
POST /api/health/check — calculate health score for a torrent
GET  /api/health/{hash} — get latest stored health data
"""
from __future__ import annotations

from typing import Optional

import structlog
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from database import get_db
from services.health_scorer import score_torrent_health
from services.tracker_checker import check_trackers_batch
from services.torrent_parser import parse_magnet, validate_info_hash

logger = structlog.get_logger(__name__)
router = APIRouter()


class HealthCheckRequest(BaseModel):
    input: str  # magnet link, info hash, or torrent hash


class HealthResponse(BaseModel):
    info_hash: str
    health_score: int
    confidence: int
    category: str
    seeders: int
    leechers: int
    active_trackers: int
    total_trackers: int
    seeder_leecher_ratio: float
    metadata_available: bool
    warnings: list[str]
    recommendations: list[str]
    breakdown: dict


@router.post("/check", response_model=HealthResponse, summary="Check torrent health")
async def check_health(body: HealthCheckRequest, background_tasks: BackgroundTasks):
    """
    Calculate a health score for a torrent using real tracker data.

    Accepts:
    - Magnet links (magnet:?xt=...)
    - Info hashes (40-char hex)

    Returns a health score 0–100 with detailed breakdown and warnings.
    """
    raw = body.input.strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Input cannot be empty")

    info_hash = None
    trackers: list[str] = []
    metadata_available = False
    creation_date = None

    # Parse input
    if raw.startswith("magnet:?"):
        try:
            parsed = parse_magnet(raw)
            info_hash = parsed["info_hash"]
            trackers = parsed.get("trackers", [])
            metadata_available = False  # Magnet only — no full metadata yet
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
    else:
        info_hash = validate_info_hash(raw)
        if not info_hash:
            raise HTTPException(
                status_code=422,
                detail="Invalid input. Provide a magnet link or a 40-character hex info hash",
            )

    # Try to load stored metadata for trackers and creation date
    try:
        db = get_db()
        stored = db.table("torrents").select(
            "trackers, creation_date, raw_files"
        ).eq("info_hash", info_hash).single().execute()

        if stored.data:
            if not trackers:
                trackers = stored.data.get("trackers") or []
            creation_date = stored.data.get("creation_date")
            metadata_available = bool(stored.data.get("raw_files"))
    except Exception:
        pass  # Proceed without stored data

    # Add default public trackers if none found
    if not trackers:
        try:
            db = get_db()
            tr_resp = (
                db.table("trackers")
                .select("url")
                .eq("is_online", True)
                .limit(10)
                .execute()
            )
            trackers = [r["url"] for r in (tr_resp.data or [])]
        except Exception:
            pass

    if not trackers:
        # Last resort — hardcoded well-known trackers
        trackers = [
            "udp://tracker.opentrackr.org:1337/announce",
            "udp://open.tracker.cl:1337/announce",
            "https://tracker.gbitt.info/announce",
        ]

    # Check trackers with this info_hash
    tracker_results = await check_trackers_batch(trackers, info_hash=info_hash, max_concurrent=10)

    # Aggregate swarm data
    total_seeders = 0
    total_leechers = 0
    active_trackers = 0
    latencies: list[int] = []

    for result in tracker_results:
        if result.is_online:
            active_trackers += 1
            if result.latency_ms is not None:
                latencies.append(result.latency_ms)
            if result.seeders:
                total_seeders = max(total_seeders, result.seeders)
            if result.leechers:
                total_leechers = max(total_leechers, result.leechers)

    # Score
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

    # Persist health snapshot
    background_tasks.add_task(_save_health_snapshot, health_result)

    return {
        "info_hash": health_result.info_hash,
        "health_score": health_result.health_score,
        "confidence": health_result.confidence,
        "category": health_result.category,
        "seeders": health_result.seeders,
        "leechers": health_result.leechers,
        "active_trackers": health_result.active_trackers,
        "total_trackers": health_result.total_trackers,
        "seeder_leecher_ratio": health_result.seeder_leecher_ratio,
        "metadata_available": health_result.metadata_available,
        "warnings": health_result.warnings,
        "recommendations": health_result.recommendations,
        "breakdown": {
            "seeder_score": health_result.breakdown.seeder_score,
            "ratio_score": health_result.breakdown.ratio_score,
            "tracker_score": health_result.breakdown.tracker_score,
            "response_score": health_result.breakdown.response_score,
            "metadata_score": health_result.breakdown.metadata_score,
            "freshness_score": health_result.breakdown.freshness_score,
        },
    }


@router.get("/{info_hash}", response_model=HealthResponse, summary="Get stored health data")
async def get_health(info_hash: str):
    """Get the most recent health check result for a torrent."""
    normalized = validate_info_hash(info_hash)
    if not normalized:
        raise HTTPException(status_code=400, detail="Invalid info hash")

    try:
        db = get_db()
        response = (
            db.table("torrent_health")
            .select("*")
            .eq("info_hash", normalized)
            .order("checked_at", desc=True)
            .limit(1)
            .execute()
        )
        if not response.data:
            raise HTTPException(status_code=404, detail="No health data found for this torrent")
        data = response.data[0]
        return {
            "info_hash": data["info_hash"],
            "health_score": data["health_score"],
            "confidence": data["confidence"],
            "category": _score_to_category(data["health_score"]),
            "seeders": data.get("seeders", 0),
            "leechers": data.get("leechers", 0),
            "active_trackers": data.get("active_trackers", 0),
            "total_trackers": data.get("total_trackers", 0),
            "seeder_leecher_ratio": float(data.get("seeder_leecher_ratio", 0)),
            "metadata_available": data.get("metadata_available", False),
            "warnings": data.get("warnings") or [],
            "recommendations": data.get("recommendations") or [],
            "breakdown": data.get("score_breakdown") or {},
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to fetch health", info_hash=normalized, error=str(e))
        raise HTTPException(status_code=500, detail="Database error")


async def _save_health_snapshot(result) -> None:
    """Persist health check result to Supabase."""
    try:
        db = get_db()
        db.table("torrent_health").insert(
            {
                "info_hash": result.info_hash,
                "health_score": result.health_score,
                "confidence": result.confidence,
                "active_trackers": result.active_trackers,
                "total_trackers": result.total_trackers,
                "seeders": result.seeders,
                "leechers": result.leechers,
                "seeder_leecher_ratio": result.seeder_leecher_ratio,
                "metadata_available": result.metadata_available,
                "warnings": result.warnings,
                "recommendations": result.recommendations,
                "score_breakdown": {
                    "seeder_score": result.breakdown.seeder_score,
                    "ratio_score": result.breakdown.ratio_score,
                    "tracker_score": result.breakdown.tracker_score,
                    "response_score": result.breakdown.response_score,
                    "metadata_score": result.breakdown.metadata_score,
                    "freshness_score": result.breakdown.freshness_score,
                },
            }
        ).execute()
    except Exception as e:
        logger.error("Failed to save health snapshot", error=str(e))


def _score_to_category(score: int) -> str:
    if score >= 80:
        return "excellent"
    elif score >= 60:
        return "good"
    elif score >= 40:
        return "fair"
    elif score >= 20:
        return "poor"
    return "dead"
