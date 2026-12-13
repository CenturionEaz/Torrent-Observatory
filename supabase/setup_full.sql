-- ============================================================
-- Torrent Intelligence Platform — FULL SETUP SQL
-- Paste this ENTIRE file into the Supabase SQL Editor and run it.
-- Dashboard: https://supabase.com/dashboard/project/hhwljqwvdcjgjbquljye/sql/new
-- ============================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ============================================================
-- DROP EXISTING TABLES (safe re-run)
-- ============================================================
DROP TABLE IF EXISTS tracker_history  CASCADE;
DROP TABLE IF EXISTS swarm_stats      CASCADE;
DROP TABLE IF EXISTS torrent_health   CASCADE;
DROP TABLE IF EXISTS wiki_articles    CASCADE;
DROP TABLE IF EXISTS trackers         CASCADE;
DROP TABLE IF EXISTS torrents         CASCADE;

-- ============================================================
-- TORRENTS TABLE
-- ============================================================
CREATE TABLE torrents (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    info_hash       TEXT UNIQUE NOT NULL,
    name            TEXT NOT NULL,
    total_size      BIGINT DEFAULT 0,
    piece_count     INTEGER DEFAULT 0,
    piece_length    INTEGER DEFAULT 0,
    creation_date   TIMESTAMPTZ,
    created_by      TEXT,
    comment         TEXT,
    source          TEXT,
    is_private      BOOLEAN DEFAULT FALSE,
    file_count      INTEGER DEFAULT 0,
    raw_files       JSONB DEFAULT '[]'::jsonb,
    trackers        TEXT[] DEFAULT '{}',
    magnet_link     TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    search_vector   TSVECTOR GENERATED ALWAYS AS (
        to_tsvector('english', coalesce(name, '') || ' ' || coalesce(comment, ''))
    ) STORED
);

CREATE INDEX torrents_info_hash_idx   ON torrents(info_hash);
CREATE INDEX torrents_name_idx        ON torrents USING gin(name gin_trgm_ops);
CREATE INDEX torrents_search_idx      ON torrents USING gin(search_vector);
CREATE INDEX torrents_created_at_idx  ON torrents(created_at DESC);
CREATE INDEX torrents_size_idx        ON torrents(total_size DESC);

