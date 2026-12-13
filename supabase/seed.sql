-- ============================================================
-- Seed Data — Torrent Intelligence Platform
-- ============================================================

-- ============================================================
-- DEFAULT PUBLIC TRACKERS
-- ============================================================
INSERT INTO trackers (url, protocol, tags) VALUES
('udp://tracker.opentrackr.org:1337/announce',    'udp',  ARRAY['public']),
('udp://open.tracker.cl:1337/announce',            'udp',  ARRAY['public']),
('udp://tracker.openbittorrent.com:6969/announce', 'udp',  ARRAY['public']),
('udp://opentracker.i2p.rocks:6969/announce',      'udp',  ARRAY['public']),
('udp://tracker.torrent.eu.org:451/announce',      'udp',  ARRAY['public']),
('udp://open.stealth.si:80/announce',              'udp',  ARRAY['public']),
('udp://exodus.desync.com:6969/announce',          'udp',  ARRAY['public']),
('udp://tracker.tiny-vps.com:6969/announce',       'udp',  ARRAY['public']),
('udp://tracker.moeking.me:6969/announce',         'udp',  ARRAY['public']),
('udp://retracker.lanta-net.ru:2710/announce',     'udp',  ARRAY['public']),
('https://tracker.gbitt.info/announce',            'http', ARRAY['public']),
('https://tracker.tamersunion.org/announce',       'http', ARRAY['public']),
('https://tr.burnbit.com/announce',                'http', ARRAY['public']),
('https://tracker.foreverpirates.co/announce',     'http', ARRAY['public']),
('http://tracker.openbittorrent.com:80/announce',  'http', ARRAY['public']),
('http://tracker.opentrackr.org:1337/announce',    'http', ARRAY['public']),
('udp://tracker.coppersurfer.tk:6969/announce',    'udp',  ARRAY['public']),
('udp://tracker.leechers-paradise.org:6969/announce', 'udp', ARRAY['public']),
('udp://9.rarbg.to:2720/announce',                 'udp',  ARRAY['public']),
('udp://p4p.arenabg.com:1337/announce',            'udp',  ARRAY['public'])
ON CONFLICT (url) DO NOTHING;

-- ============================================================
-- WIKI ARTICLES
-- ============================================================

INSERT INTO wiki_articles (slug, title, content, category, tags, excerpt, read_time) VALUES

-- FUNDAMENTALS
('what-is-a-torrent',
'What Is a Torrent?',
'# What Is a Torrent?

A **torrent** is not a file itself — it is a small metadata descriptor that tells a BitTorrent client *where* to find a file and *how* to verify it.

## The Torrent File

A `.torrent` file is encoded using **Bencode** (Binary Encoding), a simple serialization format. It contains:

- **announce** — The primary tracker URL
- **info** — A dictionary containing:
  - `name` — The suggested filename or directory name
  - `piece length` — Size of each piece in bytes (typically 256 KB to 4 MB)
  - `pieces` — SHA-1 hashes of every piece, concatenated
  - `length` — Total file size (for single-file torrents)
  - `files` — List of files with paths and sizes (for multi-file torrents)

## The Info Hash

The **info hash** is the SHA-1 (or SHA-256 for BitTorrent v2) hash of the `info` dictionary. It uniquely identifies a torrent and is used to:

- Find peers via trackers and DHT
- Construct magnet links
- Verify torrent integrity

## How It Works

1. You download a `.torrent` file or use a magnet link
2. Your client contacts the tracker (or uses DHT) to find peers
3. Peers exchange pieces of the actual content
4. Each piece is verified against the SHA-1 hash in the torrent metadata
5. Once all pieces are verified, the download is complete

## Torrent vs. Download

| Aspect | Traditional Download | BitTorrent |
|--------|---------------------|------------|
| Source | Single server | Many peers |
| Speed | Limited by server | Scales with swarm |
| Resilience | Server goes down = dead | Swarm persists |
| Verification | None by default | SHA-1 per piece |

## BitTorrent v1 vs v2

BitTorrent v2 (BEP 52) uses **SHA-256** instead of SHA-1 and introduces **per-file Merkle trees** for better deduplication and security. Most clients support both versions.
',
'fundamentals',
ARRAY['torrent', 'metadata', 'bittorrent', 'basics'],
'A torrent is a small metadata descriptor that tells BitTorrent clients where to find files and how to verify them using piece hashes and info hashes.',
7),

