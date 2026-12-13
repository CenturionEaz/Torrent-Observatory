"""
Torrent Parser Service
Parses .torrent files and magnet links using torrentool + custom bencode parsing.
"""
from __future__ import annotations

import hashlib
import re
import struct
import urllib.parse
from datetime import datetime, timezone
from typing import Any, Optional
from pathlib import PurePosixPath

import bencodepy
import structlog
from torrentool.torrent import Torrent

logger = structlog.get_logger(__name__)

# Regex for magnet link validation
MAGNET_RE = re.compile(
    r"^magnet:\?xt=urn:bt(?:ih|mh):([A-Za-z0-9+/=]{32,64})"
    r"(?:&[A-Za-z0-9._%+-]+=(?:[^&]*))*$",
    re.IGNORECASE,
)

INFO_HASH_HEX_RE = re.compile(r"^[a-f0-9]{40}$", re.IGNORECASE)
INFO_HASH_B32_RE = re.compile(r"^[A-Z2-7]{32}$", re.IGNORECASE)


def _normalize_info_hash(raw: str) -> str:
    """Convert info hash to lowercase hex regardless of input encoding."""
    raw = raw.strip()
    if INFO_HASH_HEX_RE.match(raw):
        return raw.lower()
    if INFO_HASH_B32_RE.match(raw.upper()):
        import base64
        try:
            decoded = base64.b32decode(raw.upper() + "=" * ((8 - len(raw) % 8) % 8))
            return decoded.hex()
        except Exception:
            pass
    return raw.lower()


def parse_magnet(magnet_uri: str) -> dict[str, Any]:
    """
    Parse a magnet link and extract all available metadata.
    Returns a structured dict with info_hash, name, trackers, etc.
    """
    magnet_uri = magnet_uri.strip()
    if not magnet_uri.startswith("magnet:?"):
        raise ValueError("Invalid magnet link: must start with 'magnet:?'")

    parsed = urllib.parse.urlparse(magnet_uri)
    params = urllib.parse.parse_qs(parsed.query, keep_blank_values=False)

    # Extract info hash from xt parameter
    xt_list = params.get("xt", [])
    info_hash = None
    for xt in xt_list:
        if xt.startswith("urn:btih:"):
            info_hash = _normalize_info_hash(xt[9:])
            break
        elif xt.startswith("urn:btmh:"):
            # v2 hash — strip multihash prefix 1220
            raw = xt[9:]
            if raw.startswith("1220"):
                raw = raw[4:]
            info_hash = raw.lower()
            break

    if not info_hash:
        raise ValueError("No valid info hash found in magnet link")

    # Display name
    name = params.get("dn", [None])[0]
    if name:
        name = urllib.parse.unquote_plus(name)

    # Trackers
    trackers = [urllib.parse.unquote(t) for t in params.get("tr", [])]

    # Exact length
    xl = params.get("xl", [None])[0]
    total_size = int(xl) if xl and xl.isdigit() else 0

    return {
        "info_hash": info_hash,
        "name": name or f"torrent-{info_hash[:8]}",
        "trackers": trackers,
        "total_size": total_size,
        "magnet_link": magnet_uri,
        "source": "magnet",
        "is_private": False,
        "file_count": 0,
        "raw_files": [],
        "piece_count": 0,
        "piece_length": 0,
        "creation_date": None,
        "created_by": None,
        "comment": None,
    }


def parse_torrent_file(data: bytes) -> dict[str, Any]:
    """
    Parse a .torrent file from raw bytes.
    Returns structured metadata using torrentool + fallback bencode parsing.
    """
    if not data:
        raise ValueError("Empty torrent file")

    if len(data) > 50 * 1024 * 1024:  # 50 MB sanity limit
        raise ValueError("Torrent file too large (>50MB)")

    try:
        return _parse_with_torrentool(data)
    except Exception as e:
        logger.warning("torrentool parse failed, trying raw bencode", error=str(e))
        return _parse_raw_bencode(data)


def _parse_with_torrentool(data: bytes) -> dict[str, Any]:
    """Parse using torrentool library."""
    torrent = Torrent.from_string(data)

    # Calculate info hash manually from raw bencode
    raw = bencodepy.decode(data)
    info_dict = raw.get(b"info", {})
    info_hash = hashlib.sha1(bencodepy.encode(info_dict)).hexdigest()

    # Build file tree
    files = []
    total_size = 0

    if torrent.files:
        for f in torrent.files:
            size = getattr(f, "length", 0) or 0
            path = str(getattr(f, "name", "unknown"))
            files.append({"path": path, "size": size})
            total_size += size
    else:
        total_size = getattr(torrent, "total_size", 0) or 0
        name = getattr(torrent, "name", "unknown")
        files = [{"path": name, "size": total_size}]

    # Creation date
    creation_date = None
    raw_date = raw.get(b"info", {}).get(b"creation date") or raw.get(b"creation date")
    if raw_date and isinstance(raw_date, int):
        try:
            creation_date = datetime.fromtimestamp(raw_date, tz=timezone.utc).isoformat()
        except Exception:
            pass

    # Trackers
    trackers = _extract_trackers_from_bencode(raw)

    # Piece info
    pieces_raw = info_dict.get(b"pieces", b"")
    piece_count = len(pieces_raw) // 20 if pieces_raw else 0
    piece_length = info_dict.get(b"piece length", 0) or 0

    # Private flag
    is_private = bool(info_dict.get(b"private", 0))

    # Magnet link construction
    name = (info_dict.get(b"name") or b"").decode("utf-8", errors="replace")
    magnet = f"magnet:?xt=urn:btih:{info_hash}&dn={urllib.parse.quote(name)}"
    for t in trackers[:3]:
        magnet += f"&tr={urllib.parse.quote(t)}"

    return {
        "info_hash": info_hash,
        "name": name or f"torrent-{info_hash[:8]}",
        "trackers": trackers,
        "total_size": total_size,
        "magnet_link": magnet,
        "source": "torrent_file",
        "is_private": is_private,
        "file_count": len(files),
        "raw_files": files,
        "piece_count": piece_count,
        "piece_length": piece_length,
        "creation_date": creation_date,
        "created_by": (raw.get(b"created by") or b"").decode("utf-8", errors="replace") or None,
        "comment": (raw.get(b"comment") or b"").decode("utf-8", errors="replace") or None,
    }


