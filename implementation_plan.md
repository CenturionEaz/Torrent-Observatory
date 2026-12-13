# Torrent Intelligence Platform — Implementation Plan

## Overview

A full-stack torrent intelligence, analytics, metadata, and network observatory platform. The application inspects torrents, analyzes metadata, checks health, visualizes swarm activity, and educates users on BitTorrent concepts — using real networking and real calculations throughout.

**Goal**: Production-ready, deployable immediately, cleanly architected, minimal premium aesthetic.

---

## User Review Required

> [!IMPORTANT]
> **`libtorrent` on Windows**: The `libtorrent` Python binding (`python-libtorrent`) has no prebuilt Windows wheel for Python 3.12+. The backend will be deployed to **Render** (Linux), so this is fine for production. For local Windows dev, `torrentool` alone will handle .torrent parsing, and magnet DHT fetching will use a lightweight custom implementation via `aiohttp`. This is clearly documented.

> [!WARNING]
> **Mapbox GL JS requires a free API key**: I'll integrate Mapbox but use a placeholder token. The user must set `NEXT_PUBLIC_MAPBOX_TOKEN` in Vercel env vars. The world map degrades gracefully without it (falls back to a static SVG map).

> [!IMPORTANT]
> **Supabase credentials**: The provided anon/service keys appear identical — using the provided `eyJhbGci...` JWT as the anon public key for the frontend and the secret key (`sb_secret_YEK7...`) for the backend service role.

> [!CAUTION]
> **No DHT crawler**: Full DHT crawling requires significant infrastructure and may violate some ISP ToS. The "swarm visualization" will use tracker `announce` responses (real seeder/leecher counts from trackers) + IP geolocation of announce URLs, keeping it lightweight, honest, and deployable.

---

## Open Questions

> [!NOTE]
> No critical blockers — proceeding with assumptions documented above. Redis is listed as optional; for Render free tier, we'll skip Redis and use in-memory TTL caching via `cachetools` in Python. This keeps deployment to zero additional services.

---

## Architecture Overview

```
monorepo/
├── apps/
│   ├── web/          # Next.js 15 App Router + TypeScript + TailwindCSS
│   └── api/          # FastAPI + Python 3.12 + asyncio
├── packages/
│   ├── types/        # Shared TypeScript types
│   └── shared/       # Shared utilities
├── docs/             # All documentation
├── supabase/
│   └── migrations/   # SQL schema migrations
├── docker-compose.yml
├── vercel.json
├── render.yaml
└── README.md
```

---

## Database Schema (Supabase PostgreSQL)

### Tables

1. **`torrents`** — core torrent metadata index
   - `id`, `info_hash` (unique), `name`, `total_size`, `piece_count`, `piece_length`, `creation_date`, `created_by`, `comment`, `source`, `is_private`, `file_count`, `raw_files` (jsonb), `trackers` (text[]), `created_at`, `updated_at`
   - Full-text search index on `name`

2. **`trackers`** — tracker registry
   - `id`, `url` (unique), `last_checked`, `is_online`, `latency_ms`, `uptime_pct`, `check_count`, `success_count`, `last_error`

3. **`tracker_history`** — time-series uptime/latency
   - `id`, `tracker_id` (FK), `checked_at`, `is_online`, `latency_ms`, `seeders`, `leechers`

4. **`torrent_health`** — health snapshots
   - `id`, `info_hash`, `checked_at`, `health_score`, `confidence`, `active_trackers`, `total_trackers`, `seeders`, `leechers`, `warnings` (text[]), `recommendations` (text[])

5. **`swarm_stats`** — per-torrent swarm snapshots
   - `id`, `info_hash`, `checked_at`, `seeders`, `leechers`, `tracker_url`, `peer_countries` (jsonb)

6. **`wiki_articles`** — knowledge wiki
   - `id`, `slug` (unique), `title`, `content` (markdown), `category`, `tags` (text[]), `created_at`, `updated_at`
   - Full-text search on `title || content`

---

## Proposed Changes

---

### Monorepo Root