('dht-explained',
'DHT — Distributed Hash Table',
'# DHT — Distributed Hash Table

**DHT (Distributed Hash Table)** is a decentralized peer discovery system used by BitTorrent that allows finding peers without a central tracker.

## The Problem DHT Solves

Traditional BitTorrent relies on **trackers** — central servers that keep lists of peers downloading a particular torrent. If a tracker goes offline, finding peers becomes impossible.

DHT solves this by distributing the peer registry across millions of nodes.

## Kademlia

BitTorrent''s DHT implementation is based on **Kademlia**, a distributed hash table algorithm where:

- Every node has a 160-bit **Node ID**
- Nodes are arranged in a virtual space by XOR distance
- Each node maintains a **routing table** of other nodes
- Lookups converge in **O(log n)** steps

## How Peer Discovery Works

1. **Bootstrap**: Your client contacts known bootstrap nodes to join the DHT network
2. **Find nodes**: Using iterative lookups, your client finds nodes "close" to the info hash
3. **Get peers**: Nodes close to the info hash store peer lists (`get_peers` RPC)
4. **Announce**: Your client announces itself as a peer to nearby nodes (`announce_peer` RPC)

## DHT vs. Trackers

| Feature | DHT | Tracker |
|---------|-----|---------|
| Centralization | None | Single point of failure |
| Speed | Slower (multi-hop) | Fast (direct) |
| Privacy | Better (no central log) | Tracker sees your IP |
| Accuracy | Approximate | More precise |
| Availability | Very high | Depends on tracker uptime |

## Magnet Links and DHT

Magnet links work *entirely* through DHT. When you open a magnet link:

1. The client extracts the info hash from the magnet URI
2. It queries DHT for peers with that info hash
3. It downloads the **metadata** (torrent info dictionary) from peers
4. Once metadata is available, downloading begins normally

## BEP References

- **BEP 5**: Kademlia DHT for BitTorrent
- **BEP 9**: Extension for Peers to Send Metadata Files
- **BEP 10**: Extension Protocol (enabling BEP 9)
',
'network',
ARRAY['dht', 'kademlia', 'peer-discovery', 'decentralized'],
'DHT is a decentralized peer discovery system that allows BitTorrent to find peers without central trackers, using the Kademlia algorithm.',
10),

