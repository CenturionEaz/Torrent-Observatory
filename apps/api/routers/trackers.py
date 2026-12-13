"""
Trackers Router
GET  /api/trackers             — list all known trackers with stats
GET  /api/trackers/{id}        — get single tracker details
GET  /api/trackers/{id}/history — time-series uptime/latency
POST /api/trackers/check       — trigger immediate check on a URL
"""
from __future__ import annotations

import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel

from database import get_db
from services.tracker_checker import check_tracker

logger = structlog.get_logger(__name__)
router = APIRouter()


class TrackerCheckRequest(BaseModel):
    url: str


@router.get("", summary="List all trackers with statistics")
async def list_trackers(
    online_only: bool = Query(False, description="Filter to online trackers only"),
    sort_by: str = Query("uptime_pct", description="Sort field: uptime_pct, latency_ms, url"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """
    List all known trackers with their current health statistics.
    Includes uptime percentage, average latency, and online status.
    """
    try:
        db = get_db()
        query = db.table("trackers").select(
            "id, url, protocol, is_online, last_checked, latency_ms, "
            "uptime_pct, check_count, success_count, last_error, tags"
        )

        if online_only:
            query = query.eq("is_online", True)

        # Sorting
        valid_sorts = {"uptime_pct", "latency_ms", "url", "last_checked"}
        if sort_by not in valid_sorts:
            sort_by = "uptime_pct"

        desc = sort_by in ("uptime_pct",)
        query = query.order(sort_by, desc=desc).range(offset, offset + limit - 1)

        response = query.execute()
        trackers = response.data or []

        # Count
        count_resp = db.table("trackers").select("id", count="exact").execute()
        total = count_resp.count or len(trackers)

        return {
            "trackers": trackers,
            "total": total,
            "online": sum(1 for t in trackers if t.get("is_online")),
        }
    except Exception as e:
        logger.error("Failed to list trackers", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve trackers")


@router.get("/{tracker_id}", summary="Get tracker details")
async def get_tracker(tracker_id: str):
    """Get full details for a single tracker by ID."""
    try:
        # Validate UUID
        uuid.UUID(tracker_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid tracker ID format")

    try:
        db = get_db()
        response = (
            db.table("trackers")
            .select("*")
            .eq("id", tracker_id)
            .single()
            .execute()
        )
        if not response.data:
            raise HTTPException(status_code=404, detail="Tracker not found")
        return response.data
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to fetch tracker", id=tracker_id, error=str(e))
        raise HTTPException(status_code=500, detail="Database error")


@router.get("/{tracker_id}/history", summary="Get tracker uptime/latency history")
async def get_tracker_history(
    tracker_id: str,
    limit: int = Query(48, ge=1, le=200, description="Number of data points"),
):
    """
    Get time-series uptime and latency history for a tracker.
    Returns up to 48 data points (24h at 30min intervals).
    """
    try:
        uuid.UUID(tracker_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid tracker ID format")

    try:
        db = get_db()
        response = (
            db.table("tracker_history")
            .select("checked_at, is_online, latency_ms, seeders, leechers")
            .eq("tracker_id", tracker_id)
            .order("checked_at", desc=True)
            .limit(limit)
            .execute()
        )
        history = list(reversed(response.data or []))
        return {"tracker_id": tracker_id, "history": history}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to fetch tracker history", id=tracker_id, error=str(e))
        raise HTTPException(status_code=500, detail="Database error")


@router.post("/check", summary="Check a tracker URL immediately")
async def check_tracker_now(body: TrackerCheckRequest, background_tasks: BackgroundTasks):
    """
    Immediately check a tracker URL and return its current status.
    Also saves the result to the database.
    """
    url = body.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="Tracker URL cannot be empty")

    # Validate URL scheme
    if not any(url.startswith(scheme) for scheme in ("http://", "https://", "udp://")):
        raise HTTPException(status_code=400, detail="URL must start with http://, https://, or udp://")

    result = await check_tracker(url)

    # Upsert tracker in DB
    background_tasks.add_task(_save_tracker_check, url, result)

    return {
        "url": result.url,
        "is_online": result.is_online,
        "latency_ms": result.latency_ms,
        "seeders": result.seeders,
        "leechers": result.leechers,
        "error": result.error,
        "protocol": result.protocol,
    }


async def _save_tracker_check(url: str, result) -> None:
    """Save tracker check result to database."""
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()

    try:
        db = get_db()

        # Try to fetch existing tracker for uptime calculation
        existing_resp = db.table("trackers").select(
            "id, check_count, success_count"
        ).eq("url", url).maybe_single().execute()

        if existing_resp.data:
            # Update existing tracker
            existing = existing_resp.data
            check_count = (existing.get("check_count") or 0) + 1
            success_count = (existing.get("success_count") or 0) + (1 if result.is_online else 0)
            uptime_pct = round(success_count / check_count * 100, 2)

            db.table("trackers").update(
                {
                    "is_online": result.is_online,
                    "latency_ms": result.latency_ms,
                    "last_error": result.error,
                    "last_checked": now,
                    "check_count": check_count,
                    "success_count": success_count,
                    "uptime_pct": uptime_pct,
                }
            ).eq("url", url).execute()

            tracker_id = existing["id"]
        else:
            # Insert new tracker record
            insert_resp = db.table("trackers").insert(
                {
                    "url": url,
                    "protocol": result.protocol,
                    "is_online": result.is_online,
                    "latency_ms": result.latency_ms,
                    "last_error": result.error,
                    "last_checked": now,
                    "check_count": 1,
                    "success_count": 1 if result.is_online else 0,
                    "uptime_pct": 100.0 if result.is_online else 0.0,
                }
            ).execute()
            tracker_id = insert_resp.data[0]["id"] if insert_resp.data else None

        # Insert history point
        if tracker_id:
            db.table("tracker_history").insert(
                {
                    "tracker_id": tracker_id,
                    "is_online": result.is_online,
                    "latency_ms": result.latency_ms,
                    "seeders": result.seeders,
                    "leechers": result.leechers,
                }
            ).execute()
    except Exception as e:
        logger.error("Failed to save tracker check", url=url, error=str(e))