#### [NEW] [package.json](file:///c:/Users/praty/OneDrive/Desktop/Projects/Torrent/package.json)
Turborepo workspace config with `web` and `api` apps.

#### [NEW] [docker-compose.yml](file:///c:/Users/praty/OneDrive/Desktop/Projects/Torrent/docker-compose.yml)
Runs `api` (FastAPI on port 8000) and `web` (Next.js on port 3000) locally.

#### [NEW] [vercel.json](file:///c:/Users/praty/OneDrive/Desktop/Projects/Torrent/vercel.json)
Vercel deployment config pointing to `apps/web`.

#### [NEW] [render.yaml](file:///c:/Users/praty/OneDrive/Desktop/Projects/Torrent/render.yaml)
Render deployment config for FastAPI backend.

#### [NEW] [README.md](file:///c:/Users/praty/OneDrive/Desktop/Projects/Torrent/README.md)
Full professional README with setup, deployment, architecture, and legal disclaimer.

---

### Backend — `apps/api/`

**FastAPI async application. Python 3.12. Deployed to Render.**

#### Core Files

- `main.py` — FastAPI app factory, CORS, lifespan, routers mount
- `config.py` — Pydantic settings, env var loading
- `database.py` — Supabase async client wrapper
- `requirements.txt` — all Python deps

#### Services (modular)

- `services/torrent_parser.py` — parse `.torrent` files (torrentool) + magnet link parsing
- `services/tracker_checker.py` — async HTTP/UDP tracker announces, latency measurement
- `services/health_scorer.py` — custom health scoring algorithm
- `services/swarm_analyzer.py` — tracker-based swarm analysis + GeoIP
- `services/search_service.py` — PostgreSQL FTS wrapper
- `services/wiki_service.py` — wiki CRUD via Supabase

#### Routers

- `routers/metadata.py` — `POST /api/metadata/magnet`, `POST /api/metadata/file`
- `routers/trackers.py` — `GET /api/trackers`, `GET /api/trackers/{id}/history`
- `routers/health.py` — `POST /api/health/check`
- `routers/swarm.py` — `GET /api/swarm/{hash}`, WebSocket `/ws/swarm/{hash}`
- `routers/search.py` — `GET /api/search`
- `routers/wiki.py` — `GET /api/wiki`, `GET /api/wiki/{slug}`

#### Workers

- `workers/tracker_refresh.py` — APScheduler: refresh all known trackers every 5 min
- `workers/health_refresh.py` — APScheduler: re-check recently active hashes every 15 min

#### [NEW] Key Files

`requirements.txt`:
```
fastapi==0.115.0
uvicorn[standard]==0.30.6
pydantic==2.8.2
pydantic-settings==2.4.0
aiohttp==3.10.5
torrentool==1.2.0
supabase==2.7.4
apscheduler==3.10.4
cachetools==5.5.0
geoip2==4.8.0
python-multipart==0.0.12
websockets==13.1
httpx==0.27.2
bencodepy==0.9.5
```

---

### Health Scoring Algorithm

Score = weighted sum (0–100):

| Factor | Weight | Source |
|--------|--------|--------|
| Seeder count | 30% | Tracker announces |
| Seeder/Leecher ratio | 15% | Tracker announces |
| Active tracker count | 20% | Ping results |
| Tracker response rate | 15% | Latency < 2s |
| Metadata availability | 10% | torrentool parse |
| Torrent age (freshness) | 10% | creation_date field |

Confidence score based on how many trackers responded.

---

### Frontend — `apps/web/`

**Next.js 15 App Router. TypeScript. TailwindCSS + shadcn/ui. Deployed to Vercel.**

#### Pages

| Route | Component | Feature |
|-------|-----------|---------|
| `/` | `app/page.tsx` | Landing — hero, feature cards, recent activity |
| `/explorer` | `app/explorer/page.tsx` | Torrent Metadata Explorer |
| `/trackers` | `app/trackers/page.tsx` | Tracker Statistics Dashboard |
| `/health` | `app/health/page.tsx` | Torrent Health Checker |
| `/search` | `app/search/page.tsx` | Search Engine |
| `/swarm/[hash]` | `app/swarm/[hash]/page.tsx` | Swarm Visualization |
| `/wiki` | `app/wiki/page.tsx` | Wiki index |
| `/wiki/[slug]` | `app/wiki/[slug]/page.tsx` | Wiki article |