('magnet-links',
'Magnet Links Explained',
'# Magnet Links Explained

A **magnet link** is a URI scheme that encodes enough information to identify and locate a torrent without a `.torrent` file. They start with `magnet:?`.

## Anatomy of a Magnet Link

```
magnet:?xt=urn:btih:INFOHASH&dn=DISPLAYNAME&tr=TRACKER1&tr=TRACKER2
```

### Parameters

| Parameter | Name | Description |
|-----------|------|-------------|
| `xt` | Exact Topic | The info hash in `urn:btih:` format (hex or base32) |
| `dn` | Display Name | Human-readable name |
| `tr` | Tracker | Tracker announce URL (multiple allowed) |
| `xl` | Exact Length | Total size in bytes |
| `xs` | Exact Source | Content URL source |
| `as` | Acceptable Source | Fallback content URL |
| `kt` | Keyword Topic | Search keywords |

## Info Hash Formats

The info hash can be encoded in two ways:

- **Hex**: 40 hexadecimal characters (e.g., `d8a757a24bb8d59b82b9c64bbf84bac4be9bdf73`)
- **Base32**: 32 characters using A-Z and 2-7 (e.g., `3CQWZJSLODHZWOZ3TZKZ7EBLFJOHS7ZT`)

Both refer to the same 20-byte SHA-1 hash.

## BitTorrent v2 Magnet Links

For v2 torrents, the `xt` parameter uses `urn:btmh:` with a SHA-256 hash:

```
magnet:?xt=urn:btmh:1220HASH_IN_HEX
```

The `1220` prefix is a multihash prefix indicating SHA-256.

## Hybrid Magnet Links

Some clients support both v1 and v2 hashes simultaneously:

```
magnet:?xt=urn:btih:V1HASH&xt=urn:btmh:1220V2HASH&dn=Name
```

## Metadata Exchange (BEP 9)

When you open a magnet link, your client has only the info hash. It must:

1. Connect to peers (via trackers in `tr=` or via DHT)
2. Use the **ut_metadata** extension (BEP 9) to request the info dictionary
3. Peers send the metadata in chunks
4. The client reassembles and verifies it against the info hash

This process can take seconds to minutes depending on swarm activity.

## Privacy Considerations

Unlike `.torrent` files, magnet links do not contain the full metadata. However:

- Trackers still log your IP when you announce
- DHT nodes can observe lookups
- Metadata exchange reveals peers to each other
',
'fundamentals',
ARRAY['magnet', 'uri', 'infohash', 'metadata'],
'Magnet links encode a torrent''s info hash and tracker URLs in a URI, enabling peer discovery without a .torrent file.',
8),

('trackers-explained',
'How BitTorrent Trackers Work',
'# How BitTorrent Trackers Work

A **tracker** is a server that helps BitTorrent clients find each other. It maintains a database of which peers are currently downloading or seeding a given torrent.

## The Announce Protocol

Clients communicate with HTTP trackers using HTTP GET requests:

```
GET /announce?info_hash=HASH&peer_id=ID&port=PORT&uploaded=X&downloaded=Y&left=Z&event=EVENT
```

### Key Parameters

| Parameter | Description |
|-----------|-------------|
| `info_hash` | 20-byte SHA-1 of the info dictionary (URL-encoded) |
| `peer_id` | 20-byte random ID identifying the client |
| `port` | Port the client is listening on |
| `uploaded` | Total bytes uploaded |
| `downloaded` | Total bytes downloaded |
| `left` | Bytes remaining |
| `event` | `started`, `stopped`, `completed`, or empty |

### Tracker Response

The tracker responds with a Bencoded dictionary:

```
{
  "interval": 1800,
  "peers": [...],
  "complete": 42,    # seeders
  "incomplete": 7    # leechers
}
```

## UDP Trackers

UDP trackers (BEP 15) use a more efficient binary protocol:

1. **Connect**: Client sends connect request with random transaction ID
2. **Connection ID**: Tracker responds with a 64-bit connection ID (valid 2 minutes)
3. **Announce**: Client sends announce with the connection ID
4. **Response**: Tracker responds with interval, seeders, leechers, and peer list

UDP trackers are faster and more scalable than HTTP trackers.

## Scrape Requests

The **scrape** endpoint allows querying torrent statistics without announcing:

```
GET /scrape?info_hash=HASH1&info_hash=HASH2
```

Response includes `complete` (seeders), `incomplete` (leechers), and `downloaded` (total completions) for each hash.

## Tracker Uptime and Reliability

Trackers vary significantly in reliability:

- **Public trackers**: Open to everyone, varying uptime
- **Private trackers**: Require authentication, typically high uptime
- **Tracker reliability score**: Based on consistent uptime and accurate peer counts

## WebSocket Trackers

Some trackers use WebSocket connections (BEP 17) for real-time communication, particularly useful for browser-based clients.
',
'network',
ARRAY['tracker', 'announce', 'udp', 'scrape', 'protocol'],
'Trackers are servers that help BitTorrent clients discover peers using HTTP or UDP announce protocols, returning peer lists and swarm statistics.',
9),

