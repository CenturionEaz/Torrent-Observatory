# Database Schema Documentation

## Overview

The Torrent Observatory uses **Supabase PostgreSQL** with Row Level Security (RLS).
All tables are publicly readable; writes require the service role key.

---

## Tables

### `torrents`
Core metadata store for analyzed torrents.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key |
| `info_hash` | TEXT UNIQUE | 40-char hex SHA-1 info hash |
| `name` | TEXT | Torrent display name |
| `total_size` | BIGINT | Total bytes across all files |
| `piece_count` | INTEGER | Number of SHA-1 piece hashes |
| `piece_length` | INTEGER | Bytes per piece |
| `creation_date` | TIMESTAMPTZ | When the torrent was created |
| `created_by` | TEXT | Client that created the torrent |
| `comment` | TEXT | Embedded comment |
| `source` | TEXT | `magnet` or `torrent_file` |
| `is_private` | BOOLEAN | Private torrent flag |
| `file_count` | INTEGER | Number of files |
| `raw_files` | JSONB | Array of `{path, size}` objects |
| `trackers` | TEXT[] | Announce URL list |
| `magnet_link` | TEXT | Reconstructed magnet URI |
| `search_vector` | TSVECTOR | Auto-generated FTS vector |

**Indexes:** `info_hash` (unique), `name` (gin_trgm), `search_vector` (gin), `created_at`

---

### `trackers`
Registry of known BitTorrent trackers with health metrics.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key |
| `url` | TEXT UNIQUE | Full announce URL |
| `protocol` | TEXT | `http`, `https`, or `udp` |
| `is_online` | BOOLEAN | Current online status |
| `last_checked` | TIMESTAMPTZ | Last health check time |
| `latency_ms` | INTEGER | Latest response latency |
| `uptime_pct` | DECIMAL | Rolling uptime percentage |
| `check_count` | INTEGER | Total checks performed |
| `success_count` | INTEGER | Successful responses |
| `last_error` | TEXT | Most recent error message |
| `tags` | TEXT[] | Labels: `public`, `private` |

---

### `tracker_history`
Time-series health data for trackers.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key |
| `tracker_id` | UUID | FK → `trackers.id` |
| `checked_at` | TIMESTAMPTZ | When this check was done |
| `is_online` | BOOLEAN | Online status at check time |
| `latency_ms` | INTEGER | Latency at check time |
| `seeders` | INTEGER | Seeder count (if scraped) |
| `leechers` | INTEGER | Leecher count (if scraped) |
| `info_hash` | TEXT | Torrent that triggered check |

---

### `torrent_health`
Health score snapshots for torrents.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key |
| `info_hash` | TEXT | Torrent info hash |
| `checked_at` | TIMESTAMPTZ | Check timestamp |
| `health_score` | INTEGER | 0–100 health score |
| `confidence` | INTEGER | 0–100 confidence % |
| `active_trackers` | INTEGER | Responsive trackers |
| `total_trackers` | INTEGER | Total checked |
| `seeders` | INTEGER | Max seeders observed |
| `leechers` | INTEGER | Max leechers observed |
| `seeder_leecher_ratio` | DECIMAL | Ratio at check time |
| `metadata_available` | BOOLEAN | Full .torrent info available |
| `warnings` | TEXT[] | Generated warnings |
| `recommendations` | TEXT[] | Generated recommendations |
| `score_breakdown` | JSONB | Per-factor score breakdown |

---

### `swarm_stats`
Swarm activity snapshots.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key |
| `info_hash` | TEXT | Torrent info hash |
| `checked_at` | TIMESTAMPTZ | Snapshot timestamp |
| `seeders` | INTEGER | Seeder count |
| `leechers` | INTEGER | Leecher count |
| `tracker_url` | TEXT | Source tracker (optional) |
| `peer_countries` | JSONB | `{ISO_CODE: count}` map |

---

### `wiki_articles`
Knowledge base articles in Markdown format.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key |
| `slug` | TEXT UNIQUE | URL-safe identifier |
| `title` | TEXT | Article title |
| `content` | TEXT | Markdown content |
| `category` | TEXT | `fundamentals`, `advanced`, `network`, `security` |
| `tags` | TEXT[] | Searchable tags |
| `excerpt` | TEXT | Short description |
| `read_time` | INTEGER | Estimated minutes to read |
| `search_vector` | TSVECTOR | Auto-generated FTS vector |

---

## Full-Text Search

Both `torrents` and `wiki_articles` use PostgreSQL `tsvector` for FTS:

```sql
-- Torrent FTS
SELECT * FROM torrents
WHERE search_vector @@ to_tsquery('english', 'ubuntu:*')
ORDER BY created_at DESC;

-- Wiki FTS
SELECT slug, title, excerpt FROM wiki_articles
WHERE search_vector @@ plainto_tsquery('english', 'DHT kademlia')
ORDER BY updated_at DESC;
```

## Row Level Security

- **SELECT**: Allowed for all (anon role)
- **INSERT/UPDATE/DELETE**: Service role key only

```sql
-- Example policy
CREATE POLICY "Allow public read" ON torrents
  FOR SELECT USING (true);

CREATE POLICY "Allow service write" ON torrents
  FOR ALL USING (auth.role() = 'service_role');
```
