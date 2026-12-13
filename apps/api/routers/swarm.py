"""
Swarm Router
GET /api/swarm/{hash}         — get current swarm data
GET /api/swarm/{hash}/history — get historical swarm data
WS  /api/swarm/{hash}/ws      — websocket for live updates
"""
from __future__ import annotations

import asyncio
import json

import structlog
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect, BackgroundTasks

from database import get_db
from services.swarm_analyzer import analyze_swarm, get_swarm_history
from services.torrent_parser import validate_info_hash

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.get("/{info_hash}", summary="Get swarm analysis for a torrent")
async def get_swarm(info_hash: str, background_tasks: BackgroundTasks):
    """
    Analyze the current swarm for a torrent.
    Queries all known trackers for peer counts and returns aggregate statistics.
    """
    normalized = validate_info_hash(info_hash)
    if not normalized:
        raise HTTPException(status_code=400, detail="Invalid info hash format")

    # Load trackers for this torrent
    trackers: list[str] = []
    try:
        db = get_db()
        stored = (
            db.table("torrents")
            .select("trackers")
            .eq("info_hash", normalized)
            .single()
            .execute()
        )
        if stored.data:
            trackers = stored.data.get("trackers") or []
    except Exception:
        pass

    # Add online public trackers as supplement
    try:
        db = get_db()
        public_resp = (
            db.table("trackers")
            .select("url")
            .eq("is_online", True)
            .limit(8)
            .execute()
        )
        public_trackers = [r["url"] for r in (public_resp.data or [])]
        all_trackers = list({*trackers, *public_trackers})[:20]
    except Exception:
        all_trackers = trackers or [
            "udp://tracker.opentrackr.org:1337/announce",
            "udp://open.tracker.cl:1337/announce",
        ]

    swarm_data = await analyze_swarm(normalized, all_trackers)

    # Persist snapshot in background
    background_tasks.add_task(_save_swarm_snapshot, normalized, swarm_data)

    # Load historical data
    try:
        db = get_db()
        history = await get_swarm_history(normalized, db)
    except Exception:
        history = []

    return {**swarm_data, "history": history}


@router.get("/{info_hash}/history", summary="Get historical swarm data")
async def get_swarm_history_endpoint(info_hash: str, limit: int = 48):
    """Get time-series swarm data for a torrent (up to 48 data points)."""
    normalized = validate_info_hash(info_hash)
    if not normalized:
        raise HTTPException(status_code=400, detail="Invalid info hash format")

    try:
        db = get_db()
        history = await get_swarm_history(normalized, db)
        return {"info_hash": normalized, "history": history}
    except Exception as e:
        logger.error("Failed to fetch swarm history", error=str(e))
        raise HTTPException(status_code=500, detail="Database error")


@router.websocket("/{info_hash}/ws")
async def swarm_websocket(websocket: WebSocket, info_hash: str):
    """
    WebSocket endpoint for live swarm monitoring.
    Connect to ws://localhost:8000/api/swarm/{info_hash}/ws
    Sends swarm updates every 30 seconds.
    """
    normalized = validate_info_hash(info_hash)
    if not normalized:
        await websocket.close(code=1008, reason="Invalid info hash")
        return

    await websocket.accept()
    logger.info("Swarm WebSocket connected", info_hash=normalized)

    # Load trackers for this torrent
    trackers: list[str] = []
    try:
        db = get_db()
        stored = (
            db.table("torrents")
            .select("trackers")
            .eq("info_hash", normalized)
            .single()
            .execute()
        )
        if stored.data:
            trackers = stored.data.get("trackers") or []
    except Exception:
        pass

    if not trackers:
        trackers = [
            "udp://tracker.opentrackr.org:1337/announce",
            "udp://open.tracker.cl:1337/announce",
        ]

    try:
        while True:
            try:
                swarm_data = await analyze_swarm(normalized, trackers)
                await websocket.send_text(json.dumps({
                    "type": "swarm_update",
                    "data": swarm_data,
                }))
            except Exception as e:
                logger.error("Swarm WS update error", error=str(e))
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "message": "Failed to fetch swarm data",
                }))

            await asyncio.sleep(30)

    except WebSocketDisconnect:
        logger.info("Swarm WebSocket disconnected", info_hash=normalized)
    except Exception as e:
        logger.error("Swarm WebSocket error", error=str(e))


async def _save_swarm_snapshot(info_hash: str, swarm_data: dict) -> None:
    """Persist swarm snapshot to Supabase."""
    try:
        db = get_db()
        db.table("swarm_stats").insert(
            {
                "info_hash": info_hash,
                "seeders": swarm_data.get("seeders", 0),
                "leechers": swarm_data.get("leechers", 0),
                "peer_countries": swarm_data.get("peer_countries", {}),
            }
        ).execute()
    except Exception as e:
        logger.error("Failed to save swarm snapshot", error=str(e))
