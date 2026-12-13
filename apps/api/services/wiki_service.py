"""
Wiki Service — CRUD for wiki articles via Supabase
"""
from __future__ import annotations

from typing import Optional

import structlog

logger = structlog.get_logger(__name__)


async def get_all_articles(db, category: Optional[str] = None) -> list[dict]:
    """List all wiki articles, optionally filtered by category."""
    try:
        query = (
            db.table("wiki_articles")
            .select("id, slug, title, excerpt, category, tags, read_time, created_at, updated_at")
            .order("category")
            .order("title")
        )
        if category:
            query = query.eq("category", category)
        response = query.execute()
        return response.data or []
    except Exception as e:
        logger.error("Failed to fetch wiki articles", error=str(e))
        return []


async def get_article_by_slug(db, slug: str) -> Optional[dict]:
    """Get a single wiki article by its slug."""
    try:
        response = (
            db.table("wiki_articles")
            .select("*")
            .eq("slug", slug)
            .single()
            .execute()
        )
        return response.data
    except Exception as e:
        logger.error("Failed to fetch wiki article", slug=slug, error=str(e))
        return None


async def get_categories(db) -> list[dict]:
    """Get all distinct categories with article counts."""
    try:
        response = (
            db.table("wiki_articles")
            .select("category")
            .execute()
        )
        data = response.data or []
        counts: dict[str, int] = {}
        for row in data:
            cat = row.get("category", "uncategorized")
            counts[cat] = counts.get(cat, 0) + 1

        return [{"category": cat, "count": cnt} for cat, cnt in sorted(counts.items())]
    except Exception as e:
        logger.error("Failed to fetch categories", error=str(e))
        return []