('seeder-leecher-ratio',
'Understanding Seeder/Leecher Ratios',
'# Understanding Seeder/Leecher Ratios

The **seeder/leecher ratio** is one of the most important health indicators for a torrent. Understanding it helps predict download speed and torrent longevity.

## Definitions

- **Seeder**: A peer that has the complete file and is uploading to others
- **Leecher** (also: **peer**): A peer that is actively downloading
- **Ratio**: `seeders ÷ leechers`

## Interpreting the Ratio

| Ratio | Interpretation |
|-------|---------------|
| > 5.0 | Excellent — very healthy swarm |
| 1.0 – 5.0 | Good — reliable downloads |
| 0.5 – 1.0 | Fair — may be slow at times |
| 0.1 – 0.5 | Poor — risk of slow or stalled downloads |
| < 0.1 | Critical — torrent may be dying |
| 0 seeders | Dead — impossible to complete without peers having partial data |

## Why Ratio Matters

BitTorrent depends on peers uploading to each other. With no seeders:

1. No complete copy exists in the swarm
2. Download may be impossible even with many leechers
3. The torrent is "stalled" unless a seeder returns

## The Seeder Count Matters More

A ratio of 10:1 with 1 seeder and 0 leechers means the torrent is technically available but may be slow since only one seeder exists. Compare:

- **10 seeders, 1 leecher**: 10.0 ratio — excellent
- **1 seeder, 0 leechers**: ∞ ratio — technically perfect, but fragile
- **1000 seeders, 100 leechers**: 10.0 ratio — robust

## Ratio in Health Scoring

Our health scorer weights both the ratio and absolute seeder count:

```
seeder_score = min(seeders / 10, 1.0) * 30   # 30% of total score
ratio_score  = min(ratio / 5, 1.0) * 15       # 15% of total score
```

## Private Tracker Ratios

On **private trackers**, users must maintain a personal upload/download ratio (typically > 1.0). This incentivizes seeding and results in much healthier swarms compared to public trackers.
',
'fundamentals',
ARRAY['seeders', 'leechers', 'ratio', 'health', 'swarm'],
'The seeder/leecher ratio indicates torrent health — higher ratios mean faster downloads and longer torrent longevity.',
6),

('piece-hashing',
'Piece Hashing and Data Integrity',
'# Piece Hashing and Data Integrity

BitTorrent uses **SHA-1 piece hashing** to verify data integrity without trusting any single peer. Every piece you download is verified before being written to disk.

## How Pieces Work

A torrent is divided into fixed-size **pieces** (typically 256 KB to 4 MB). The torrent metadata contains the SHA-1 hash of every piece.

```
pieces = SHA1(piece_0) + SHA1(piece_1) + ... + SHA1(piece_n)
```

This is a concatenated byte string of 20-byte SHA-1 hashes.

## Verification Process

1. Download a complete piece from one or more peers
2. Calculate SHA-1 of the received data
3. Compare with the hash in the torrent metadata
4. If matched: write to disk ✓
5. If failed: discard and re-request from different peers ✗

## Piece Size Tradeoffs

| Piece Size | Overhead | Granularity |
|------------|----------|-------------|
| Small (256 KB) | More hash checks | More parallel sources |
| Large (4 MB) | Fewer hash checks | Less parallel sourcing |

Piece sizes are chosen by the torrent creator to balance the torrent file size (which grows with more pieces) and download efficiency.

## BitTorrent v2 and Merkle Trees

BitTorrent v2 replaces flat SHA-1 hashing with **SHA-256 Merkle trees**:

- Each **block** (16 KB) has a SHA-256 hash
- Hashes are combined into a Merkle tree
- Only the **root hash** is stored in the info dictionary
- Individual block hashes can be fetched from peers

**Advantages**:
- SHA-256 is more secure than SHA-1
- Block-level verification (not just piece-level)
- File deduplication across torrents (same file = same root hash)
- Incremental verification possible

## Corrupt Data and Bad Peers

If a piece hash check fails:
- The piece is discarded
- The peer(s) that sent it may be "strike-marked"
- After multiple bad pieces, a peer is **banned** from the swarm

This makes data corruption attacks impractical — an attacker would need to control the info hash itself, which is mathematically infeasible.
',
'fundamentals',
ARRAY['pieces', 'sha1', 'hashing', 'integrity', 'verification'],
'BitTorrent verifies every downloaded piece with SHA-1 hashing, ensuring data integrity without trusting any single peer.',
8),