def _parse_raw_bencode(data: bytes) -> dict[str, Any]:
    """Fallback: parse torrent using raw bencodepy."""
    raw = bencodepy.decode(data)
    info_dict = raw.get(b"info", {})

    info_hash = hashlib.sha1(bencodepy.encode(info_dict)).hexdigest()
    name = (info_dict.get(b"name") or b"unknown").decode("utf-8", errors="replace")

    # Files
    files = []
    total_size = 0
    if b"files" in info_dict:
        for f in info_dict[b"files"]:
            size = f.get(b"length", 0)
            path_parts = [p.decode("utf-8", errors="replace") for p in f.get(b"path", [])]
            path = "/".join(path_parts)
            files.append({"path": f"{name}/{path}", "size": size})
            total_size += size
    else:
        total_size = info_dict.get(b"length", 0)
        files = [{"path": name, "size": total_size}]

    pieces_raw = info_dict.get(b"pieces", b"")
    piece_count = len(pieces_raw) // 20
    piece_length = info_dict.get(b"piece length", 0)
    trackers = _extract_trackers_from_bencode(raw)
    is_private = bool(info_dict.get(b"private", 0))

    creation_date = None
    raw_date = raw.get(b"creation date")
    if isinstance(raw_date, int):
        try:
            creation_date = datetime.fromtimestamp(raw_date, tz=timezone.utc).isoformat()
        except Exception:
            pass

    magnet = f"magnet:?xt=urn:btih:{info_hash}&dn={urllib.parse.quote(name)}"

    return {
        "info_hash": info_hash,
        "name": name,
        "trackers": trackers,
        "total_size": total_size,
        "magnet_link": magnet,
        "source": "torrent_file",
        "is_private": is_private,
        "file_count": len(files),
        "raw_files": files,
        "piece_count": piece_count,
        "piece_length": piece_length,
        "creation_date": creation_date,
        "created_by": (raw.get(b"created by") or b"").decode("utf-8", errors="replace") or None,
        "comment": (raw.get(b"comment") or b"").decode("utf-8", errors="replace") or None,
    }


def _extract_trackers_from_bencode(raw: dict) -> list[str]:
    """Extract all tracker URLs from a raw bencoded torrent dict."""
    trackers = set()

    # Primary announce
    announce = raw.get(b"announce")
    if announce and isinstance(announce, bytes):
        url = announce.decode("utf-8", errors="replace").strip()
        if url:
            trackers.add(url)

    # Announce-list (tiered)
    announce_list = raw.get(b"announce-list", [])
    for tier in announce_list:
        if isinstance(tier, list):
            for item in tier:
                if isinstance(item, bytes):
                    url = item.decode("utf-8", errors="replace").strip()
                    if url:
                        trackers.add(url)

    return sorted(trackers)


def validate_info_hash(hash_str: str) -> Optional[str]:
    """Validate and normalize an info hash string. Returns None if invalid."""
    if not hash_str:
        return None
    normalized = _normalize_info_hash(hash_str)
    if len(normalized) == 40 and all(c in "0123456789abcdef" for c in normalized):
        return normalized
    return None


def build_file_tree(files: list[dict]) -> list[dict]:
    """
    Build a hierarchical file tree from a flat list of {path, size} dicts.
    Returns a nested tree structure for the frontend file explorer.
    """
    root: dict[str, Any] = {"name": "/", "type": "directory", "children": {}, "size": 0}

    for file in files:
        path = file.get("path", "")
        size = file.get("size", 0)
        parts = path.replace("\\", "/").split("/")

        node = root
        node["size"] = node.get("size", 0) + size

        for i, part in enumerate(parts):
            if not part:
                continue
            if i == len(parts) - 1:
                # Leaf file
                node["children"][part] = {
                    "name": part,
                    "type": "file",
                    "size": size,
                    "extension": PurePosixPath(part).suffix.lower(),
                }
            else:
                # Directory node
                if part not in node["children"]:
                    node["children"][part] = {
                        "name": part,
                        "type": "directory",
                        "children": {},
                        "size": 0,
                    }
                node["children"][part]["size"] = node["children"][part].get("size", 0) + size
                node = node["children"][part]

    def dict_to_list(node: dict) -> dict:
        if node.get("type") == "directory":
            node["children"] = sorted(
                [dict_to_list(c) for c in node["children"].values()],
                key=lambda x: (0 if x["type"] == "directory" else 1, x["name"].lower()),
            )
        return node

    return dict_to_list(root).get("children", [])
