# Health Scoring Algorithm

## Overview

The health scorer calculates a 0–100 score estimating the probability of successfully completing a torrent download. All data comes from **real tracker announcements** — no estimates or simulations.

## Input Data

The scorer takes the following real-measured inputs:

| Input | Source | Description |
|-------|--------|-------------|
| `seeders` | Tracker scrape | Max seeders across all responding trackers |
| `leechers` | Tracker scrape | Max leechers across all responding trackers |
| `active_trackers` | Ping results | Number of trackers that responded |
| `total_trackers` | Torrent metadata | Total trackers in the announce list |
| `metadata_available` | Parser | Whether full .torrent info is available |
| `creation_date` | Torrent metadata | When the torrent was created |
| `tracker_latencies` | Timing | List of response times in milliseconds |

## Scoring Formula

```python
health_score = (
    seeder_score    +   # 0–30 pts
    ratio_score     +   # 0–15 pts
    tracker_score   +   # 0–20 pts
    response_score  +   # 0–15 pts
    metadata_score  +   # 0–10 pts
    freshness_score     # 0–10 pts
)
```

### Factor Breakdown

#### 1. Seeder Score (0–30 points)
```
seeder_score = min(seeders / 50, 1.0) × 30
```
- Saturates at 50 seeders (more is better but doesn't change score)
- 0 seeders → 0 pts
- 10 seeders → 6 pts
- 50+ seeders → 30 pts

#### 2. Seeder/Leecher Ratio (0–15 points)
```
sl_ratio = seeders / max(leechers, 1)
ratio_score = min(sl_ratio / 5, 1.0) × 15
```
- Saturates at 5:1 ratio
- Leecher count defaults to 1 to avoid division by zero
- High demand + low supply = low score

#### 3. Tracker Availability (0–20 points)
```
tracker_score = (active_trackers / total_trackers) × 20
```
- Linear fraction of working trackers
- All trackers down → 0 pts
- All trackers online → 20 pts

#### 4. Tracker Response Rate (0–15 points)
```
response_score = (fast_trackers / total_trackers) × 15
```
Where `fast_trackers` = trackers that responded in < 2000ms

#### 5. Metadata Available (0–10 points)
```
metadata_score = 10 if full_metadata else 0
```
Binary: full .torrent info available = 10 pts, magnet-only = 0 pts

#### 6. Torrent Freshness (0–10 points)
```
if age_days ≤ 180:    freshness = 10.0          # Within 6 months
elif age_days ≤ 730:  freshness = 10 × (1 - (age - 180) / 550)
else:                 freshness = 0.0            # Over 2 years old
```

## Confidence Score

```
confidence = average(
    active_trackers / total_trackers,
    1.0 if metadata_available else 0,
    0.8 if any peer data found else excluded
) × 100
```

## Health Categories

| Score Range | Category | Meaning |
|-------------|----------|---------|
| 80–100 | Excellent | Very likely to complete quickly |
| 60–79 | Good | Should complete with normal speed |
| 40–59 | Fair | May be slow; check back later |
| 20–39 | Poor | Risk of stalling |
| 0–19 | Dead | Very unlikely to complete |

## Automatic Warnings

The scorer generates specific warnings when:
- `seeders == 0` → "No active seeders detected"
- `active_trackers == 0` → "All trackers offline"
- `total_trackers <= 1` → "Only 1 tracker — single point of failure"
- `sl_ratio < 0.1` → "Very low seeder/leecher ratio"
- `age_days > 730` → "Torrent is over 2 years old"
- `.torrent` metadata unavailable → "Metadata unavailable"

## Design Decisions

1. **Use max, not average, for peer counts** — Different trackers report different subsets of the swarm. Taking the maximum is more representative.
2. **Saturate at 50 seeders** — Beyond 50 seeders, download reliability is essentially guaranteed. Diminishing returns after that.
3. **6-month freshness window** — Torrents seeded within 6 months are almost always still active.
4. **Confidence ≠ Score** — A torrent with 1 tracker and 100 seeders has a high score but low confidence (only one data point).
