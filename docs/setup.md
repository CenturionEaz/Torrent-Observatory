# Local Development Setup

## Prerequisites

| Requirement | Version | Notes |
|------------|---------|-------|
| Node.js | 20+ | For the Next.js frontend |
| Python | 3.12+ | For the FastAPI backend |
| npm | 10+ | Package manager |

## Quick Start

### 1. Clone and Install

```bash
git clone https://github.com/youruser/torrent-observatory.git
cd torrent-observatory

# Install root deps (Turborepo)
npm install

# Install frontend deps
cd apps/web && npm install && cd ../..

# Install backend deps
cd apps/api && pip install -r requirements.txt && cd ../..
```

### 2. Configure Environment

```bash
# Copy example env
cp .env.example apps/api/.env
cp .env.example apps/web/.env.local

# Edit apps/api/.env with your Supabase credentials
# Edit apps/web/.env.local with NEXT_PUBLIC_* variables
```

### 3. Run Database Migrations

Apply the schema to your Supabase project:
1. Open https://supabase.com/dashboard/project/hhwljqwvdcjgjbquljye/sql
2. Paste and run `supabase/migrations/001_initial_schema.sql`
3. Paste and run `supabase/seed.sql`

### 4. Start Development Servers

```bash
# Start both servers with Turborepo
npm run dev

# OR start individually:
# Backend:
cd apps/api && uvicorn main:app --reload --port 8000

# Frontend:
cd apps/web && npm run dev
```

### 5. Access the App

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |

## GeoIP Setup (Optional)

For IP geolocation in swarm visualization:

1. Register at https://dev.maxmind.com/geoip/geolite2-free-geolocation-data
2. Download `GeoLite2-Country.mmdb`
3. Place in `apps/api/GeoLite2-Country.mmdb`
4. Set `GEOIP_DATABASE_PATH=./GeoLite2-Country.mmdb` in `apps/api/.env`

## Backend Tests

```bash
cd apps/api
pip install pytest pytest-asyncio
pytest tests/ -v
```

## Frontend Tests

```bash
cd apps/web
npm run test
```

## Environment Variables Reference

### Backend (`apps/api/.env`)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `SUPABASE_URL` | ✅ | — | Supabase project URL |
| `SUPABASE_ANON_KEY` | ✅ | — | Supabase anon public key |
| `SUPABASE_SERVICE_KEY` | ⚠️ | — | Supabase service role key (for writes) |
| `ENVIRONMENT` | — | `development` | `development` or `production` |
| `ALLOWED_ORIGINS` | — | `http://localhost:3000` | CORS origins (comma-separated) |
| `MAX_FILE_SIZE_MB` | — | `10` | Max .torrent file size |
| `TRACKER_CHECK_INTERVAL_SECONDS` | — | `300` | How often to refresh trackers |
| `GEOIP_DATABASE_PATH` | — | `./GeoLite2-Country.mmdb` | Path to MaxMind DB |

### Frontend (`apps/web/.env.local`)

| Variable | Required | Description |
|----------|----------|-------------|
| `NEXT_PUBLIC_API_URL` | ✅ | Backend API URL |
| `NEXT_PUBLIC_SUPABASE_URL` | ✅ | Supabase project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | ✅ | Supabase anon key |
| `NEXT_PUBLIC_MAPBOX_TOKEN` | — | Mapbox GL JS token (for world map) |