('nat-traversal',
'NAT Traversal in BitTorrent',
'# NAT Traversal in BitTorrent

Most home users are behind **NAT (Network Address Translation)**, which prevents direct incoming connections. BitTorrent has several techniques to work around this.

## The NAT Problem

In BitTorrent, peers connect to each other directly. But if Peer A is behind NAT:

- Peer A can initiate connections OUT
- No external peer can initiate connections IN to Peer A
- Peer A appears as a leecher-only (cannot seed effectively)

## UPnP — Universal Plug and Play

**UPnP** allows a device to automatically request port forwarding from a compatible router:

1. Client broadcasts a UPnP discovery message on the local network
2. Router responds with its control URL
3. Client requests a port mapping (e.g., external port 6881 → internal IP:6881)
4. Router creates the mapping
5. External peers can now connect directly

UPnP is convenient but a security risk — any local application can open firewall holes.

## NAT-PMP and PCP

**NAT-PMP** (NAT Port Mapping Protocol) and its successor **PCP** (Port Control Protocol) are Apple''s more secure alternatives to UPnP, supported by many routers.

## STUN — Session Traversal Utilities for NAT

**STUN** helps clients discover their external IP and NAT type:

1. Client contacts a STUN server
2. STUN server reflects the client''s external IP and port
3. Client now knows its externally reachable address
4. Client announces this address to trackers/DHT

## TCP/UDP Hole Punching

For two NATted peers to connect:

1. Both announce their **external** IP:port via STUN
2. Both simultaneously attempt to connect to each other
3. The simultaneous outbound packets "punch holes" in both NATs
4. A subsequent connection attempt succeeds

TCP hole punching is less reliable than UDP hole punching.

## Local Peer Discovery (LPD)

**BEP 14** defines Local Peer Discovery using multicast:

- Clients broadcast a multicast message on `239.192.152.143:6771`
- Other clients on the same LAN respond
- Enables direct LAN transfers without the internet

## uTP — Micro Transport Protocol

**uTP** (BEP 29) is a reliable transport protocol built on UDP. It:

- Bypasses some NAT restrictions
- Implements congestion control at the application layer
- Avoids competing with TCP traffic
- Works where UDP is allowed but TCP is blocked
',
'network',
ARRAY['nat', 'upnp', 'stun', 'hole-punching', 'networking'],
'BitTorrent uses UPnP, NAT hole punching, and STUN to allow peers behind NAT to communicate and share data directly.',
10),

('private-trackers',
'Private Trackers and Ratio Systems',
'# Private Trackers and Ratio Systems

**Private trackers** are invite-only torrent communities with strict rules, maintained seeding requirements, and high-quality content curation.

## How Private Trackers Differ

| Feature | Public Trackers | Private Trackers |
|---------|----------------|-----------------|
| Access | Open | Invite-only |
| Registration | None needed | Application/invite |
| Ratio | None enforced | Typically > 1.0 |
| Content quality | Variable | Curated |
| Retention | Often poor | Very high |
| Speed | Variable | Usually fast |
| Passkey | None | Required in announce URL |

## The Passkey System

Private trackers embed a unique **passkey** in each user''s announce URL:

```
https://tracker.example.org/PASSKEY123/announce
```

This:
- Identifies the user for ratio tracking
- Prevents sharing torrent files (passkey would be shared too)
- Allows banning accounts without banning IP addresses

## Ratio Requirements

Most private trackers require users to maintain a **ratio** of at least 1.0:

```
ratio = bytes_uploaded / bytes_downloaded
```

Users with ratios below the minimum face:

1. **Download restrictions** — can only download a limited amount
2. **Warning period** — time to improve ratio
3. **Account suspension** — if ratio stays low

## Freeleech Torrents

**Freeleech** torrents do not count against your download total. They are used to:

- Reward users during site events
- Help new users build ratio
- Promote important releases

## Hit-and-Run Rules

Most private trackers require seeding for a minimum time after download (e.g., 72 hours at 1.0 ratio). Violations ("Hit and Run") are penalized.

## Seeding Incentives

Private trackers encourage seeding through:

- **Upload credit** bonuses for long-term seeding
- **Bonus points** systems
- **VIP status** for high uploaders
- **"Freeleech" status** as rewards

## Why Private Trackers Have Better Swarms

Because seeding is required:

- Torrents remain seeded for years
- Swarm health is consistently high
- Download speeds are much faster
- Content is more reliably available
',
'advanced',
ARRAY['private-trackers', 'ratio', 'passkey', 'seeding'],
'Private trackers are invite-only communities with ratio requirements that result in healthier swarms and better maintained content.',
9),

