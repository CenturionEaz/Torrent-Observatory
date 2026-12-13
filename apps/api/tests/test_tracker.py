"""
Tests: Tracker Checker
"""
from __future__ import annotations

import pytest
from services.tracker_checker import check_tracker, TrackerResult


class TestTrackerResult:
    def test_tracker_result_defaults(self):
        result = TrackerResult(url="http://test.com/announce")
        assert result.is_online is False
        assert result.latency_ms is None
        assert result.seeders is None
        assert result.leechers is None
        assert result.error is None

    def test_tracker_result_online(self):
        result = TrackerResult(
            url="http://test.com/announce",
            is_online=True,
            latency_ms=150,
            seeders=42,
            leechers=7,
            protocol="http",
        )
        assert result.is_online is True
        assert result.latency_ms == 150
        assert result.seeders == 42


class TestTrackerURLValidation:
    @pytest.mark.asyncio
    async def test_unsupported_protocol(self):
        result = await check_tracker("ws://tracker.example.com/announce")
        assert result.is_online is False
        assert "protocol" in (result.error or "").lower() or result.error is not None

    @pytest.mark.asyncio
    async def test_invalid_url(self):
        result = await check_tracker("not_a_url")
        assert result.is_online is False

    @pytest.mark.asyncio
    async def test_http_tracker_timeout(self):
        # This will timeout — we just check it returns gracefully
        result = await check_tracker("http://192.0.2.1:1337/announce")  # TEST-NET IP
        assert isinstance(result, TrackerResult)
        assert result.is_online is False
