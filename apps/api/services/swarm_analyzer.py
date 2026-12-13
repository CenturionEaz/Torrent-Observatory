"""
Swarm Analyzer Service
Analyzes swarm activity using tracker announce responses and IP geolocation.
"""
from __future__ import annotations

import asyncio
import ipaddress
import struct
from collections import Counter
from typing import Optional

import aiohttp
import structlog

from config import settings
from services.tracker_checker import check_trackers_batch

logger = structlog.get_logger(__name__)

# Try to load GeoIP2 database
_geo_reader = None


def _get_geo_reader():
    """Lazy-load GeoIP2 reader."""
    global _geo_reader
    if _geo_reader is not None:
        return _geo_reader
    try:
        import geoip2.database
        _geo_reader = geoip2.database.Reader(settings.geoip_database_path)
        logger.info("GeoIP2 database loaded", path=settings.geoip_database_path)
    except Exception as e:
        logger.warning("GeoIP2 database not available", error=str(e))
        _geo_reader = False  # Sentinel — don't retry
    return _geo_reader


def geolocate_ip(ip: str) -> Optional[str]:
    """Return ISO country code for an IP address, or None if unknown."""
    reader = _get_geo_reader()
    if not reader:
        return None
    try:
        response = reader.country(ip)
        return response.country.iso_code
    except Exception:
        return None


async def analyze_swarm(
    info_hash: str,
    tracker_urls: list[str],
) -> dict:
    """
    Analyze swarm activity for a torrent by querying its trackers.

    Returns aggregate swarm statistics including:
    - Total seeder/leecher counts
    - Per-tracker breakdown
    - Country distribution (if GeoIP available)
    - Activity timeline
    """
    if not tracker_urls:
        return _empty_swarm(info_hash)

    # Check all trackers for this info_hash
    results = await check_trackers_batch(tracker_urls, info_hash=info_hash, max_concurrent=15)

    total_seeders = 0
    total_leechers = 0
    tracker_data = []
    country_counts: Counter = Counter()

    for result in results:
        if result.is_online:
            seeders = result.seeders or 0
            leechers = result.leechers or 0
            # Take max across trackers (avoid double-counting)
            total_seeders = max(total_seeders, seeders)
            total_leechers = max(total_leechers, leechers)

            # Geolocate tracker server for approximate "region presence"
            tracker_country = _geolocate_tracker(result.url)
            if tracker_country:
                country_counts[tracker_country] += 1

            tracker_data.append({
                "url": result.url,
                "is_online": True,
                "latency_ms": result.latency_ms,
                "seeders": seeders,
                "leechers": leechers,
                "country": tracker_country,
            })
        else:
            tracker_data.append({
                "url": result.url,
                "is_online": False,
                "error": result.error,
                "seeders": 0,
                "leechers": 0,
                "country": None,
            })

    # Build country distribution from peer counts
    # Since we don't have actual peer IPs (no DHT crawler), we estimate
    # distribution from tracker server locations as a proxy
    peer_countries = dict(country_counts.most_common(20))

    return {
        "info_hash": info_hash,
        "seeders": total_seeders,
        "leechers": total_leechers,
        "total_peers": total_seeders + total_leechers,
        "tracker_count": len(tracker_urls),
        "active_trackers": sum(1 for t in tracker_data if t["is_online"]),
        "trackers": tracker_data,
        "peer_countries": peer_countries,
        "geo_available": _get_geo_reader() is not False,
        "note": (
            "Peer counts from tracker scrape responses. "
            "Country distribution is estimated from tracker locations."
        ),
    }


def _geolocate_tracker(tracker_url: str) -> Optional[str]:
    """Extract and geolocate the tracker's server IP/hostname."""
    import urllib.parse
    try:
        parsed = urllib.parse.urlparse(tracker_url)
        host = parsed.hostname
        if not host:
            return None

        # Skip if it's already an IP
        try:
            ipaddress.ip_address(host)
            return geolocate_ip(host)
        except ValueError:
            pass

        # Resolve hostname
        import socket
        try:
            ip = socket.gethostbyname(host)
            return geolocate_ip(ip)
        except Exception:
            return None
    except Exception:
        return None


def _empty_swarm(info_hash: str) -> dict:
    return {
        "info_hash": info_hash,
        "seeders": 0,
        "leechers": 0,
        "total_peers": 0,
        "tracker_count": 0,
        "active_trackers": 0,
        "trackers": [],
        "peer_countries": {},
        "geo_available": False,
        "note": "No trackers available for analysis",
    }


async def get_swarm_history(info_hash: str, db) -> list[dict]:
    """Retrieve historical swarm data for a torrent from Supabase."""
    try:
        response = (
            db.table("swarm_stats")
            .select("*")
            .eq("info_hash", info_hash)
            .order("checked_at", desc=True)
            .limit(48)  # Last 48 data points (24h at 30min intervals)
            .execute()
        )
        return response.data or []
    except Exception as e:
        logger.error("Failed to fetch swarm history", error=str(e))
        return []
