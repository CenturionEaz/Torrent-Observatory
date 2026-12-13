"""
Search Service
PostgreSQL full-text search for torrent metadata and wiki articles.
"""
from __future__ import annotations

import re
from typing import Any, Optional

import structlog

logger = structlog.get_logger(__name__)

SAFE_QUERY_RE = re.compile(r"[^\w\s\-\.]+", re.UNICODE)


def sanitize_query(query: str) -> str:
    """Sanitize a search query for safe use in FTS queries."""
    query = query.strip()
    # Remove SQL special characters but keep spaces, hyphens, dots
    query = SAFE_QUERY_RE.sub(" ", query)
    # Collapse multiple spaces
    query = " ".join(query.split())
    return query[:200]  # Max 200 chars


def build_tsquery(query: str) -> str:
    """Convert a search query to a PostgreSQL tsquery string."""
    words = query.split()
    if not words:
        return ""
    # Prefix search on last word, exact on others
    terms = [f"{w}:*" if i == len(words) - 1 else w for i, w in enumerate(words)]
    return " & ".join(terms)


async def search_torrents(
    db,
    query: str,
    limit: int = 20,
    offset: int = 0,
    min_health: Optional[int] = None,
    category: Optional[str] = None,
    sort_by: str = "relevance",  # relevance, size, date, health
) -> dict[str, Any]:
    """
    Full-text search over torrent metadata.
    Uses PostgreSQL tsvector for efficient fuzzy text search.
    """
    query = sanitize_query(query)
    if not query:
        return {"results": [], "total": 0, "query": ""}

    try:
        # Build query with all chaining up front
        tsquery = build_tsquery(query) if query else None

        # Select query — chain text_search before order/range
        if tsquery:
            select_query = (
                db.table("torrents")
                .select(
                    "id, info_hash, name, total_size, file_count, trackers, "
                    "creation_date, created_at, is_private, comment"
                )
                .text_search("search_vector", tsquery)
            )
        else:
            select_query = (
                db.table("torrents")
                .select(
                    "id, info_hash, name, total_size, file_count, trackers, "
                    "creation_date, created_at, is_private, comment"
                )
            )

        # Sorting (after text_search)
        if sort_by == "size":
            select_query = select_query.order("total_size", desc=True)
        else:
            select_query = select_query.order("created_at", desc=True)

        # Pagination
        select_query = select_query.range(offset, offset + limit - 1)
        response = select_query.execute()
        results = response.data or []

        # Count query — chain text_search before execute
        if tsquery:
            count_response = (
                db.table("torrents")
                .select("id", count="exact")
                .text_search("search_vector", tsquery)
                .execute()
            )
        else:
            count_response = (
                db.table("torrents")
                .select("id", count="exact")
                .execute()
            )
        total = count_response.count or len(results)

        return {
            "results": results,
            "total": total,
            "query": query,
            "limit": limit,
            "offset": offset,
        }

    except Exception as e:
        logger.error("Search failed", query=query, error=str(e))
        # Fallback: ilike search
        try:
            response = (
                db.table("torrents")
                .select("id, info_hash, name, total_size, file_count, trackers, creation_date, created_at, is_private")
                .ilike("name", f"%{query}%")
                .order("created_at", desc=True)
                .range(offset, offset + limit - 1)
                .execute()
            )
            return {
                "results": response.data or [],
                "total": len(response.data or []),
                "query": query,
                "limit": limit,
                "offset": offset,
            }
        except Exception as e2:
            logger.error("Fallback search also failed", error=str(e2))
            return {"results": [], "total": 0, "query": query}


async def search_wiki(
    db,
    query: str,
    limit: int = 10,
    category: Optional[str] = None,
) -> list[dict]:
    """Search wiki articles using full-text search."""
    query = sanitize_query(query)
    if not query:
        return []

    try:
        tsquery = build_tsquery(query)

        # Build full query chain with text_search first
        if category:
            select_query = (
                db.table("wiki_articles")
                .select("id, slug, title, excerpt, category, tags, read_time, updated_at")
                .text_search("search_vector", tsquery)
                .eq("category", category)
                .order("updated_at", desc=True)
                .limit(limit)
            )
        else:
            select_query = (
                db.table("wiki_articles")
                .select("id, slug, title, excerpt, category, tags, read_time, updated_at")
                .text_search("search_vector", tsquery)
                .order("updated_at", desc=True)
                .limit(limit)
            )

        response = select_query.execute()
        return response.data or []

    except Exception as e:
        logger.error("Wiki search failed", error=str(e))
        # Fallback: ilike
        try:
            q = (
                db.table("wiki_articles")
                .select("id, slug, title, excerpt, category, tags, read_time, updated_at")
                .ilike("title", f"%{query}%")
                .limit(limit)
            )
            if category:
                q = q.eq("category", category)
            return q.execute().data or []
        except Exception:
            return []
