"""
Tracker Checker Service
Async HTTP/UDP tracker health checking with latency measurement.
"""
from __future__ import annotations

import asyncio
import socket
import struct
import time
import urllib.parse
from dataclasses import dataclass, field
from typing import Optional

import aiohttp
import structlog

from config import settings

logger = structlog.get_logger(__name__)

# UDP tracker protocol constants
UDP_CONNECT_ACTION = 0
UDP_ANNOUNCE_ACTION = 1
UDP_MAGIC_CONSTANT = 0x41727101980


@dataclass
class TrackerResult:
    url: str
    is_online: bool = False
    latency_ms: Optional[int] = None
    seeders: Optional[int] = None
    leechers: Optional[int] = None
    error: Optional[str] = None
    protocol: str = "http"


async def check_tracker(url: str, info_hash: Optional[str] = None) -> TrackerResult:
    """
    Check a tracker's health. Supports HTTP, HTTPS, and UDP trackers.
    Returns a TrackerResult with online status and latency.
    """
    url = url.strip()
    parsed = urllib.parse.urlparse(url)
    protocol = parsed.scheme.lower()

    try:
        if protocol in ("http", "https"):
            return await _check_http_tracker(url, info_hash)
        elif protocol == "udp":
            return await _check_udp_tracker(url, info_hash)
        else:
            return TrackerResult(
                url=url,
                is_online=False,
                error=f"Unsupported protocol: {protocol}",
                protocol=protocol,
            )
    except asyncio.TimeoutError:
        return TrackerResult(url=url, is_online=False, error="Timeout", protocol=protocol)
    except Exception as e:
        return TrackerResult(url=url, is_online=False, error=str(e)[:200], protocol=protocol)


async def _check_http_tracker(url: str, info_hash: Optional[str] = None) -> TrackerResult:
    """Check HTTP/HTTPS tracker using scrape or announce endpoint."""
    parsed = urllib.parse.urlparse(url)
    protocol = parsed.scheme.lower()

    # Try scrape first (more efficient — no side effects)
    scrape_url = _build_scrape_url(url, info_hash)
    start = time.monotonic()

    timeout = aiohttp.ClientTimeout(
        total=settings.tracker_check_timeout_seconds,
        connect=settings.tracker_connect_timeout_seconds,
    )

    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(
                scrape_url,
                allow_redirects=True,
                headers={"User-Agent": "TorrentIntelligence/1.0"},
                ssl=False,  # Some trackers have self-signed certs
            ) as resp:
                latency_ms = int((time.monotonic() - start) * 1000)

                if resp.status == 200:
                    seeders, leechers = None, None
                    try:
                        body = await resp.read()
                        seeders, leechers = _parse_scrape_response(body, info_hash)
                    except Exception:
                        pass

                    return TrackerResult(
                        url=url,
                        is_online=True,
                        latency_ms=latency_ms,
                        seeders=seeders,
                        leechers=leechers,
                        protocol=protocol,
                    )
                else:
                    return TrackerResult(
                        url=url,
                        is_online=False,
                        latency_ms=latency_ms,
                        error=f"HTTP {resp.status}",
                        protocol=protocol,
                    )
    except aiohttp.ClientConnectorError as e:
        return TrackerResult(url=url, is_online=False, error=f"Connection refused: {str(e)[:100]}", protocol=protocol)
    except aiohttp.ServerDisconnectedError:
        return TrackerResult(url=url, is_online=False, error="Server disconnected", protocol=protocol)


def _build_scrape_url(announce_url: str, info_hash: Optional[str] = None) -> str:
    """Build a scrape URL from an announce URL."""
    # Replace /announce with /scrape per spec
    scrape_url = announce_url.replace("/announce", "/scrape")
    if info_hash and len(info_hash) == 40:
        # Convert hex hash to URL-encoded bytes
        raw_hash = bytes.fromhex(info_hash)
        encoded = urllib.parse.quote(raw_hash, safe="")
        scrape_url = f"{scrape_url}?info_hash={encoded}"
    return scrape_url


