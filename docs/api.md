# API Documentation

Base URL: `https://torrent-observatory-api.onrender.com`
Interactive docs: `BASE_URL/docs`

## Authentication

All endpoints are public (no authentication required).
Rate limiting is enforced at the infrastructure level.

---

## Metadata

### `POST /api/metadata/magnet`
Parse a magnet link.

**Request:**
```json
{ "magnet": "magnet:?xt=urn:btih:d8a757a24bb8..." }
```

**Response:**
```json
{
  "info_hash": "d8a757a24bb8d59b82b9c64bbf84bac4be9bdf73",
  "name": "My Torrent Name",
  "total_size": 1073741824,
  "file_count": 3,
  "piece_count": 1024,
  "piece_length": 1048576,
  "trackers": ["udp://tracker.opentrackr.org:1337/announce"],
  "is_private": false,
  "creation_date": "2024-01-15T10:00:00Z",
  "created_by": "µTorrent/3.5.5",
  "comment": null,
  "magnet_link": "magnet:?xt=...",
  "source": "magnet",
  "file_tree": [...],
  "raw_files": [{"path": "file.mkv", "size": 1073741824}]
}
```

### `POST /api/metadata/file`
Upload and parse a `.torrent` file.

**Request:** `multipart/form-data` with `file` field.

**Response:** Same as magnet endpoint.

### `GET /api/metadata/{info_hash}`
Get stored metadata for a previously analyzed torrent.

---

## Trackers

### `GET /api/trackers`
List all trackers with stats.

**Query params:**
- `online_only` (bool) — filter to online trackers
- `sort_by` (str) — `uptime_pct`, `latency_ms`, `url`
- `limit` (int, default 50) — max results
- `offset` (int) — pagination

### `GET /api/trackers/{id}`
Get single tracker details.

### `GET /api/trackers/{id}/history`
Get time-series uptime/latency for a tracker.

### `POST /api/trackers/check`
Immediately check a tracker URL.

**Request:**
```json
{ "url": "udp://tracker.opentrackr.org:1337/announce" }
```

---

## Health

### `POST /api/health/check`
Calculate real health score using live tracker data.

**Request:**
```json
{ "input": "magnet:?xt=urn:btih:..." }
```

**Response:**
```json
{
  "info_hash": "d8a757...",
  "health_score": 78,
  "confidence": 85,
  "category": "good",
  "seeders": 42,
  "leechers": 7,
  "active_trackers": 4,
  "total_trackers": 5,
  "seeder_leecher_ratio": 6.0,
  "metadata_available": true,
  "warnings": [],
  "recommendations": ["Torrent appears healthy — should download without issues"],
  "breakdown": {
    "seeder_score": 25.2,
    "ratio_score": 15.0,
    "tracker_score": 16.0,
    "response_score": 12.0,
    "metadata_score": 10.0,
    "freshness_score": 8.5
  }
}
```

### `GET /api/health/{info_hash}`
Get most recent stored health data.

---

## Swarm

### `GET /api/swarm/{info_hash}`
Analyze current swarm using tracker scrapes.

### `GET /api/swarm/{info_hash}/history`
Get historical swarm data.

### `WebSocket /ws/swarm/{info_hash}`
Live swarm updates every 30 seconds.

**Messages received:**
```json
{ "type": "swarm_update", "data": { "seeders": 42, ... } }
```

---

## Search

### `GET /api/search`
Search torrent metadata index.

**Query params:**
- `q` (required) — search query
- `limit` (default 20) — max results
- `offset` — pagination
- `sort_by` — `relevance`, `size`, `date`

### `GET /api/search/wiki`
Search wiki articles.

### `GET /api/search/suggestions`
Get autocomplete suggestions.

---

## Wiki

### `GET /api/wiki`
List all wiki articles.

### `GET /api/wiki/categories`
List categories with counts.

### `GET /api/wiki/{slug}`
Get a specific article by slug.

**Example slugs:**
- `what-is-a-torrent`
- `dht-explained`
- `magnet-links`
- `trackers-explained`
- `seeder-leecher-ratio`
- `nat-traversal`
- `private-trackers`
- `piece-hashing`
- `torrent-health-scoring`
- `peer-exchange`
- `torrent-encryption`

---

## Error Responses

All errors return JSON:
```json
{
  "detail": "Error message here"
}
```

| Status | Meaning |
|--------|---------|
| 400 | Bad Request — invalid input format |
| 404 | Not Found |
| 413 | File too large |
| 415 | Unsupported media type |
| 422 | Validation Error |
| 500 | Internal Server Error |