-- ============================================================
-- TRACKERS TABLE
-- ============================================================
CREATE TABLE trackers (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    url             TEXT UNIQUE NOT NULL,
    protocol        TEXT DEFAULT 'http',
    is_online       BOOLEAN DEFAULT FALSE,
    last_checked    TIMESTAMPTZ,
    latency_ms      INTEGER,
    uptime_pct      DECIMAL(5,2) DEFAULT 0.0,
    check_count     INTEGER DEFAULT 0,
    success_count   INTEGER DEFAULT 0,
    last_error      TEXT,
    tags            TEXT[] DEFAULT '{}',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX trackers_url_idx      ON trackers(url);
CREATE INDEX trackers_is_online_idx ON trackers(is_online);
CREATE INDEX trackers_uptime_idx   ON trackers(uptime_pct DESC);

-- ============================================================
-- TRACKER HISTORY TABLE
-- ============================================================
CREATE TABLE tracker_history (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tracker_id  UUID NOT NULL REFERENCES trackers(id) ON DELETE CASCADE,
    checked_at  TIMESTAMPTZ DEFAULT NOW(),
    is_online   BOOLEAN NOT NULL,
    latency_ms  INTEGER,
    seeders     INTEGER,
    leechers    INTEGER,
    info_hash   TEXT
);

CREATE INDEX tracker_history_tracker_id_idx ON tracker_history(tracker_id, checked_at DESC);
CREATE INDEX tracker_history_checked_at_idx ON tracker_history(checked_at DESC);

-- ============================================================
-- TORRENT HEALTH TABLE
-- ============================================================
CREATE TABLE torrent_health (
    id                   UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    info_hash            TEXT NOT NULL,
    checked_at           TIMESTAMPTZ DEFAULT NOW(),
    health_score         INTEGER CHECK (health_score >= 0 AND health_score <= 100),
    confidence           INTEGER CHECK (confidence >= 0 AND confidence <= 100),
    active_trackers      INTEGER DEFAULT 0,
    total_trackers       INTEGER DEFAULT 0,
    seeders              INTEGER DEFAULT 0,
    leechers             INTEGER DEFAULT 0,
    seeder_leecher_ratio DECIMAL(10,4) DEFAULT 0.0,
    metadata_available   BOOLEAN DEFAULT FALSE,
    warnings             TEXT[] DEFAULT '{}',
    recommendations      TEXT[] DEFAULT '{}',
    score_breakdown      JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX torrent_health_info_hash_idx ON torrent_health(info_hash, checked_at DESC);
CREATE INDEX torrent_health_score_idx     ON torrent_health(health_score DESC);

-- ============================================================
-- SWARM STATS TABLE
-- ============================================================
CREATE TABLE swarm_stats (
    id             UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    info_hash      TEXT NOT NULL,
    checked_at     TIMESTAMPTZ DEFAULT NOW(),
    seeders        INTEGER DEFAULT 0,
    leechers       INTEGER DEFAULT 0,
    tracker_url    TEXT,
    peer_countries JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX swarm_stats_info_hash_idx ON swarm_stats(info_hash, checked_at DESC);

-- ============================================================
-- WIKI ARTICLES TABLE
-- ============================================================
CREATE TABLE wiki_articles (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    slug          TEXT UNIQUE NOT NULL,
    title         TEXT NOT NULL,
    content       TEXT NOT NULL,
    category      TEXT NOT NULL,
    tags          TEXT[] DEFAULT '{}',
    excerpt       TEXT,
    read_time     INTEGER DEFAULT 5,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ DEFAULT NOW(),
    search_vector TSVECTOR GENERATED ALWAYS AS (
        to_tsvector('english', coalesce(title, '') || ' ' || coalesce(content, '') || ' ' || coalesce(excerpt, ''))
    ) STORED
);

CREATE INDEX wiki_articles_slug_idx     ON wiki_articles(slug);
CREATE INDEX wiki_articles_category_idx ON wiki_articles(category);
CREATE INDEX wiki_articles_search_idx   ON wiki_articles USING gin(search_vector);

-- ============================================================
-- ROW LEVEL SECURITY — Dev-friendly (allow all operations)
-- For production, restrict writes to service_role only.
-- ============================================================
ALTER TABLE torrents       ENABLE ROW LEVEL SECURITY;
ALTER TABLE trackers       ENABLE ROW LEVEL SECURITY;
ALTER TABLE tracker_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE torrent_health  ENABLE ROW LEVEL SECURITY;
ALTER TABLE swarm_stats     ENABLE ROW LEVEL SECURITY;
ALTER TABLE wiki_articles   ENABLE ROW LEVEL SECURITY;

-- Allow ALL operations for anon and authenticated roles (development)
CREATE POLICY "allow_all_torrents"        ON torrents        FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "allow_all_trackers"        ON trackers        FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "allow_all_tracker_history" ON tracker_history FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "allow_all_torrent_health"  ON torrent_health  FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "allow_all_swarm_stats"     ON swarm_stats     FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "allow_all_wiki_articles"   ON wiki_articles   FOR ALL USING (true) WITH CHECK (true);

-- ============================================================
-- UPDATED_AT TRIGGER
-- ============================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_torrents_updated_at     BEFORE UPDATE ON torrents      FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_trackers_updated_at     BEFORE UPDATE ON trackers      FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_wiki_articles_updated_at BEFORE UPDATE ON wiki_articles FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================================
-- SEED: PUBLIC TRACKERS
-- ============================================================
INSERT INTO trackers (url, protocol, tags) VALUES
('udp://tracker.opentrackr.org:1337/announce',       'udp',  ARRAY['public']),
('udp://open.tracker.cl:1337/announce',              'udp',  ARRAY['public']),
('udp://tracker.openbittorrent.com:6969/announce',   'udp',  ARRAY['public']),
('udp://opentracker.i2p.rocks:6969/announce',        'udp',  ARRAY['public']),
('udp://tracker.torrent.eu.org:451/announce',        'udp',  ARRAY['public']),
('udp://open.stealth.si:80/announce',                'udp',  ARRAY['public']),
('udp://exodus.desync.com:6969/announce',            'udp',  ARRAY['public']),
('udp://tracker.tiny-vps.com:6969/announce',         'udp',  ARRAY['public']),
('udp://tracker.moeking.me:6969/announce',           'udp',  ARRAY['public']),
('udp://retracker.lanta-net.ru:2710/announce',       'udp',  ARRAY['public']),
('https://tracker.gbitt.info/announce',              'http', ARRAY['public']),
('https://tracker.tamersunion.org/announce',         'http', ARRAY['public']),
('https://tr.burnbit.com/announce',                  'http', ARRAY['public']),
('https://tracker.foreverpirates.co/announce',       'http', ARRAY['public']),
('http://tracker.openbittorrent.com:80/announce',    'http', ARRAY['public']),
('http://tracker.opentrackr.org:1337/announce',      'http', ARRAY['public']),
('udp://tracker.coppersurfer.tk:6969/announce',      'udp',  ARRAY['public']),
('udp://tracker.leechers-paradise.org:6969/announce','udp',  ARRAY['public']),
('udp://9.rarbg.to:2720/announce',                   'udp',  ARRAY['public']),
('udp://p4p.arenabg.com:1337/announce',              'udp',  ARRAY['public'])
ON CONFLICT (url) DO NOTHING;

-- ============================================================
-- SEED: WIKI ARTICLES
-- ============================================================
INSERT INTO wiki_articles (slug, title, content, category, tags, excerpt, read_time) VALUES

('what-is-a-torrent', 'What Is a Torrent?',
'# What Is a Torrent?

A **torrent** is not a file itself — it is a small metadata descriptor that tells a BitTorrent client *where* to find a file and *how* to verify it.

## The Torrent File

A `.torrent` file is encoded using **Bencode** (Binary Encoding), a simple serialization format. It contains:

- **announce** — The primary tracker URL
- **info** — A dictionary containing:
  - `name` — The suggested filename or directory name
  - `piece length` — Size of each piece in bytes (typically 256 KB to 4 MB)
  - `pieces` — SHA-1 hashes of every piece, concatenated
  - `length` — Total file size (for single-file torrents)
  - `files` — List of files with paths and sizes (for multi-file torrents)

## The Info Hash

The **info hash** is the SHA-1 (or SHA-256 for BitTorrent v2) hash of the `info` dictionary. It uniquely identifies a torrent.

## BitTorrent v1 vs v2

BitTorrent v2 (BEP 52) uses **SHA-256** instead of SHA-1 and introduces **per-file Merkle trees** for better deduplication and security.',
'fundamentals', ARRAY['torrent','metadata','bittorrent','basics'],
'A torrent is a small metadata descriptor that tells BitTorrent clients where to find files and how to verify them using piece hashes and info hashes.', 7),

('dht-explained', 'DHT — Distributed Hash Table',
'# DHT — Distributed Hash Table

**DHT (Distributed Hash Table)** is a decentralized peer discovery system that allows finding peers without a central tracker.

## Kademlia

BitTorrent''s DHT implementation is based on **Kademlia**:

- Every node has a 160-bit **Node ID**
- Nodes are arranged in a virtual space by XOR distance
- Each node maintains a **routing table** of other nodes
- Lookups converge in **O(log n)** steps

## How Peer Discovery Works

1. **Bootstrap**: Client contacts known bootstrap nodes
2. **Find nodes**: Iterative lookups find nodes close to the info hash
3. **Get peers**: Nodes store peer lists (`get_peers` RPC)
4. **Announce**: Client announces itself (`announce_peer` RPC)

## DHT vs. Trackers

| Feature | DHT | Tracker |
|---------|-----|---------|
| Centralization | None | Single point of failure |
| Speed | Slower (multi-hop) | Fast (direct) |
| Privacy | Better | Tracker sees your IP |
| Availability | Very high | Depends on uptime |',
'network', ARRAY['dht','kademlia','peer-discovery','decentralized'],
'DHT is a decentralized peer discovery system that allows BitTorrent to find peers without central trackers, using the Kademlia algorithm.', 10),

('magnet-links', 'Magnet Links Explained',
'# Magnet Links Explained

A **magnet link** is a URI scheme that encodes enough information to identify and locate a torrent without a `.torrent` file.

## Anatomy of a Magnet Link

```
magnet:?xt=urn:btih:INFOHASH&dn=DISPLAYNAME&tr=TRACKER1&tr=TRACKER2
```

### Parameters

| Parameter | Name | Description |
|-----------|------|-------------|
| `xt` | Exact Topic | The info hash in `urn:btih:` format |
| `dn` | Display Name | Human-readable name |
| `tr` | Tracker | Tracker announce URL (multiple allowed) |
| `xl` | Exact Length | Total size in bytes |

## Info Hash Formats

- **Hex**: 40 hexadecimal characters
- **Base32**: 32 characters using A-Z and 2-7

## Metadata Exchange (BEP 9)

When you open a magnet link, your client must:

1. Connect to peers (via trackers in `tr=` or via DHT)
2. Use the **ut_metadata** extension (BEP 9) to request the info dictionary
3. Peers send the metadata in chunks
4. The client reassembles and verifies it against the info hash',
'fundamentals', ARRAY['magnet','uri','infohash','metadata'],
'Magnet links encode a torrent''s info hash and tracker URLs in a URI, enabling peer discovery without a .torrent file.', 8),

('trackers-explained', 'How BitTorrent Trackers Work',
'# How BitTorrent Trackers Work

A **tracker** is a server that helps BitTorrent clients find each other. It maintains a database of which peers are currently downloading or seeding a given torrent.

## The Announce Protocol

Clients communicate with HTTP trackers using GET requests:

```
GET /announce?info_hash=HASH&peer_id=ID&port=PORT&uploaded=X&downloaded=Y&left=Z&event=started
```

### Tracker Response

```json
{
  "interval": 1800,
  "peers": [...],
  "complete": 42,
  "incomplete": 7
}
```

## UDP Trackers (BEP 15)

1. **Connect**: Client sends connect request
2. **Connection ID**: Tracker responds with 64-bit connection ID
3. **Announce**: Client sends announce with connection ID
4. **Response**: Tracker responds with peer list

## Scrape Requests

The **scrape** endpoint allows querying statistics without announcing:

```
GET /scrape?info_hash=HASH
```

Returns `complete` (seeders), `incomplete` (leechers), `downloaded` (total completions).',
'network', ARRAY['tracker','announce','udp','scrape','protocol'],
'Trackers are servers that help BitTorrent clients discover peers using HTTP or UDP announce protocols, returning peer lists and swarm statistics.', 9),

('seeder-leecher-ratio', 'Understanding Seeder/Leecher Ratios',
'# Understanding Seeder/Leecher Ratios

The **seeder/leecher ratio** is one of the most important health indicators for a torrent.

## Definitions

- **Seeder**: A peer that has the complete file and is uploading
- **Leecher**: A peer that is actively downloading
- **Ratio**: `seeders / leechers`

## Interpreting the Ratio

| Ratio | Interpretation |
|-------|---------------|
| > 5.0 | Excellent — very healthy swarm |
| 1.0 – 5.0 | Good — reliable downloads |
| 0.5 – 1.0 | Fair — may be slow |
| 0.1 – 0.5 | Poor — risk of stalled downloads |
| < 0.1 | Critical — torrent may be dying |
| 0 seeders | Dead — impossible to complete |

## Why Ratio Matters

BitTorrent depends on peers uploading to each other. With no seeders, download may be impossible even with many leechers.',
'fundamentals', ARRAY['seeders','leechers','ratio','health','swarm'],
'The seeder/leecher ratio indicates torrent health — higher ratios mean faster downloads and longer torrent longevity.', 6),

('piece-hashing', 'Piece Hashing and Data Integrity',
'# Piece Hashing and Data Integrity

BitTorrent uses **SHA-1 piece hashing** to verify data integrity without trusting any single peer.

## How Pieces Work

A torrent is divided into fixed-size **pieces** (typically 256 KB to 4 MB). The torrent metadata contains the SHA-1 hash of every piece.

## Verification Process

1. Download a complete piece from peers
2. Calculate SHA-1 of the received data
3. Compare with the hash in torrent metadata
4. If matched: write to disk ✓
5. If failed: discard and re-request ✗

## BitTorrent v2 and Merkle Trees

BitTorrent v2 replaces flat SHA-1 hashing with **SHA-256 Merkle trees**:

- Each **block** (16 KB) has a SHA-256 hash
- Hashes are combined into a Merkle tree
- Only the **root hash** is stored in the info dictionary
- Individual block hashes can be fetched from peers',
'fundamentals', ARRAY['pieces','sha1','hashing','integrity','verification'],
'BitTorrent verifies every downloaded piece with SHA-1 hashing, ensuring data integrity without trusting any single peer.', 8),

('torrent-health-scoring', 'How Torrent Health Is Calculated',
'# How Torrent Health Is Calculated

Torrent health is a composite score estimating the probability of successfully completing a download.

## Scoring Factors

| Factor | Weight | Description |
|--------|--------|-------------|
| Seeder count | 30% | More seeders = healthier |
| Seeder/Leecher ratio | 15% | Balance of supply vs demand |
| Active tracker count | 20% | More working trackers = safer |
| Tracker response rate | 15% | % of trackers responding < 2s |
| Metadata availability | 10% | Can we parse complete metadata |
| Torrent freshness | 10% | Recently seeded within 6 months |

## Health Categories

| Score | Category |
|-------|----------|
| 80–100 | Excellent |
| 60–79 | Good |
| 40–59 | Fair |
| 20–39 | Poor |
| 0–19 | Dead |',
'advanced', ARRAY['health','scoring','algorithm','seeders','trackers'],
'Our health scoring algorithm combines seeder count, tracker availability, metadata status, and torrent age into a single 0-100 score.', 8),

('private-trackers', 'Private Trackers and Ratio Systems',
'# Private Trackers and Ratio Systems

**Private trackers** are invite-only torrent communities with strict rules and seeding requirements.

## How Private Trackers Differ

| Feature | Public Trackers | Private Trackers |
|---------|----------------|-----------------|
| Access | Open | Invite-only |
| Ratio | None enforced | Typically > 1.0 |
| Content quality | Variable | Curated |
| Speed | Variable | Usually fast |

## The Passkey System

Private trackers embed a unique **passkey** in each user''s announce URL:

```
https://tracker.example.org/PASSKEY123/announce
```

## Ratio Requirements

Most private trackers require a **ratio** of at least 1.0:

```
ratio = bytes_uploaded / bytes_downloaded
```

Users with low ratios face download restrictions or account suspension.',
'advanced', ARRAY['private-trackers','ratio','passkey','seeding'],
'Private trackers are invite-only communities with ratio requirements that result in healthier swarms and better maintained content.', 9),

('peer-exchange', 'Peer Exchange (PEX)',
'# Peer Exchange (PEX)

**Peer Exchange (PEX)** is a decentralized method for discovering peers, supplementing DHT and tracker-based discovery.

## How PEX Works

1. Peer A connects to Peer B via tracker
2. Peer B sends Peer A a list of other peers (`ut_pex` extension)
3. Peer A connects to those new peers
4. Those new peers share their lists, and so on

## PEX vs DHT vs Trackers

| Method | Speed | Privacy | Decentralized |
|--------|-------|---------|---------------|
| Tracker | Fast | Poor | No |
| DHT | Medium | Better | Yes |
| PEX | Fast (once connected) | Moderate | Yes |

## Private Tracker Restriction

Private torrent clients **disable PEX** because peers might share info with public swarms. This is enforced by the `private=1` flag.',
'network', ARRAY['pex','peer-exchange','peer-discovery','protocol'],
'Peer Exchange (PEX) allows connected BitTorrent peers to share peer lists with each other, supplementing tracker and DHT discovery.', 7),

('torrent-encryption', 'Protocol Encryption in BitTorrent',
'# Protocol Encryption in BitTorrent

BitTorrent supports **Protocol Encryption (PE)**, also called **Message Stream Encryption (MSE)**, to obfuscate traffic from ISP throttling.

## How MSE Works (BEP 8)

1. **Initiator** sends a 768-byte DH public key
2. **Receiver** responds with its own DH public key
3. Both calculate the same shared secret
4. **RC4** stream cipher encrypts subsequent traffic
5. The BitTorrent handshake follows inside the encrypted tunnel

## Encryption Levels

| Mode | Description |
|------|-------------|
| Disabled | No encryption |
| Enabled | Encryption preferred, plaintext allowed |
| Forced | Encryption required |

## Limitations

MSE/PE does **not** provide:
- True anonymity (peers still see your IP)
- Protection from legal requests
- Security against MITM attacks (no authentication)',
'security', ARRAY['encryption','mse','privacy','isp','protocol'],
'BitTorrent Protocol Encryption (MSE) obfuscates traffic from ISP throttling using RC4 encryption after a Diffie-Hellman key exchange.', 8)

ON CONFLICT (slug) DO UPDATE SET
    title    = EXCLUDED.title,
    content  = EXCLUDED.content,
    category = EXCLUDED.category,
    tags     = EXCLUDED.tags,
    excerpt  = EXCLUDED.excerpt,
    read_time = EXCLUDED.read_time;

-- Verify
SELECT 'trackers' as table_name, COUNT(*) as rows FROM trackers
UNION ALL SELECT 'wiki_articles', COUNT(*) FROM wiki_articles
UNION ALL SELECT 'torrents', COUNT(*) FROM torrents;
