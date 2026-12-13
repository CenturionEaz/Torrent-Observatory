"""
Torrent Intelligence Platform — FastAPI Application
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from config import settings
from database import init_db
from routers import metadata, trackers, health, swarm, search, wiki
from workers.scheduler import start_scheduler, stop_scheduler

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — startup and shutdown."""
    logger.info("Starting Torrent Intelligence Platform API", version="1.0.0")
    await init_db()
    await start_scheduler()
    yield
    await stop_scheduler()
    logger.info("API shutdown complete")


app = FastAPI(
    title="Torrent Intelligence Platform API",
    description=(
        "A torrent intelligence, analytics, metadata, and network observatory. "
        "Inspect torrents, analyze metadata, check health, visualize swarms, "
        "explore tracker statistics, and search torrent metadata."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# ── Middleware ────────────────────────────────────────────────
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────
app.include_router(metadata.router, prefix="/api/metadata", tags=["Metadata"])
app.include_router(trackers.router, prefix="/api/trackers", tags=["Trackers"])
app.include_router(health.router,   prefix="/api/health",   tags=["Health"])
app.include_router(swarm.router,    prefix="/api/swarm",    tags=["Swarm"])
app.include_router(search.router,   prefix="/api/search",   tags=["Search"])
app.include_router(wiki.router,     prefix="/api/wiki",     tags=["Wiki"])


@app.get("/", tags=["Status"])
async def root():
    return {
        "name": "Torrent Intelligence Platform API",
        "version": "1.0.0",
        "status": "operational",
        "docs": "/docs",
    }


@app.get("/health", tags=["Status"])
async def health_check():
    return {"status": "ok"}
