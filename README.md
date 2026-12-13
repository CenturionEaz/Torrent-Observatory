# 🔭 Torrent Observatory

> A production-ready torrent intelligence, analytics, metadata, and network observatory platform.

**Torrent Observatory** helps you inspect torrents, analyze metadata, check swarm health, monitor tracker reliability, and learn BitTorrent concepts — using **real networking data** with no fake dashboards.

---

## ⚠️ Legal Notice

This platform is a **metadata observatory and analytics tool**. It:

- ✅ Parses torrent metadata (names, file trees, trackers, hashes)
- ✅ Queries public tracker announce/scrape endpoints
- ✅ Calculates health scores from real swarm data
- ✅ Provides educational content about BitTorrent protocols
- ❌ Does NOT host torrent files or copyrighted content
- ❌ Does NOT facilitate copyright infringement
- ❌ Does NOT store downloadable media files
- ❌ Does NOT act as a torrent client

Use responsibly and in accordance with local laws.

---

## ✨ Features

### 🔍 Metadata Explorer
Paste a magnet link or upload a `.torrent` file. Extracts:
- Info hash, name, total size, piece count
- Expandable file tree with icons and sizes
- Embedded tracker list
- Creation date, comment, created-by

### 💚 Health Checker
Real health scoring using live tracker announces:
- Seeder/leecher counts from real tracker scrapes
- Weighted score: seeders, ratio, tracker availability, freshness
- Warnings and recommendations
- Confidence percentage based on data quality

### 📡 Tracker Dashboard
Real-time monitoring for 20+ public trackers:
- Online/offline status with uptime percentage
- Latency measurements
- Historical trend charts
- On-demand URL checking

### 🔎 Metadata Search
Full-text search over the indexed torrent metadata:
- PostgreSQL FTS with prefix matching
- Sort by relevance, size, or date
- Links to Inspector and Health Checker

### 🌍 Swarm Visualization
Lightweight swarm analysis:
- Real peer counts from tracker scrapes
- Geographic distribution (with MaxMind GeoLite2)
- Historical swarm activity charts
- Per-tracker breakdown

### 📚 Knowledge Wiki
11+ in-depth articles on BitTorrent internals:
- DHT, trackers, magnet links, piece hashing
- NAT traversal, PEX, protocol encryption
- Private trackers, ratio systems, health scoring

---

## 🏗️ Architecture

```
torrent-observatory/
├── apps/
│   ├── web/          # Next.js 15 · TypeScript · TailwindCSS
│   └── api/          # FastAPI · Python 3.12 · asyncio
├── supabase/
│   ├── migrations/   # PostgreSQL schema
│   └── seed.sql      # Trackers + wiki articles
├── docs/             # Documentation
├── vercel.json       # Frontend deployment
├── render.yaml       # Backend deployment
└── docker-compose.yml
```

### Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15 App Router, TypeScript, TailwindCSS |
| UI Components | Custom design system + Radix UI primitives |
| State Management | TanStack Query |
| Charts | Recharts |
| Backend | FastAPI, Python 3.12, asyncio |
| Torrent Parsing | torrentool + bencodepy |
| Tracker Protocol | aiohttp (HTTP/HTTPS), UDP sockets (UDP) |
| Database | Supabase PostgreSQL |
| Search | PostgreSQL Full-Text Search (tsvector) |
| Background Jobs | APScheduler |
| Geolocation | MaxMind GeoLite2 (optional) |
| Frontend Deploy | Vercel |
| Backend Deploy | Render |

---

## 🚀 Quick Start

### Prerequisites
- Node.js 20+
- Python 3.12+
- Supabase account

### 1. Install Dependencies

```bash
git clone https://github.com/youruser/torrent-observatory.git
cd torrent-observatory

npm install             # Root + Turborepo
cd apps/web && npm install && cd ../..
cd apps/api && pip install -r requirements.txt && cd ../..
```

### 2. Configure Environment

```bash
cp .env.example apps/api/.env
cp .env.example apps/web/.env.local
# Edit both files with your Supabase credentials
```

### 3. Setup Database

In your [Supabase SQL Editor](https://supabase.com/dashboard/project/hhwljqwvdcjgjbquljye/sql):

```sql
-- Run in order:
-- 1. supabase/migrations/001_initial_schema.sql
-- 2. supabase/seed.sql
```

### 4. Run

```bash
# Start both servers
npm run dev

# Frontend: http://localhost:3000
# Backend:  http://localhost:8000
# API Docs: http://localhost:8000/docs
```

---

## 📦 Deployment

### Frontend → Vercel
1. Connect GitHub repo to Vercel
2. Set Root Directory: `apps/web`
3. Add environment variables (see `.env.example`)
4. Deploy

### Backend → Render
1. Connect GitHub repo to Render
2. Use `render.yaml` for one-click setup
3. Add environment secrets
4. Deploy

### Database → Supabase
Already configured for Supabase project `hhwljqwvdcjgjbquljye`.

See [`docs/deployment.md`](docs/deployment.md) for full instructions.

---

## 🗃️ Database Schema

| Table | Purpose |
|-------|---------|
| `torrents` | Parsed torrent metadata index |
| `trackers` | Tracker registry with health stats |
| `tracker_history` | Time-series uptime/latency |
| `torrent_health` | Health score snapshots |
| `swarm_stats` | Swarm activity snapshots |
| `wiki_articles` | Knowledge wiki content |

See [`docs/database.md`](docs/database.md) for full schema.

---

## 📡 API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/metadata/magnet` | Parse magnet link |
| POST | `/api/metadata/file` | Upload .torrent file |
| GET | `/api/metadata/{hash}` | Get stored metadata |
| GET | `/api/trackers` | List all trackers |
| POST | `/api/trackers/check` | Check tracker URL |
| GET | `/api/trackers/{id}/history` | Tracker history |
| POST | `/api/health/check` | Calculate health score |
| GET | `/api/health/{hash}` | Get stored health |
| GET | `/api/swarm/{hash}` | Swarm analysis |
| WS | `/ws/swarm/{hash}` | Live swarm updates |
| GET | `/api/search` | Search metadata |
| GET | `/api/wiki` | List wiki articles |
| GET | `/api/wiki/{slug}` | Get wiki article |

Full docs at `/docs` (Swagger UI).

---

## 🧪 Testing

```bash
# Backend tests
cd apps/api
pytest tests/ -v

# Frontend tests
cd apps/web
npm run test
```

---

## 📚 Documentation

| Document | Description |
|----------|-------------|
| [`docs/setup.md`](docs/setup.md) | Local development guide |
| [`docs/deployment.md`](docs/deployment.md) | Production deployment |
| [`docs/api.md`](docs/api.md) | API reference |
| [`docs/health-system.md`](docs/health-system.md) | Health scoring algorithm |

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Commit changes (`git commit -m 'Add my feature'`)
4. Push to branch (`git push origin feature/my-feature`)
5. Open a Pull Request

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 🔑 Environment Variables

See [`.env.example`](.env.example) for all required variables.

Key variables:

```env
# Backend
SUPABASE_URL=https://hhwljqwvdcjgjbquljye.supabase.co
SUPABASE_ANON_KEY=eyJhbGci...
SUPABASE_SERVICE_KEY=your_service_key
ALLOWED_ORIGINS=http://localhost:3000

# Frontend
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_SUPABASE_URL=https://hhwljqwvdcjgjbquljye.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJhbGci...
NEXT_PUBLIC_MAPBOX_TOKEN=optional_mapbox_token
```

---

*Built with ❤️ for the open-source BitTorrent community.*
