"""
Tests: Torrent Metadata Parsing
"""
from __future__ import annotations

import hashlib
import pytest
import bencodepy

from services.torrent_parser import (
    parse_magnet,
    parse_torrent_file,
    build_file_tree,
    validate_info_hash,
    _normalize_info_hash,
)


# ── Fixtures ────────────────────────────────────────────────────────────────

def make_torrent_bytes(name="test", piece_length=262144, files=None, trackers=None):
    """Create a minimal valid bencoded torrent."""
    pieces_hash = b"\x00" * 20  # Fake SHA1 piece hash
    info = {
        b"name": name.encode(),
        b"piece length": piece_length,
        b"pieces": pieces_hash,
    }

    if files:
        info[b"files"] = [
            {b"length": f["size"], b"path": [p.encode() for p in f["path"].split("/")]}
            for f in files
        ]
    else:
        info[b"length"] = 1024 * 1024

    torrent = {b"info": info}

    if trackers:
        torrent[b"announce"] = trackers[0].encode()
        torrent[b"announce-list"] = [[t.encode() for t in trackers]]

    torrent[b"creation date"] = 1700000000
    torrent[b"created by"] = b"TestClient"
    torrent[b"comment"] = b"Test torrent"

    return bencodepy.encode(torrent)


VALID_MAGNET = (
    "magnet:?xt=urn:btih:d8a757a24bb8d59b82b9c64bbf84bac4be9bdf73"
    "&dn=Test+Torrent"
    "&tr=udp://tracker.opentrackr.org:1337/announce"
    "&tr=udp://open.tracker.cl:1337/announce"
)

VALID_HASH_HEX = "d8a757a24bb8d59b82b9c64bbf84bac4be9bdf73"
VALID_HASH_B32 = "3CQWZJSLODHZWOZ3TZKZ7EBLFJOHS7ZT"


# ── Magnet Link Tests ────────────────────────────────────────────────────────

class TestMagnetParsing:
    def test_parse_valid_magnet(self):
        result = parse_magnet(VALID_MAGNET)
        assert result["info_hash"] == VALID_HASH_HEX
        assert result["name"] == "Test Torrent"
        assert len(result["trackers"]) == 2
        assert result["source"] == "magnet"

    def test_parse_magnet_no_name(self):
        magnet = f"magnet:?xt=urn:btih:{VALID_HASH_HEX}"
        result = parse_magnet(magnet)
        assert result["info_hash"] == VALID_HASH_HEX
        assert "torrent" in result["name"].lower()

    def test_parse_magnet_base32_hash(self):
        magnet = f"magnet:?xt=urn:btih:{VALID_HASH_B32}&dn=Test"
        result = parse_magnet(magnet)
        # Base32 should normalize to hex
        assert len(result["info_hash"]) == 40
        assert all(c in "0123456789abcdef" for c in result["info_hash"])

    def test_invalid_magnet_raises(self):
        with pytest.raises(ValueError):
            parse_magnet("not_a_magnet")

    def test_invalid_magnet_no_hash(self):
        with pytest.raises(ValueError):
            parse_magnet("magnet:?dn=NothingHere")

    def test_magnet_with_size(self):
        magnet = f"magnet:?xt=urn:btih:{VALID_HASH_HEX}&xl=1073741824"
        result = parse_magnet(magnet)
        assert result["total_size"] == 1073741824


# ── Info Hash Tests ──────────────────────────────────────────────────────────

class TestInfoHash:
    def test_validate_valid_hex(self):
        result = validate_info_hash(VALID_HASH_HEX)
        assert result == VALID_HASH_HEX

    def test_validate_uppercase_hex(self):
        result = validate_info_hash(VALID_HASH_HEX.upper())
        assert result == VALID_HASH_HEX

    def test_validate_invalid_hash(self):
        assert validate_info_hash("not_a_hash") is None
        assert validate_info_hash("") is None
        assert validate_info_hash("d8a757") is None  # Too short

    def test_normalize_base32(self):
        result = _normalize_info_hash(VALID_HASH_B32)
        assert len(result) == 40


# ── Torrent File Tests ───────────────────────────────────────────────────────

class TestTorrentFileParsing:
    def test_parse_single_file_torrent(self):
        data = make_torrent_bytes(name="single_file.mkv")
        result = parse_torrent_file(data)
        assert result["name"] == "single_file.mkv"
        assert result["total_size"] == 1024 * 1024
        assert result["piece_count"] == 1
        assert result["piece_length"] == 262144
        assert result["created_by"] == "TestClient"
        assert result["comment"] == "Test torrent"
        assert len(result["info_hash"]) == 40
        assert result["source"] == "torrent_file"

    def test_parse_multi_file_torrent(self):
        files = [
            {"path": "video.mkv", "size": 1073741824},
            {"path": "subtitles.srt", "size": 51200},
        ]
        data = make_torrent_bytes(name="Movie", files=files)
        result = parse_torrent_file(data)
        assert result["file_count"] == 2
        assert result["total_size"] == 1073741824 + 51200

    def test_parse_with_trackers(self):
        trackers = [
            "udp://tracker.opentrackr.org:1337/announce",
            "udp://open.tracker.cl:1337/announce",
        ]
        data = make_torrent_bytes(trackers=trackers)
        result = parse_torrent_file(data)
        assert len(result["trackers"]) >= 1
        assert any("opentrackr" in t for t in result["trackers"])

    def test_parse_empty_raises(self):
        with pytest.raises(ValueError):
            parse_torrent_file(b"")

    def test_parse_too_large_raises(self):
        with pytest.raises(ValueError):
            parse_torrent_file(b"d" * (51 * 1024 * 1024))

    def test_parse_invalid_bencode_raises(self):
        with pytest.raises(Exception):
            parse_torrent_file(b"not bencoded data at all!!!")

    def test_info_hash_is_deterministic(self):
        data = make_torrent_bytes(name="consistent")
        r1 = parse_torrent_file(data)
        r2 = parse_torrent_file(data)
        assert r1["info_hash"] == r2["info_hash"]


# ── File Tree Tests ──────────────────────────────────────────────────────────

class TestFileTree:
    def test_flat_files(self):
        files = [
            {"path": "file1.txt", "size": 100},
            {"path": "file2.txt", "size": 200},
        ]
        tree = build_file_tree(files)
        assert isinstance(tree, list)
        names = {item["name"] for item in tree}
        assert "file1.txt" in names

    def test_nested_directories(self):
        files = [
            {"path": "Movie/video.mkv", "size": 1000000},
            {"path": "Movie/subs/en.srt", "size": 50000},
            {"path": "Movie/subs/es.srt", "size": 48000},
        ]
        tree = build_file_tree(files)
        # Should have a Movie directory at root
        assert len(tree) >= 1
        movie_dir = next((n for n in tree if n["name"] == "Movie"), None)
        assert movie_dir is not None
        assert movie_dir["type"] == "directory"

    def test_empty_files(self):
        tree = build_file_tree([])
        assert tree == [] or isinstance(tree, list)
