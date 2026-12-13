"""
setup_db.py — Torrent Intelligence Platform Database Setup
Run AFTER pasting supabase/setup_full.sql into the Supabase SQL Editor.

Usage:
    cd apps/api
    python setup_db.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from supabase import create_client

SUPABASE_URL = "https://hhwljqwvdcjgjbquljye.supabase.co"
SUPABASE_KEY = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
    ".eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imhod2xqcXd2ZGNqZ2picXVsanllIiwicm9sZSI6ImFub24iLCJpYXQiOjE3Nzk4ODk5MzQsImV4cCI6MjA5NTQ2NTkzNH0"
    ".-nhlwepr16CenjE9geHakk_3fsYlBBcSgEMHGqdESiY"
)

TRACKER_URLS = [
    ("udp://tracker.opentrackr.org:1337/announce",        "udp"),
    ("udp://open.tracker.cl:1337/announce",               "udp"),
    ("udp://tracker.openbittorrent.com:6969/announce",    "udp"),
    ("udp://opentracker.i2p.rocks:6969/announce",         "udp"),
    ("udp://tracker.torrent.eu.org:451/announce",         "udp"),
    ("udp://open.stealth.si:80/announce",                 "udp"),
    ("udp://exodus.desync.com:6969/announce",             "udp"),
    ("udp://tracker.tiny-vps.com:6969/announce",          "udp"),
    ("udp://tracker.moeking.me:6969/announce",            "udp"),
    ("udp://retracker.lanta-net.ru:2710/announce",        "udp"),
    ("https://tracker.gbitt.info/announce",               "http"),
    ("https://tracker.tamersunion.org/announce",          "http"),
    ("https://tr.burnbit.com/announce",                   "http"),
    ("https://tracker.foreverpirates.co/announce",        "http"),
    ("http://tracker.openbittorrent.com:80/announce",     "http"),
    ("http://tracker.opentrackr.org:1337/announce",       "http"),
    ("udp://tracker.coppersurfer.tk:6969/announce",       "udp"),
    ("udp://tracker.leechers-paradise.org:6969/announce", "udp"),
    ("udp://9.rarbg.to:2720/announce",                    "udp"),
    ("udp://p4p.arenabg.com:1337/announce",               "udp"),
]

WIKI_ARTICLES = [
    {
        "slug": "what-is-a-torrent",
        "title": "What Is a Torrent?",
        "content": "# What Is a Torrent?\n\nA **torrent** is not a file itself — it is a small metadata descriptor that tells a BitTorrent client *where* to find a file and *how* to verify it.\n\n## The Torrent File\n\nA `.torrent` file is encoded using **Bencode** and contains:\n\n- **announce** — The primary tracker URL\n- **info** — A dictionary with name, piece length, pieces (SHA-1 hashes), and file list\n\n## The Info Hash\n\nThe **info hash** is the SHA-1 hash of the `info` dictionary. It uniquely identifies a torrent and is used to find peers via trackers and DHT.\n\n## How It Works\n\n1. Download a `.torrent` file or use a magnet link\n2. Client contacts the tracker (or DHT) to find peers\n3. Peers exchange pieces of the content\n4. Each piece is verified against the SHA-1 hash\n5. Once all pieces pass verification, the download is complete",
        "category": "fundamentals",
        "tags": ["torrent", "metadata", "bittorrent", "basics"],
        "excerpt": "A torrent is a small metadata descriptor that tells BitTorrent clients where to find files and how to verify them using piece hashes and info hashes.",
        "read_time": 7,
    },
    {
        "slug": "dht-explained",
        "title": "DHT — Distributed Hash Table",
        "content": "# DHT — Distributed Hash Table\n\n**DHT** is a decentralized peer discovery system that allows finding peers without a central tracker, using the Kademlia algorithm.\n\n## Kademlia\n\n- Every node has a 160-bit **Node ID**\n- Nodes arranged in a virtual space by XOR distance\n- Lookups converge in **O(log n)** steps\n\n## How Peer Discovery Works\n\n1. **Bootstrap**: Contact known bootstrap nodes\n2. **Find nodes**: Iterative lookups find nodes close to the info hash\n3. **Get peers**: Nodes store peer lists (`get_peers` RPC)\n4. **Announce**: Client announces itself (`announce_peer` RPC)\n\n## DHT vs. Trackers\n\n| Feature | DHT | Tracker |\n|---------|-----|--------|\n| Centralization | None | Single point of failure |\n| Privacy | Better | Tracker logs your IP |\n| Availability | Very high | Depends on uptime |",
        "category": "network",
        "tags": ["dht", "kademlia", "peer-discovery", "decentralized"],
        "excerpt": "DHT is a decentralized peer discovery system that allows BitTorrent to find peers without central trackers, using the Kademlia algorithm.",
        "read_time": 10,
    },
    {
        "slug": "magnet-links",
        "title": "Magnet Links Explained",
        "content": "# Magnet Links Explained\n\nA **magnet link** is a URI that encodes enough information to locate a torrent without a `.torrent` file.\n\n## Anatomy\n\n```\nmagnet:?xt=urn:btih:INFOHASH&dn=NAME&tr=TRACKER\n```\n\n| Parameter | Description |\n|-----------|-------------|\n| `xt` | Exact Topic — the info hash |\n| `dn` | Display Name |\n| `tr` | Tracker URL (multiple allowed) |\n| `xl` | Exact Length in bytes |\n\n## Metadata Exchange (BEP 9)\n\nWhen opening a magnet link, the client:\n1. Connects to peers via trackers or DHT\n2. Uses `ut_metadata` extension to request the info dictionary\n3. Verifies the received metadata against the info hash",
        "category": "fundamentals",
        "tags": ["magnet", "uri", "infohash", "metadata"],
        "excerpt": "Magnet links encode a torrent's info hash and tracker URLs in a URI, enabling peer discovery without a .torrent file.",
        "read_time": 8,
    },
    {
        "slug": "trackers-explained",
        "title": "How BitTorrent Trackers Work",
        "content": "# How BitTorrent Trackers Work\n\nA **tracker** is a server that helps BitTorrent clients find each other.\n\n## The Announce Protocol\n\nClients send HTTP GET requests:\n\n```\nGET /announce?info_hash=HASH&peer_id=ID&port=PORT&uploaded=X&downloaded=Y&left=Z\n```\n\nThe tracker responds with a peer list and counts of seeders/leechers.\n\n## UDP Trackers (BEP 15)\n\nMore efficient binary protocol:\n1. Connect request → get connection ID\n2. Announce with connection ID → get peer list\n\n## Scrape Requests\n\nThe `/scrape` endpoint returns seeder/leecher counts without announcing:\n\n```\nGET /scrape?info_hash=HASH\n```",
        "category": "network",
        "tags": ["tracker", "announce", "udp", "scrape", "protocol"],
        "excerpt": "Trackers are servers that help BitTorrent clients discover peers using HTTP or UDP announce protocols, returning peer lists and swarm statistics.",
        "read_time": 9,
    },
    {
        "slug": "seeder-leecher-ratio",
        "title": "Understanding Seeder/Leecher Ratios",
        "content": "# Understanding Seeder/Leecher Ratios\n\nThe **seeder/leecher ratio** is one of the most important health indicators for a torrent.\n\n## Definitions\n\n- **Seeder**: A peer that has the complete file and is uploading\n- **Leecher**: A peer that is actively downloading\n- **Ratio**: `seeders ÷ leechers`\n\n## Interpreting the Ratio\n\n| Ratio | Interpretation |\n|-------|---------------|\n| > 5.0 | Excellent |\n| 1.0 – 5.0 | Good |\n| 0.5 – 1.0 | Fair |\n| 0.1 – 0.5 | Poor |\n| 0 seeders | Dead — impossible to complete |",
        "category": "fundamentals",
        "tags": ["seeders", "leechers", "ratio", "health", "swarm"],
        "excerpt": "The seeder/leecher ratio indicates torrent health — higher ratios mean faster downloads and longer torrent longevity.",
        "read_time": 6,
    },
    {
        "slug": "piece-hashing",
        "title": "Piece Hashing and Data Integrity",
        "content": "# Piece Hashing and Data Integrity\n\nBitTorrent uses **SHA-1 piece hashing** to verify data integrity without trusting any single peer.\n\n## Verification Process\n\n1. Download a complete piece from peers\n2. Calculate SHA-1 of the received data\n3. Compare with the hash in torrent metadata\n4. If matched: write to disk ✓\n5. If failed: discard and re-request ✗\n\n## BitTorrent v2 — SHA-256 Merkle Trees\n\nBitTorrent v2 uses SHA-256 per-file Merkle trees instead of flat SHA-1 piece hashes, enabling block-level verification and file deduplication across torrents.",
        "category": "fundamentals",
        "tags": ["pieces", "sha1", "hashing", "integrity", "verification"],
        "excerpt": "BitTorrent verifies every downloaded piece with SHA-1 hashing, ensuring data integrity without trusting any single peer.",
        "read_time": 8,
    },
    {
        "slug": "torrent-health-scoring",
        "title": "How Torrent Health Is Calculated",
        "content": "# How Torrent Health Is Calculated\n\nHealth is scored **0–100** using a weighted algorithm:\n\n| Factor | Weight |\n|--------|--------|\n| Seeder count | 30% |\n| Seeder/Leecher ratio | 15% |\n| Active tracker count | 20% |\n| Tracker response rate | 15% |\n| Metadata availability | 10% |\n| Torrent freshness | 10% |\n\n## Health Categories\n\n| Score | Category |\n|-------|----------|\n| 80–100 | Excellent |\n| 60–79 | Good |\n| 40–59 | Fair |\n| 20–39 | Poor |\n| 0–19 | Dead |",
        "category": "advanced",
        "tags": ["health", "scoring", "algorithm", "seeders", "trackers"],
        "excerpt": "Our health scoring algorithm combines seeder count, tracker availability, metadata status, and torrent age into a single 0-100 score.",
        "read_time": 8,
    },
    {
        "slug": "private-trackers",
        "title": "Private Trackers and Ratio Systems",
        "content": "# Private Trackers and Ratio Systems\n\n**Private trackers** are invite-only torrent communities with strict seeding requirements.\n\n## Key Differences\n\n| Feature | Public | Private |\n|---------|--------|---------|\n| Access | Open | Invite-only |\n| Ratio | Not enforced | Typically > 1.0 |\n| Content | Variable | Curated |\n| Speed | Variable | Usually fast |\n\n## The Passkey System\n\nEach user gets a unique passkey embedded in their announce URL:\n```\nhttps://tracker.example.org/PASSKEY123/announce\n```\n\nThis enables ratio tracking and prevents sharing torrent files.",
        "category": "advanced",
        "tags": ["private-trackers", "ratio", "passkey", "seeding"],
        "excerpt": "Private trackers are invite-only communities with ratio requirements that result in healthier swarms and better maintained content.",
        "read_time": 9,
    },
    {
        "slug": "peer-exchange",
        "title": "Peer Exchange (PEX)",
        "content": "# Peer Exchange (PEX)\n\n**PEX** allows connected BitTorrent peers to share peer lists with each other via the `ut_pex` extension (BEP 11).\n\n## How PEX Works\n\n1. Peer A connects to Peer B via tracker\n2. Peer B sends Peer A a list of other known peers\n3. Peer A connects to those peers\n4. Those peers share their lists, and so on\n\n## PEX vs DHT vs Trackers\n\n| Method | Speed | Decentralized |\n|--------|-------|---------------|\n| Tracker | Fast | No |\n| DHT | Medium | Yes |\n| PEX | Fast once connected | Yes |\n\n## Note on Private Torrents\n\nPrivate torrents disable PEX via the `private=1` flag to keep the swarm isolated.",
        "category": "network",
        "tags": ["pex", "peer-exchange", "peer-discovery", "protocol"],
        "excerpt": "Peer Exchange allows connected BitTorrent peers to share peer lists with each other, supplementing tracker and DHT discovery.",
        "read_time": 7,
    },
    {
        "slug": "torrent-encryption",
        "title": "Protocol Encryption in BitTorrent",
        "content": "# Protocol Encryption in BitTorrent\n\nBitTorrent supports **Protocol Encryption (MSE/PE)** to obfuscate traffic from ISP throttling.\n\n## How MSE Works (BEP 8)\n\n1. Initiator sends a 768-byte Diffie-Hellman public key\n2. Receiver responds with its own DH public key\n3. Both compute the same shared secret\n4. RC4 stream cipher encrypts subsequent traffic\n\n## Encryption Modes\n\n| Mode | Description |\n|------|-------------|\n| Disabled | No encryption |\n| Enabled | Encryption preferred, plaintext allowed |\n| Forced | Encryption required |\n\n## Limitations\n\nMSE provides obfuscation — **not** anonymity. Your IP is still visible to peers and trackers.",
        "category": "security",
        "tags": ["encryption", "mse", "privacy", "isp", "protocol"],
        "excerpt": "BitTorrent Protocol Encryption (MSE) obfuscates traffic from ISP throttling using RC4 encryption after a Diffie-Hellman key exchange.",
        "read_time": 8,
    },
]


def check_tables(db):
    tables = ["torrents", "trackers", "tracker_history", "torrent_health", "swarm_stats", "wiki_articles"]
    existing, missing = [], []
    for t in tables:
        try:
            db.table(t).select("id").limit(1).execute()
            existing.append(t)
        except Exception as e:
            err = str(e).lower()
            if "does not exist" in err or "42p01" in err:
                missing.append(t)
            else:
                existing.append(t)  # Permission error means table exists
    return existing, missing


def seed_trackers(db):
    print("\n📡 Seeding trackers...")
    try:
        existing = db.table("trackers").select("url").execute()
        existing_urls = {r["url"] for r in (existing.data or [])}
        to_insert = [
            {"url": url, "protocol": proto, "tags": ["public"]}
            for url, proto in TRACKER_URLS
            if url not in existing_urls
        ]
        if to_insert:
            db.table("trackers").insert(to_insert).execute()
            print(f"   ✅ Inserted {len(to_insert)} new trackers")
        else:
            print(f"   ✅ All {len(TRACKER_URLS)} trackers already in DB")
        return True
    except Exception as e:
        print(f"   ❌ {e}")
        return False


def seed_wiki(db):
    print("\n📚 Seeding wiki articles...")
    try:
        existing = db.table("wiki_articles").select("slug").execute()
        existing_slugs = {r["slug"] for r in (existing.data or [])}
        to_insert = [a for a in WIKI_ARTICLES if a["slug"] not in existing_slugs]
        if to_insert:
            db.table("wiki_articles").insert(to_insert).execute()
            print(f"   ✅ Inserted {len(to_insert)} new wiki articles")
        else:
            print(f"   ✅ All {len(WIKI_ARTICLES)} articles already in DB")
        return True
    except Exception as e:
        print(f"   ❌ {e}")
        return False


def print_status(db):
    print("\n📊 Row counts:")
    tables = ["torrents", "trackers", "wiki_articles", "torrent_health", "swarm_stats", "tracker_history"]
    for t in tables:
        try:
            r = db.table(t).select("id", count="exact").execute()
            count = r.count if r.count is not None else len(r.data or [])
            print(f"   {t:26s}  {count:>4} rows")
        except Exception as e:
            print(f"   {t:26s}  ERROR")


def main():
    print("=" * 55)
    print("  Torrent Intelligence Platform — DB Setup")
    print("=" * 55)
    print(f"\n🔌 Connecting to Supabase...")
    try:
        db = create_client(SUPABASE_URL, SUPABASE_KEY)
        print("   ✅ Connected")
    except Exception as e:
        print(f"   ❌ Connection failed: {e}")
        sys.exit(1)

    print("\n🔍 Checking tables...")
    existing, missing = check_tables(db)
    for t in existing:
        print(f"   ✅ {t}")
    for t in missing:
        print(f"   ❌ {t}  (missing)")

    if missing:
        print("""
