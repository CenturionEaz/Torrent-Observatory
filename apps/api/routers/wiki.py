"""
Wiki Router
GET /api/wiki             — list all articles (grouped by category)
GET /api/wiki/categories  — list categories
GET /api/wiki/{slug}      — get article by slug
"""
from __future__ import annotations

from typing import Optional

import structlog
from fastapi import APIRouter, HTTPException, Query

from database import get_db
from services.wiki_service import get_all_articles, get_article_by_slug, get_categories

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.get("", summary="List all wiki articles")
async def list_articles(
    category: Optional[str] = Query(None, description="Filter by category"),
):
    """List all BitTorrent knowledge wiki articles, optionally filtered by category."""
    try:
        db = get_db()
        articles = await get_all_articles(db, category=category)
        return {"articles": articles, "total": len(articles)}
    except Exception as e:
        logger.error("Failed to list wiki articles", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve wiki articles")


@router.get("/categories", summary="List wiki categories")
async def list_categories():
    """Get all wiki categories with article counts."""
    try:
        db = get_db()
        categories = await get_categories(db)
        return {"categories": categories}
    except Exception as e:
        logger.error("Failed to list categories", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve categories")


@router.get("/{slug}", summary="Get wiki article by slug")
async def get_article(slug: str):
    """
    Get a single wiki article by its URL slug.
    Returns the full markdown content.
    """
    # Sanitize slug
    if not slug or len(slug) > 100 or not slug.replace("-", "").isalnum():
        raise HTTPException(status_code=400, detail="Invalid article slug")

    try:
        db = get_db()
        article = await get_article_by_slug(db, slug)
        if not article:
            raise HTTPException(status_code=404, detail=f"Article '{slug}' not found")
        return article
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to fetch wiki article", slug=slug, error=str(e))
        raise HTTPException(status_code=500, detail="Database error")
