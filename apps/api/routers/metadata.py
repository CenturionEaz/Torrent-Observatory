"""
Metadata Router
POST /api/metadata/magnet — parse a magnet link
POST /api/metadata/file   — parse a .torrent file
GET  /api/metadata/{hash} — retrieve stored metadata
"""
from __future__ import annotations

import io
from typing import Any, Optional

import structlog
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, Request
from pydantic import BaseModel

from config import settings
from database import get_db
from services.torrent_parser import (
    parse_magnet,
    parse_torrent_file,
    build_file_tree,
    validate_info_hash,
)

logger = structlog.get_logger(__name__)
router = APIRouter()


class MagnetRequest(BaseModel):
    magnet: str


class MetadataResponse(BaseModel):
    info_hash: str
    name: str
    total_size: int
    file_count: int
    piece_count: int
    piece_length: int
    trackers: list[str]
    is_private: bool
    creation_date: Optional[str]
    created_by: Optional[str]
    comment: Optional[str]
    magnet_link: Optional[str]
    source: str
    file_tree: Any
    raw_files: list[dict]


def _upsert_torrent(db, metadata: dict) -> None:
    """Store or update torrent metadata in Supabase."""
    try:
        payload = {
            "info_hash": metadata["info_hash"],
            "name": metadata["name"],
            "total_size": metadata.get("total_size", 0),
            "piece_count": metadata.get("piece_count", 0),
            "piece_length": metadata.get("piece_length", 0),
            "creation_date": metadata.get("creation_date"),
            "created_by": metadata.get("created_by"),
            "comment": metadata.get("comment"),
            "source": metadata.get("source", "unknown"),
            "is_private": metadata.get("is_private", False),
            "file_count": metadata.get("file_count", 0),
            "raw_files": metadata.get("raw_files", []),
            "trackers": metadata.get("trackers", []),
            "magnet_link": metadata.get("magnet_link"),
        }
        db.table("torrents").upsert(payload, on_conflict="info_hash").execute()
    except Exception as e:
        logger.error("Failed to upsert torrent", error=str(e))


@router.post("/magnet", response_model=MetadataResponse, summary="Parse magnet link")
async def parse_magnet_endpoint(body: MagnetRequest):
    """
    Parse a magnet link and extract all available metadata.
    Stores the result in the database for future lookups and search indexing.
    """
    magnet = body.magnet.strip()
    if not magnet:
        raise HTTPException(status_code=400, detail="Magnet link cannot be empty")
    if not magnet.startswith("magnet:?"):
        raise HTTPException(status_code=400, detail="Invalid magnet link format")

    try:
        metadata = parse_magnet(magnet)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error("Magnet parse error", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to parse magnet link")

    # Store in DB (background, don't fail the request)
    try:
        db = get_db()
        _upsert_torrent(db, metadata)
    except Exception as e:
        logger.warning("DB upsert failed after magnet parse", error=str(e))

    file_tree = build_file_tree(metadata.get("raw_files", []))
    return {**metadata, "file_tree": file_tree}


@router.post("/file", response_model=MetadataResponse, summary="Parse .torrent file")
async def parse_torrent_file_endpoint(file: UploadFile = File(...)):
    """
    Parse a .torrent file upload and extract all metadata.
    Validates file type, size, and content before processing.
    """
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    if not (file.filename.endswith(".torrent") or file.content_type == "application/x-bittorrent"):
        raise HTTPException(
            status_code=415,
            detail="Only .torrent files are accepted",
        )

    # Check size
    data = await file.read()
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {settings.max_file_size_mb}MB",
        )

    if len(data) < 20:
        raise HTTPException(status_code=400, detail="File too small to be a valid torrent")

    # Basic magic bytes check — bencoded dict starts with 'd'
    if not data.startswith(b"d"):
        raise HTTPException(status_code=400, detail="Not a valid bencoded torrent file")

    try:
        metadata = parse_torrent_file(data)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error("Torrent file parse error", filename=file.filename, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to parse torrent file")

    # Store in DB
    try:
        db = get_db()
        _upsert_torrent(db, metadata)
    except Exception as e:
        logger.warning("DB upsert failed after file parse", error=str(e))

    file_tree = build_file_tree(metadata.get("raw_files", []))
    return {**metadata, "file_tree": file_tree}


@router.get("/{info_hash}", response_model=MetadataResponse, summary="Get stored metadata")
async def get_metadata(info_hash: str):
    """
    Retrieve previously analyzed torrent metadata by info hash.
    """
    normalized = validate_info_hash(info_hash)
    if not normalized:
        raise HTTPException(status_code=400, detail="Invalid info hash format")

    try:
        db = get_db()
        response = (
            db.table("torrents")
            .select("*")
            .eq("info_hash", normalized)
            .single()
            .execute()
        )
        if not response.data:
            raise HTTPException(status_code=404, detail="Torrent not found")

        data = response.data
        file_tree = build_file_tree(data.get("raw_files") or [])
        return {**data, "file_tree": file_tree, "source": data.get("source", "database")}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to fetch metadata", info_hash=normalized, error=str(e))
        raise HTTPException(status_code=500, detail="Database error")