╔══════════════════════════════════════════════════════╗
║  SCHEMA NOT APPLIED — Follow these steps:            ║
╠══════════════════════════════════════════════════════╣
║                                                      ║
║  1. Open Supabase SQL Editor:                        ║
║     https://supabase.com/dashboard/project/          ║
║     hhwljqwvdcjgjbquljye/sql/new                     ║
║                                                      ║
║  2. Paste the contents of:                           ║
║     supabase/setup_full.sql                          ║
║                                                      ║
║  3. Click "Run" (or press Ctrl+Enter)                ║
║                                                      ║
║  4. Re-run this script:                              ║
║     python setup_db.py                               ║
╚══════════════════════════════════════════════════════╝
""")
        sys.exit(1)

    ok1 = seed_trackers(db)
    ok2 = seed_wiki(db)
    print_status(db)

    if ok1 and ok2:
        print("""
✅ Database is ready!

   Backend API:  http://localhost:8000
   API Docs:     http://localhost:8000/docs
   Frontend:     http://localhost:3000

Start servers:
   cd apps/api  && python -m uvicorn main:app --reload --port 8000
   cd apps/web  && npm run dev
""")
    else:
        print("\n⚠️  Some inserts failed — check RLS policies in setup_full.sql\n")


if __name__ == "__main__":
    main()