def _parse_scrape_response(body: bytes, info_hash: Optional[str] = None) -> tuple[Optional[int], Optional[int]]:
    """Parse bencoded scrape response to extract seeders/leechers."""
    try:
        import bencodepy
        data = bencodepy.decode(body)
        files = data.get(b"files", {})
        if not files:
            return None, None

        # Try specific info_hash or take first entry
        target = None
        if info_hash:
            raw_hash = bytes.fromhex(info_hash)
            target = files.get(raw_hash)

        if target is None and files:
            target = next(iter(files.values()))

        if target:
            complete = target.get(b"complete", None)
            incomplete = target.get(b"incomplete", None)
            return complete, incomplete
    except Exception:
        pass
    return None, None


async def _check_udp_tracker(url: str, info_hash: Optional[str] = None) -> TrackerResult:
    """Check UDP tracker using the UDP tracker protocol (BEP 15)."""
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname
    port = parsed.port or 6969

    if not host:
        return TrackerResult(url=url, is_online=False, error="Invalid host", protocol="udp")

    start = time.monotonic()

    try:
        # Resolve hostname
        loop = asyncio.get_event_loop()
        addr_info = await loop.getaddrinfo(host, port, type=socket.SOCK_DGRAM)
        if not addr_info:
            return TrackerResult(url=url, is_online=False, error="DNS resolution failed", protocol="udp")

        server_addr = addr_info[0][4][:2]  # (ip, port)

        # Create UDP socket
        transport, protocol_obj = await loop.create_datagram_endpoint(
            asyncio.DatagramProtocol,
            remote_addr=server_addr,
            family=socket.AF_INET,
        )

        # We'll use a raw socket approach instead
        transport.close()

        # Use asyncio's raw UDP instead
        result = await asyncio.wait_for(
            _udp_tracker_connect(host, port, url),
            timeout=settings.tracker_check_timeout_seconds,
        )

        latency_ms = int((time.monotonic() - start) * 1000)
        if result:
            return TrackerResult(
                url=url,
                is_online=True,
                latency_ms=latency_ms,
                protocol="udp",
            )
        else:
            return TrackerResult(url=url, is_online=False, error="No response", protocol="udp")

    except asyncio.TimeoutError:
        return TrackerResult(url=url, is_online=False, error="UDP timeout", protocol="udp")
    except Exception as e:
        return TrackerResult(url=url, is_online=False, error=str(e)[:200], protocol="udp")


async def _udp_tracker_connect(host: str, port: int, url: str) -> bool:
    """
    Perform UDP tracker connect handshake.
    Returns True if tracker responded to the connect request.
    """
    import random

    transaction_id = random.randint(0, 0xFFFFFFFF)
    # Connect request: magic_constant(8) + action(4) + transaction_id(4)
    connect_req = struct.pack(">QII", UDP_MAGIC_CONSTANT, UDP_CONNECT_ACTION, transaction_id)

    loop = asyncio.get_event_loop()
    future: asyncio.Future[bool] = loop.create_future()

    class UDPProtocol(asyncio.DatagramProtocol):
        def datagram_received(self, data: bytes, addr):
            if len(data) >= 16:
                action, tid = struct.unpack(">II", data[:8])
                if action == UDP_CONNECT_ACTION and tid == transaction_id:
                    if not future.done():
                        future.set_result(True)

        def error_received(self, exc):
            if not future.done():
                future.set_result(False)

        def connection_lost(self, exc):
            if not future.done():
                future.set_result(False)

    try:
        transport, _ = await loop.create_datagram_endpoint(
            UDPProtocol,
            remote_addr=(host, port),
        )
        transport.sendto(connect_req)
        try:
            result = await asyncio.wait_for(asyncio.shield(future), timeout=5.0)
            return result
        finally:
            transport.close()
    except Exception:
        return False


async def check_trackers_batch(
    tracker_urls: list[str],
    info_hash: Optional[str] = None,
    max_concurrent: int = 20,
) -> list[TrackerResult]:
    """Check multiple trackers concurrently with rate limiting."""
    semaphore = asyncio.Semaphore(max_concurrent)

    async def check_with_semaphore(url: str) -> TrackerResult:
        async with semaphore:
            return await check_tracker(url, info_hash)

    tasks = [check_with_semaphore(url) for url in tracker_urls]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    processed = []
    for url, result in zip(tracker_urls, results):
        if isinstance(result, Exception):
            processed.append(TrackerResult(url=url, is_online=False, error=str(result)))
        else:
            processed.append(result)

    return processed
