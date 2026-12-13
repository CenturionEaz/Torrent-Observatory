# Deployment Guide

## Architecture

```
User Browser
    │
    ▼
Vercel (Next.js Frontend)
    │
    ├──► Supabase (PostgreSQL)  — read public data
    │
    └──► Render (FastAPI Backend)
              │
              ├──► Supabase (PostgreSQL)  — read/write
              └──► Public Trackers         — announce/scrape
```

---

## 1. Supabase Setup

1. Create a project at https://supabase.com
2. Go to **SQL Editor**
3. Run `supabase/migrations/001_initial_schema.sql`
4. Run `supabase/seed.sql`
5. Collect credentials from **Settings → API**:
   - Project URL
   - `anon` public key
   - `service_role` secret key

---

## 2. Render Deployment (Backend)

1. Connect your GitHub repo to [Render](https://render.com)
2. Create a **Web Service**:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Root Directory**: `apps/api`
   - **Runtime**: Python 3.12
3. Set environment variables:
   ```
   ENVIRONMENT=production
   SUPABASE_URL=https://hhwljqwvdcjgjbquljye.supabase.co
   SUPABASE_ANON_KEY=<your-anon-key>
   SUPABASE_SERVICE_KEY=<your-service-key>
   ALLOWED_ORIGINS=https://your-app.vercel.app
   ```
4. Deploy — your API URL will be `https://torrent-observatory-api.onrender.com`

Alternatively, use the `render.yaml` file for one-click deployment.

---

## 3. Vercel Deployment (Frontend)

1. Connect your GitHub repo to [Vercel](https://vercel.com)
2. Set **Root Directory** to `apps/web`
3. Set environment variables in Vercel dashboard:
   ```
   NEXT_PUBLIC_API_URL=https://torrent-observatory-api.onrender.com
   NEXT_PUBLIC_SUPABASE_URL=https://hhwljqwvdcjgjbquljye.supabase.co
   NEXT_PUBLIC_SUPABASE_ANON_KEY=<your-anon-key>
   NEXT_PUBLIC_MAPBOX_TOKEN=<optional-mapbox-token>
   ```
4. Deploy — your app will be at `https://your-app.vercel.app`
5. Update `ALLOWED_ORIGINS` in Render to include your Vercel URL

---

## 4. Update CORS

In Render, set:
```
ALLOWED_ORIGINS=https://your-app.vercel.app,http://localhost:3000
```

---

## Post-Deployment Verification

```bash
# Check API health
curl https://your-api.onrender.com/health

# Check API docs
open https://your-api.onrender.com/docs

# Test metadata parsing
curl -X POST https://your-api.onrender.com/api/metadata/magnet \
  -H "Content-Type: application/json" \
  -d '{"magnet": "magnet:?xt=urn:btih:d8a757a24bb8d59b82b9c64bbf84bac4be9bdf73"}'
```