('torrent-health-scoring',
'How Torrent Health Is Calculated',
'# How Torrent Health Is Calculated

Torrent health is a composite score estimating the probability of successfully completing a download. Our platform calculates health using real tracker data.

## The Health Score

Health is scored **0–100** using a weighted algorithm:

### Scoring Factors

| Factor | Weight | Description |
|--------|--------|-------------|
| Seeder count | 30% | More seeders = healthier |
| Seeder/Leecher ratio | 15% | Balance of supply vs demand |
| Active tracker count | 20% | More working trackers = safer |
| Tracker response rate | 15% | % of trackers responding < 2s |
| Metadata availability | 10% | Can we parse complete metadata |
| Torrent freshness | 10% | Recently seeded within 6 months |

### Score Calculation

```python
def calculate_health(seeders, leechers, active_trackers, 
                     total_trackers, has_metadata, age_days):
    
    # Seeder score: saturates at 50+ seeders
    seeder_score = min(seeders / 50, 1.0) * 30
    
    # Ratio score: saturates at 5:1
    ratio = seeders / max(leechers, 1)
    ratio_score = min(ratio / 5, 1.0) * 15
    
    # Tracker availability score
    tracker_score = (active_trackers / max(total_trackers, 1)) * 20
    
    # Response rate score (trackers responding within 2s)
    response_score = (active_trackers / max(total_trackers, 1)) * 15
    
    # Metadata score: binary
    metadata_score = 10 if has_metadata else 0
    
    # Freshness score: penalizes torrents older than 6 months
    freshness = max(0, 1 - (age_days / 180))
    freshness_score = freshness * 10
    
    return int(seeder_score + ratio_score + tracker_score + 
               response_score + metadata_score + freshness_score)
```

## Confidence Score

The confidence of the health estimate depends on how much data we have:

- **High (80–100%)**: Multiple trackers responded, metadata available
- **Medium (50–79%)**: Some trackers responded
- **Low (< 50%)**: Few or no tracker responses

## Health Categories

| Score | Category | Meaning |
|-------|----------|---------|
| 80–100 | Excellent | Very likely to complete |
| 60–79 | Good | Should complete with normal speed |
| 40–59 | Fair | May be slow, check back later |
| 20–39 | Poor | Risk of stalling |
| 0–19 | Dead | Very unlikely to complete |

## Warnings and Recommendations

The health checker generates specific warnings:

- "No active seeders detected"
- "All trackers offline"
- "Metadata unavailable — magnet-only"
- "Torrent is over 2 years old"
- "Only 1 tracker available"
',
'advanced',
ARRAY['health', 'scoring', 'algorithm', 'seeders', 'trackers'],
'Our health scoring algorithm combines seeder count, tracker availability, metadata status, and torrent age into a single 0-100 score.',
8),

