"""
Health Scorer Service
Custom torrent health scoring algorithm using real tracker data.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class HealthScoreBreakdown:
    seeder_score: float = 0.0      # 0–30 pts
    ratio_score: float = 0.0       # 0–15 pts
    tracker_score: float = 0.0     # 0–20 pts
    response_score: float = 0.0    # 0–15 pts
    metadata_score: float = 0.0    # 0–10 pts
    freshness_score: float = 0.0   # 0–10 pts
    total: int = 0
    confidence: int = 0


@dataclass
class HealthResult:
    info_hash: str
    health_score: int                      # 0–100
    confidence: int                        # 0–100 %
    category: str                          # 'excellent', 'good', 'fair', 'poor', 'dead'
    seeders: int = 0
    leechers: int = 0
    active_trackers: int = 0
    total_trackers: int = 0
    seeder_leecher_ratio: float = 0.0
    metadata_available: bool = False
    warnings: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    breakdown: HealthScoreBreakdown = field(default_factory=HealthScoreBreakdown)


def score_torrent_health(
    info_hash: str,
    seeders: int = 0,
    leechers: int = 0,
    active_trackers: int = 0,
    total_trackers: int = 0,
    metadata_available: bool = False,
    creation_date: Optional[str] = None,
    tracker_latencies: Optional[list[int]] = None,
) -> HealthResult:
    """
    Calculate a health score for a torrent based on real observed data.

    Scoring weights:
      - Seeder count:        30% (saturates at 50+ seeders)
      - Seeder/Leecher ratio: 15% (saturates at 5:1)
      - Active tracker count: 20% (fraction of total)
      - Tracker response rate: 15% (fraction responding < 2s)
      - Metadata available:   10% (binary)
      - Torrent freshness:    10% (penalized > 6 months old)
    """
    warnings: list[str] = []
    recommendations: list[str] = []

    # ── Seeder score (30%) ──────────────────────────────────
    # Saturates at 50 seeders. 0 seeders = 0 pts.
    seeder_score = min(seeders / 50.0, 1.0) * 30.0

    # ── Ratio score (15%) ──────────────────────────────────
    sl_ratio = seeders / max(leechers, 1)
    ratio_score = min(sl_ratio / 5.0, 1.0) * 15.0

    # ── Tracker availability score (20%) ───────────────────
    if total_trackers > 0:
        tracker_score = (active_trackers / total_trackers) * 20.0
    else:
        tracker_score = 0.0

    # ── Tracker response rate score (15%) ──────────────────
    # Based on latency: responses under 2000ms count as "fast"
    if tracker_latencies and len(tracker_latencies) > 0:
        fast_trackers = sum(1 for lat in tracker_latencies if lat < 2000)
        response_score = (fast_trackers / len(tracker_latencies)) * 15.0
    elif active_trackers > 0 and total_trackers > 0:
        # Estimate from active/total ratio
        response_score = (active_trackers / total_trackers) * 15.0
    else:
        response_score = 0.0

    # ── Metadata score (10%) ───────────────────────────────
    metadata_score = 10.0 if metadata_available else 0.0

    # ── Freshness score (10%) ──────────────────────────────
    freshness_score = 0.0
    age_days = 0
    if creation_date:
        try:
            if isinstance(creation_date, str):
                created = datetime.fromisoformat(creation_date.replace("Z", "+00:00"))
            else:
                created = creation_date
            now = datetime.now(tz=timezone.utc)
            age_days = (now - created).days
            # Full score within 6 months, then linear decay to 0 at 2 years
            if age_days <= 180:
                freshness_score = 10.0
            elif age_days <= 730:
                freshness_score = max(0.0, 10.0 * (1 - (age_days - 180) / 550))
            else:
                freshness_score = 0.0
        except Exception:
            freshness_score = 5.0  # Neutral if date is unparseable

    # ── Total ───────────────────────────────────────────────
    raw_score = (
        seeder_score + ratio_score + tracker_score +
        response_score + metadata_score + freshness_score
    )
    health_score = max(0, min(100, int(round(raw_score))))

    # ── Confidence ─────────────────────────────────────────
    # Confidence is based on how much data we actually collected
    confidence_factors = []
    if total_trackers > 0:
        confidence_factors.append(active_trackers / total_trackers)
    if metadata_available:
        confidence_factors.append(1.0)
    if seeders > 0 or leechers > 0:
        confidence_factors.append(0.8)

    confidence = int(sum(confidence_factors) / max(len(confidence_factors), 1) * 100) if confidence_factors else 20

    # ── Category ───────────────────────────────────────────
    if health_score >= 80:
        category = "excellent"
    elif health_score >= 60:
        category = "good"
    elif health_score >= 40:
        category = "fair"
    elif health_score >= 20:
        category = "poor"
    else:
        category = "dead"

    # ── Warnings ───────────────────────────────────────────
    if seeders == 0:
        warnings.append("No active seeders detected — download may be impossible")
    elif seeders < 3:
        warnings.append(f"Very few seeders ({seeders}) — download may be slow or stall")

    if active_trackers == 0:
        warnings.append("All trackers offline — using DHT/PEX only")
    elif total_trackers > 0 and active_trackers < total_trackers:
        offline = total_trackers - active_trackers
        warnings.append(f"{offline} of {total_trackers} trackers are offline")

    if total_trackers <= 1:
        warnings.append("Only 1 tracker available — single point of failure")

    if not metadata_available:
        warnings.append("Full metadata unavailable — limited file information")

    if age_days > 730:
        warnings.append(f"Torrent is {age_days // 365} years old — may have reduced availability")
    elif age_days > 365:
        warnings.append(f"Torrent is over 1 year old")

    if sl_ratio < 0.1 and leechers > 0:
        warnings.append(f"Very low seeder/leecher ratio ({sl_ratio:.2f}:1) — high demand, low supply")

    # ── Recommendations ────────────────────────────────────
    if seeders == 0:
        recommendations.append("Try a magnet link with additional trackers")
        recommendations.append("Check if the torrent has a private tracker version")

    if active_trackers == 0:
        recommendations.append("Enable DHT and Peer Exchange in your torrent client")

    if health_score < 40:
        recommendations.append("Consider searching for a newer version of this torrent")
        recommendations.append("Check related torrents for better health")

    if health_score >= 60 and not warnings:
        recommendations.append("Torrent appears healthy — should download without issues")

    return HealthResult(
        info_hash=info_hash,
        health_score=health_score,
        confidence=confidence,
        category=category,
        seeders=seeders,
        leechers=leechers,
        active_trackers=active_trackers,
        total_trackers=total_trackers,
        seeder_leecher_ratio=round(sl_ratio, 4),
        metadata_available=metadata_available,
        warnings=warnings,
        recommendations=recommendations,
        breakdown=HealthScoreBreakdown(
            seeder_score=round(seeder_score, 2),
            ratio_score=round(ratio_score, 2),
            tracker_score=round(tracker_score, 2),
            response_score=round(response_score, 2),
            metadata_score=round(metadata_score, 2),
            freshness_score=round(freshness_score, 2),
            total=health_score,
            confidence=confidence,
        ),
    )


def score_category_label(score: int) -> str:
    """Return a human-readable label for a health score."""
    if score >= 80:
        return "Excellent"
    elif score >= 60:
        return "Good"
    elif score >= 40:
        return "Fair"
    elif score >= 20:
        return "Poor"
    else:
        return "Dead"
