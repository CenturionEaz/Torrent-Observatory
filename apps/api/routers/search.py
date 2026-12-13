"""
Search Router
GET /api/search          — search torrent metadata
GET /api/search/wiki     — search wiki articles
"""
from __future__ import annotations

from typing import Optional

import structlog
from fastapi import APIRouter, HTTPException, Query

from database import get_db
from services.search_service import search_torrents, search_wiki

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.get("", summary="Search torrent metadata index")
async def search(
    q: str = Query(..., min_length=1, max_length=200, description="Search query"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("relevance", description="Sort: relevance, size, date"),
):
    """
    Full-text search over the torrent metadata index.
    Uses PostgreSQL tsvector for efficient fuzzy matching.

    Does NOT return download links or files — only metadata (name, size, trackers, etc.)
    """
    try:
        db = get_db()
        result = await search_torrents(
            db=db,
            query=q,
            limit=limit,
            offset=offset,
            sort_by=sort_by,
        )
        return result
    except Exception as e:
        logger.error("Search endpoint error", query=q, error=str(e))
        raise HTTPException(status_code=500, detail="Search failed")


@router.get("/wiki", summary="Search wiki articles")
async def search_wiki_endpoint(
    q: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(10, ge=1, le=50),
    category: Optional[str] = Query(None),
):
    """Search the BitTorrent knowledge wiki."""
    try:
        db = get_db()
        results = await search_wiki(db=db, query=q, limit=limit, category=category)
        return {"results": results, "query": q}
    except Exception as e:
        logger.error("Wiki search endpoint error", query=q, error=str(e))
        raise HTTPException(status_code=500, detail="Wiki search failed")


@router.get("/suggestions", summary="Get search suggestions")
async def get_suggestions(
    q: str = Query(..., min_length=2, max_length=100),
):
    """Get autocomplete suggestions based on stored torrent names."""
    try:
        db = get_db()
        response = (
            db.table("torrents")
            .select("name, info_hash, total_size")
            .ilike("name", f"{q}%")
            .order("created_at", desc=True)
            .limit(8)
            .execute()
        )
        suggestions = [
            {"name": r["name"], "info_hash": r["info_hash"], "size": r["total_size"]}
            for r in (response.data or [])
        ]
        return {"suggestions": suggestions}
    except Exception as e:
        logger.error("Suggestions error", error=str(e))
        return {"suggestions": []}
