"""
Database — Supabase async client wrapper
"""
from __future__ import annotations

import structlog
from supabase import create_client, Client

from config import settings

logger = structlog.get_logger(__name__)

_client: Client | None = None


def get_db() -> Client:
    """Return the Supabase client singleton."""
    global _client
    if _client is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _client


async def init_db() -> None:
    """Initialize the Supabase client."""
    global _client
    try:
        # Use service key for backend operations if available, else anon key
        key = settings.supabase_service_key or settings.supabase_anon_key
        _client = create_client(settings.supabase_url, key)
        logger.info("Supabase client initialized", url=settings.supabase_url)
    except Exception as e:
        logger.error("Failed to initialize Supabase client", error=str(e))
        raise


def get_anon_db() -> Client:
    """Return a client using the anon key (for public-facing reads)."""
    return create_client(settings.supabase_url, settings.supabase_anon_key)