('peer-exchange',
'Peer Exchange (PEX)',
'# Peer Exchange (PEX)

**Peer Exchange (PEX)** is a decentralized method for discovering peers, supplementing DHT and tracker-based discovery.

## How PEX Works

When two BitTorrent peers are connected, they can share their known peer lists:

1. Peer A connects to Peer B via tracker
2. Peer B sends Peer A a list of other peers it knows (`ut_pex` extension)
3. Peer A connects to those new peers
4. Those new peers share their lists, and so on

## The ut_pex Extension

PEX is implemented via the `ut_pex` extension message (BEP 11):

```
{
  "added": [compact peer list],
  "dropped": [compact peer list]
}
```

- `added` — peers that recently joined the swarm
- `dropped` — peers that recently left
- `added.f` — flags (e.g., is peer connectable, is encryption preferred)

## PEX vs DHT vs Trackers

| Method | Speed | Privacy | Decentralized |
|--------|-------|---------|---------------|
| Tracker | Fast | Poor (tracker logs IPs) | No |
| DHT | Medium | Better | Yes |
| PEX | Fast (once connected) | Moderate | Yes |

## Private Tracker Restriction

Private torrent clients **disable PEX** because:

- Peers might share info with public swarms
- Ratio tracking depends on all announces going through the tracker
- Private swarms should stay private

This is enforced by the `private=1` flag in the torrent''s info dictionary.

## Practical Impact

PEX is most useful when:

- Trackers are down (backup peer discovery)
- DHT is slow (faster convergence once connected)
- Swarm has many peers (viral peer sharing)

In practice, most modern clients use all three methods simultaneously.
',
'network',
ARRAY['pex', 'peer-exchange', 'peer-discovery', 'protocol'],
'Peer Exchange (PEX) allows connected BitTorrent peers to share peer lists with each other, supplementing tracker and DHT discovery.',
7),

('torrent-encryption',
'Protocol Encryption in BitTorrent',
'# Protocol Encryption in BitTorrent

BitTorrent supports **Protocol Encryption (PE)**, also called **Message Stream Encryption (MSE)**, to obfuscate traffic from ISP throttling.

## The Problem

Many ISPs throttle or block BitTorrent traffic by:

- Deep Packet Inspection (DPI) to detect BitTorrent headers
- Port-based throttling (blocking common ports like 6881)
- Rate limiting identified P2P traffic

## How MSE Works

MSE (BEP 8) uses a **Diffie-Hellman key exchange** to establish a shared secret:

1. **Initiator** sends a 768-byte DH public key
2. **Receiver** responds with its own DH public key
3. Both calculate the same shared secret
4. A **RC4** stream cipher encrypts subsequent traffic
5. The BitTorrent handshake follows inside the encrypted tunnel

Note: This is **obfuscation**, not true encryption. RC4 is weak by modern standards and a determined DPI system can still detect patterns.

## Encryption Levels

Clients support several modes:

| Mode | Description |
|------|-------------|
| Disabled | No encryption |
| Enabled | Encryption preferred, plaintext allowed |
| Forced | Encryption required, reject plaintext peers |

Most clients default to "enabled" — attempting encryption but falling back to plaintext.

## Limitations

MSE/PE does **not** provide:

- True anonymity (peers still see your IP)
- Protection from legal requests
- Security against MITM attacks (no authentication)

For actual privacy, users would need VPNs or I2P/Tor integration.

## The Private Flag and Encryption

Private torrents have `"private": 1` in their info dictionary. Private tracker clients typically:

- Disable DHT for private torrents
- Disable PEX for private torrents
- May force protocol encryption

## I2P and Tor BitTorrent

Some clients support routing BitTorrent over **I2P** (Invisible Internet Project) or **Tor** for stronger privacy:

- I2P has native BitTorrent support
- Tor''s limitations (no UDP) make it impractical for most BitTorrent use
- I2P torrents use `.i2p` tracker addresses
',
'security',
ARRAY['encryption', 'mse', 'privacy', 'isp', 'protocol'],
'BitTorrent Protocol Encryption (MSE) obfuscates traffic from ISP throttling using RC4 encryption after a Diffie-Hellman key exchange.',
8);

-- Additional articles can be added via the API