#### Key Components

- `components/layout/` — Sidebar, Navbar, ThemeProvider
- `components/explorer/` — MagnetInput, FileTree, MetadataCard, TrackerList
- `components/trackers/` — TrackerTable, UptimeChart, LatencyChart
- `components/health/` — HealthGauge, ScoreBreakdown, WarningList
- `components/swarm/` — SwarmMap, PeerCountChart, ActivityGraph
- `components/search/` — SearchBar, FilterPanel, ResultCard
- `components/wiki/` — ArticleReader, WikiSearch, ArticleNav
- `components/ui/` — shadcn/ui components

#### Design System

- Color: HSL-based dark slate (`#0a0a0f` bg, `#12121a` card, `#6366f1` primary accent)
- Typography: Inter (body) + JetBrains Mono (code/hashes)
- Animations: Framer Motion — subtle fade/slide, no bouncy overanimation
- Charts: Recharts (simpler than raw D3 for React integration; D3 used for custom map)
- Maps: Mapbox GL JS (with SVG fallback)

---

### Documentation — `docs/`

#### [NEW] `docs/setup.md` — Local dev setup
#### [NEW] `docs/deployment.md` — Vercel + Render + Supabase deploy
#### [NEW] `docs/architecture.md` — System diagram + component explanation
#### [NEW] `docs/database.md` — Full schema documentation
#### [NEW] `docs/api.md` — All API endpoints with request/response examples
#### [NEW] `docs/swarm-system.md` — Swarm visualization design
#### [NEW] `docs/tracker-system.md` — Tracker analytics design
#### [NEW] `docs/health-system.md` — Health scoring algorithm

---

### Supabase — `supabase/`

#### [NEW] `supabase/migrations/001_initial_schema.sql`
All table definitions, indexes, RLS policies, FTS configuration.

#### [NEW] `supabase/seed.sql`
Seed wiki articles (20+ articles on BitTorrent concepts).
Seed default tracker list (20+ well-known public trackers).

---

### Tests

#### Backend: `apps/api/tests/`
- `test_metadata.py` — magnet parsing, torrent file parsing
- `test_tracker.py` — tracker checker async tests
- `test_health.py` — health scoring unit tests
- `test_search.py` — search service tests

#### Frontend: `apps/web/src/__tests__/`
- `explorer.test.tsx` — metadata display components
- `health.test.tsx` — health gauge component
- `search.test.tsx` — search bar and filter

---

## Verification Plan

### Automated Tests
```bash
# Backend
cd apps/api && pytest tests/ -v

# Frontend
cd apps/web && npx vitest run
```

### Manual Verification
1. Paste magnet link → verify file tree appears, metadata cards populate
2. Upload `.torrent` file → verify all metadata fields parsed
3. Tracker dashboard loads → verify real latency/uptime data
4. Health check → verify score breakdown with real tracker responses
5. Search "ubuntu" → results appear from seeded data
6. Wiki `/wiki/dht` → article renders with markdown

---

## Execution Order

1. **Monorepo scaffold** — root package.json, turbo.json
2. **Supabase schema** — migrations SQL, seed data
3. **Backend foundation** — FastAPI app, config, Supabase client
4. **Backend services** — torrent_parser, tracker_checker, health_scorer
5. **Backend routers** — all 6 routers with full implementation
6. **Background workers** — APScheduler tasks
7. **Frontend scaffold** — Next.js 15 app, TailwindCSS, shadcn/ui setup
8. **Design system** — globals.css, theme tokens
9. **Core components** — layout, shared UI
10. **Feature pages** — Explorer, Trackers, Health, Search, Swarm, Wiki
11. **Documentation** — all 8 docs files
12. **Deployment configs** — vercel.json, render.yaml, Dockerfiles
13. **Tests** — pytest + vitest
14. **README** — complete professional README
