-- ============================================================
-- Torrent Intelligence Platform — Initial Schema
-- Migration: 001_initial_schema.sql
-- ============================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";  -- for fuzzy search

-- ============================================================
-- TORRENTS TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS torrents (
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

    -- Full-text search vector
    search_vector   TSVECTOR GENERATED ALWAYS AS (
        to_tsvector('english', coalesce(name, '') || ' ' || coalesce(comment, ''))
    ) STORED
);

CREATE INDEX IF NOT EXISTS torrents_info_hash_idx ON torrents(info_hash);
CREATE INDEX IF NOT EXISTS torrents_name_idx ON torrents USING gin(name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS torrents_search_idx ON torrents USING gin(search_vector);
CREATE INDEX IF NOT EXISTS torrents_created_at_idx ON torrents(created_at DESC);
CREATE INDEX IF NOT EXISTS torrents_size_idx ON torrents(total_size DESC);

-- ============================================================
-- TRACKERS TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS trackers (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    url             TEXT UNIQUE NOT NULL,
    protocol        TEXT DEFAULT 'http',   -- http, udp, ws
    is_online       BOOLEAN DEFAULT FALSE,
    last_checked    TIMESTAMPTZ,
    latency_ms      INTEGER,
    uptime_pct      DECIMAL(5,2) DEFAULT 0.0,
    check_count     INTEGER DEFAULT 0,
    success_count   INTEGER DEFAULT 0,
    last_error      TEXT,
    tags            TEXT[] DEFAULT '{}',   -- 'public', 'private', etc.
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS trackers_url_idx ON trackers(url);
CREATE INDEX IF NOT EXISTS trackers_is_online_idx ON trackers(is_online);
CREATE INDEX IF NOT EXISTS trackers_uptime_idx ON trackers(uptime_pct DESC);

-- ============================================================
-- TRACKER HISTORY TABLE (time-series)
-- ============================================================
CREATE TABLE IF NOT EXISTS tracker_history (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tracker_id  UUID NOT NULL REFERENCES trackers(id) ON DELETE CASCADE,
    checked_at  TIMESTAMPTZ DEFAULT NOW(),
    is_online   BOOLEAN NOT NULL,
    latency_ms  INTEGER,
    seeders     INTEGER,
    leechers    INTEGER,
    info_hash   TEXT   -- optional: which torrent triggered this check
);

CREATE INDEX IF NOT EXISTS tracker_history_tracker_id_idx ON tracker_history(tracker_id, checked_at DESC);
CREATE INDEX IF NOT EXISTS tracker_history_checked_at_idx ON tracker_history(checked_at DESC);

-- ============================================================
-- TORRENT HEALTH TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS torrent_health (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    info_hash           TEXT NOT NULL,
    checked_at          TIMESTAMPTZ DEFAULT NOW(),
    health_score        INTEGER CHECK (health_score >= 0 AND health_score <= 100),
    confidence          INTEGER CHECK (confidence >= 0 AND confidence <= 100),
    active_trackers     INTEGER DEFAULT 0,
    total_trackers      INTEGER DEFAULT 0,
    seeders             INTEGER DEFAULT 0,
    leechers            INTEGER DEFAULT 0,
    seeder_leecher_ratio DECIMAL(10,4) DEFAULT 0.0,
    metadata_available  BOOLEAN DEFAULT FALSE,
    warnings            TEXT[] DEFAULT '{}',
    recommendations     TEXT[] DEFAULT '{}',
    score_breakdown     JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS torrent_health_info_hash_idx ON torrent_health(info_hash, checked_at DESC);
CREATE INDEX IF NOT EXISTS torrent_health_score_idx ON torrent_health(health_score DESC);

-- ============================================================
-- SWARM STATS TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS swarm_stats (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    info_hash       TEXT NOT NULL,
    checked_at      TIMESTAMPTZ DEFAULT NOW(),
    seeders         INTEGER DEFAULT 0,
    leechers        INTEGER DEFAULT 0,
    tracker_url     TEXT,
    peer_countries  JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS swarm_stats_info_hash_idx ON swarm_stats(info_hash, checked_at DESC);

-- ============================================================
-- WIKI ARTICLES TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS wiki_articles (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    slug        TEXT UNIQUE NOT NULL,
    title       TEXT NOT NULL,
    content     TEXT NOT NULL,  -- markdown
    category    TEXT NOT NULL,  -- 'fundamentals', 'advanced', 'network', 'security'
    tags        TEXT[] DEFAULT '{}',
    excerpt     TEXT,
    read_time   INTEGER DEFAULT 5,  -- minutes
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW(),

    search_vector TSVECTOR GENERATED ALWAYS AS (
        to_tsvector('english', coalesce(title, '') || ' ' || coalesce(content, '') || ' ' || coalesce(excerpt, ''))
    ) STORED
);

CREATE INDEX IF NOT EXISTS wiki_articles_slug_idx ON wiki_articles(slug);
CREATE INDEX IF NOT EXISTS wiki_articles_category_idx ON wiki_articles(category);
CREATE INDEX IF NOT EXISTS wiki_articles_search_idx ON wiki_articles USING gin(search_vector);

-- ============================================================
-- ROW LEVEL SECURITY
-- ============================================================

-- Enable RLS
ALTER TABLE torrents ENABLE ROW LEVEL SECURITY;
ALTER TABLE trackers ENABLE ROW LEVEL SECURITY;
ALTER TABLE tracker_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE torrent_health ENABLE ROW LEVEL SECURITY;
ALTER TABLE swarm_stats ENABLE ROW LEVEL SECURITY;
ALTER TABLE wiki_articles ENABLE ROW LEVEL SECURITY;

-- Public read policies (observatory is public data)
CREATE POLICY "Allow public read torrents" ON torrents FOR SELECT USING (true);
CREATE POLICY "Allow public read trackers" ON trackers FOR SELECT USING (true);
CREATE POLICY "Allow public read tracker_history" ON tracker_history FOR SELECT USING (true);
CREATE POLICY "Allow public read torrent_health" ON torrent_health FOR SELECT USING (true);
CREATE POLICY "Allow public read swarm_stats" ON swarm_stats FOR SELECT USING (true);
CREATE POLICY "Allow public read wiki_articles" ON wiki_articles FOR SELECT USING (true);

-- Service role write policies (backend only)
CREATE POLICY "Allow service write torrents" ON torrents FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Allow service write trackers" ON trackers FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Allow service write tracker_history" ON tracker_history FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Allow service write torrent_health" ON torrent_health FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Allow service write swarm_stats" ON swarm_stats FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Allow service write wiki_articles" ON wiki_articles FOR ALL USING (auth.role() = 'service_role');

-- ============================================================
-- UPDATED_AT TRIGGER FUNCTION
-- ============================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_torrents_updated_at BEFORE UPDATE ON torrents
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_trackers_updated_at BEFORE UPDATE ON trackers
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_wiki_articles_updated_at BEFORE UPDATE ON wiki_articles
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
