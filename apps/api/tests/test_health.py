"""
Tests: Health Scoring Algorithm
"""
from __future__ import annotations

import pytest
from services.health_scorer import score_torrent_health, score_category_label


class TestHealthScoring:
    def test_excellent_health(self):
        result = score_torrent_health(
            info_hash="a" * 40,
            seeders=100,
            leechers=10,
            active_trackers=5,
            total_trackers=5,
            metadata_available=True,
            creation_date="2025-01-01T00:00:00+00:00",
        )
        assert result.health_score >= 80
        assert result.category == "excellent"
        assert result.confidence > 50

    def test_dead_torrent_no_seeders(self):
        result = score_torrent_health(
            info_hash="b" * 40,
            seeders=0,
            leechers=0,
            active_trackers=0,
            total_trackers=3,
            metadata_available=False,
        )
        assert result.health_score < 30
        assert any("seeder" in w.lower() for w in result.warnings)

    def test_good_health(self):
        result = score_torrent_health(
            info_hash="c" * 40,
            seeders=20,
            leechers=5,
            active_trackers=3,
            total_trackers=4,
            metadata_available=True,
        )
        assert result.health_score >= 50
        assert result.seeder_leecher_ratio == pytest.approx(4.0, rel=0.1)

    def test_score_range(self):
        """Score must always be 0-100."""
        for seeders in [0, 1, 5, 50, 200]:
            result = score_torrent_health(
                info_hash="d" * 40,
                seeders=seeders,
                leechers=max(0, seeders // 2),
                active_trackers=min(seeders, 3),
                total_trackers=3,
                metadata_available=seeders > 0,
            )
            assert 0 <= result.health_score <= 100

    def test_no_trackers_warning(self):
        result = score_torrent_health(
            info_hash="e" * 40,
            seeders=5,
            leechers=1,
            active_trackers=0,
            total_trackers=0,
            metadata_available=True,
        )
        assert any("tracker" in w.lower() for w in result.warnings)

    def test_old_torrent_freshness_penalty(self):
        fresh_result = score_torrent_health(
            info_hash="f" * 40,
            seeders=5,
            leechers=1,
            active_trackers=2,
            total_trackers=2,
            metadata_available=True,
            creation_date="2025-06-01T00:00:00+00:00",  # Recent
        )
        old_result = score_torrent_health(
            info_hash="g" * 40,
            seeders=5,
            leechers=1,
            active_trackers=2,
            total_trackers=2,
            metadata_available=True,
            creation_date="2020-01-01T00:00:00+00:00",  # Old
        )
        assert fresh_result.breakdown.freshness_score >= old_result.breakdown.freshness_score

    def test_breakdown_sums_to_total(self):
        result = score_torrent_health(
            info_hash="h" * 40,
            seeders=30,
            leechers=10,
            active_trackers=3,
            total_trackers=4,
            metadata_available=True,
        )
        b = result.breakdown
        calculated = (
            b.seeder_score + b.ratio_score + b.tracker_score +
            b.response_score + b.metadata_score + b.freshness_score
        )
        assert abs(calculated - result.health_score) <= 2  # Allow rounding

    def test_category_labels(self):
        assert score_category_label(85) == "Excellent"
        assert score_category_label(65) == "Good"
        assert score_category_label(45) == "Fair"
        assert score_category_label(25) == "Poor"
        assert score_category_label(5) == "Dead"

    def test_recommendations_for_dead_torrent(self):
        result = score_torrent_health(
            info_hash="i" * 40,
            seeders=0,
            leechers=0,
            active_trackers=0,
            total_trackers=2,
            metadata_available=False,
        )
        assert len(result.recommendations) > 0
