<div align="center">

# SelfLearner Sync Server

**Optional, lightweight, zero-dependency Python self-hosted sync server for the [SelfLearner](https://github.com/sandboxvic1201/selflearner-sync-server) iOS app.**

[![Python 3.12](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-10B981)](#features)
[![Docker Ready](https://img.shields.io/badge/Docker-Hardened%20Non--Root-2496ED?logo=docker&logoColor=white)](#quick-start-docker-compose)
[![Security Audited](https://img.shields.io/badge/Security-PBKDF2%20600k%20%7C%20IDOR%20Isolated-6366F1)](#security-architecture)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](LICENSE)

**English** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

📱 **SelfLearner iOS App User Guide**: [English](docs/APP_GUIDE.md) · [繁體中文](docs/APP_GUIDE.zh-TW.md) · [简体中文](docs/APP_GUIDE.zh-CN.md) · [日本語](docs/APP_GUIDE.ja.md) · [한국어](docs/APP_GUIDE.ko.md)

🔒 **Privacy Policy**: [PRIVACY.md (EN / 繁體中文)](PRIVACY.md)

<br/>

<img src="docs/images/hero-architecture.jpg" alt="SelfLearner Sync Server Architecture" width="100%"/>

</div>

---

> [!NOTE]
> **Do I need this server?**
> **No — most users don't!** The **SelfLearner** iOS app already ships in English out of the box with built-in **iCloud Sync**, offline 25,000+ Word & 10,000+ Phrase databases, Kokoro neural audio packs, and 1-tap downloadable language packs (Traditional Chinese, Simplified Chinese, Japanese, Korean).
> Run this optional server only if you want to **self-host** your own spaced-repetition progress, multi-user family/study-group accounts, custom decks, or `.apkg` / Google Sheets imports on your home Mac, Linux box, Raspberry Pi, NAS, or personal VPS.

---

## Table of Contents

- [Features](#features)
- [3-Minute Quick Start (Docker Compose)](#quick-start-docker-compose)
- [Connecting from the SelfLearner iOS App](#connecting-from-the-selflearner-ios-app)
- [Deployment Scenarios (Home LAN vs. Public HTTPS)](#deployment-scenarios)
- [Running Without Docker (macOS / Linux / Raspberry Pi)](#running-without-docker-bare-metal-python)
- [Reverse Proxy Recipes (Caddy, Nginx, Cloudflare Tunnel)](#reverse-proxy-recipes)
- [User & Account Management CLI](#user--account-management-cli)
- [Environment Variables Reference](#environment-variables)
- [Sync Protocol & HTTP API Overview](#sync-protocol--http-api-overview)
- [Security Architecture](#security-architecture)
- [Backup & Data Directory Layout](#backup--data-directory-layout)
- [Troubleshooting & FAQ](#troubleshooting--faq)
- [Running Tests & License](#running-tests)

---

## Features

| Capability | Details |
|---|---|
| **Zero Runtime Dependencies** | Pure Python 3.10+ standard library (only optional `zstd` CLI for Zstd-compressed `.apkg` archives, pre-installed in the Docker image). |
| **Two-Way FSRS / SM-2 Sync** | Merges per-card spaced-repetition intervals, stability/difficulty, review logs, starred cards, daily history, and custom decks across all your iOS devices. |
| **Multi-User Ready** | Clean per-user account isolation (`alice`, `bob`, etc.) with `admin` vs `user` roles and private/shared deck visibility controls. |
| **Hardened Security by Default** | PBKDF2-HMAC-SHA256 (`600,000` rounds), SHA-256 hashed 256-bit Bearer tokens (`0600`), IPv6 `/64` + per-user login rate limits, Host/Origin DNS-rebinding & CSRF protection, 30s socket timeouts, bounded connection semaphore, SSRF-hardened Google Sheets fetcher, zip-bomb / SQLite / XXE defenses. |
| **LAN & Reverse-Proxy Friendly** | Accepts both `/api/...` (direct) and `/SelfLearner/api/...` (sub-path proxy) seamlessly behind Caddy, Nginx, Traefik, or Cloudflare Tunnel. |
| **Custom Decks (CSV / Google Sheets)** | Build & update custom decks from local CSV/TSV files or public/private Google Spreadsheets (auto-matches the 25k Word DB or imports full 8-column cards — see [sample-wordlist.csv](docs/examples/sample-wordlist.csv), [sample-custom-deck.csv](docs/examples/sample-custom-deck.csv) & [App Guide §7](docs/APP_GUIDE.md#7-custom-decks-csv--tsv-google-sheets--apkg-importexport)). |
| **Hardened Container Image** | Non-root UID `10001`, `read_only: true` root filesystem, `cap_drop: ALL`, `no-new-privileges:true`, `pids_limit: 128`, built-in `/healthz` healthcheck. |

---

## Quick Start (Docker Compose)

<p align="center">
  <img src="docs/images/setup-guide.jpg" alt="3-Minute Self-Hosted Setup" width="100%"/>
</p>

### Step 1 — Clone & Start the Container

```bash
git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server

# Create persistent data directory owned by container UID 10001 (Linux / NAS)
mkdir -p data && sudo chown -R 10001:10001 data   # macOS Docker Desktop does not need chown

docker compose up -d --build
```

> [!TIP]
> **Home Wi-Fi LAN vs. Public Reverse Proxy port binding**
> By default, `docker-compose.yml` binds `127.0.0.1:8091:8091` (loopback only — safest when running behind Caddy, Nginx, or Cloudflare Tunnel on a VPS).
> If your iPhone will connect **directly over your home Wi-Fi LAN** (e.g. `192.168.1.10:8091`), change the `ports:` line in `docker-compose.yml` to `"8091:8091"` and ensure `SELFLEARNER_ALLOW_PRIVATE_HOSTS: "1"`.

Verify the server is healthy:

```bash
curl http://127.0.0.1:8091/healthz
# {"ok": true, "service": "selflearner-sync-server"}
```

### Step 2 — Create Your User Account & Password

```bash
# 1. Create a user profile (lowercase letters, digits, _ or -)
docker compose exec selflearner-sync python3 manage_user.py add alice

# 2. Set a login password (interactive prompt; stored as PBKDF2-HMAC-SHA256 600,000 rounds)
docker compose exec -it selflearner-sync python3 manage_user.py set-password alice
```

*(Optional)* Prefer a static Bearer sync token instead of username/password login?

```bash
docker compose exec selflearner-sync python3 manage_user.py token alice
```

### Step 3 — Connect from the SelfLearner iOS App

See the step-by-step screenshots right below!

---

## Connecting from the SelfLearner iOS App

1. Open **SelfLearner** on iOS → **Settings** → **Self-Hosted Server (Advanced)**.
2. Toggle **Enable Self-Hosted Sync Server** **ON**.
3. Enter your server address:
   - **Behind HTTPS reverse proxy (Recommended for anywhere access)**: `https://sync.yourdomain.com`
   - **Direct on trusted Home Wi-Fi LAN**: `192.168.1.10:8091` *(the app automatically chooses `http://` for private RFC1918/mDNS LAN hosts and enforces `https://` for public domains)*.
4. Enter the **Username** and **Password** you created in Step 2, tap **Sign In**, and tap **Sync Now**.
5. Optionally open **Server Deck Selection** below to choose which server decks to sync onto this device.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/ios-server-setup-en.png" alt="SelfLearner iOS Self-Hosted Server Sign-In Screen" width="320"/><br/>
      <sub><b>Step 1:</b> Enable Self-Hosted Sync, enter your server URL, and sign in with username &amp; password (or optional Bearer token).</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/ios-server-connected-en.png" alt="SelfLearner iOS Connected Sync Screen" width="320"/><br/>
      <sub><b>Step 2:</b> Once authenticated, view connection status, tap <b>Sync Now</b>, and pick which custom decks to sync.</sub>
    </td>
  </tr>
</table>

---

## Deployment Scenarios

```mermaid
flowchart LR
    iOS["📱 SelfLearner iOS App<br/>(iPhone / iPad)"]

    subgraph LAN["Option A — Trusted Home Wi-Fi LAN"]
        direction TB
        L1["HTTP :8091<br/>192.168.x.x / mymac.local"]
        L2["SELFLEARNER_ALLOW_PRIVATE_HOSTS=1<br/>ports: 8091:8091"]
    end

    subgraph PUB["Option B — Public Internet (HTTPS Recommended)"]
        direction TB
        P1["HTTPS :443<br/>https://sync.yourdomain.com"]
        P2["Caddy / Nginx / Cloudflare Tunnel<br/>TLS Termination"]
        P3["Loopback 127.0.0.1:8091<br/>SELFLEARNER_ALLOWED_HOSTS=sync.yourdomain.com"]
        P1 --> P2 --> P3
    end

    SRV["🐳 SelfLearner Sync Server<br/>Pure Python 3.12 · UID 10001<br/>Read-Only RootFS"]
    VOL[("💾 /data Volume<br/>user/*.json (0600)<br/>decks/*.json<br/>config/tokens.json (0600)")]

    iOS -->|"Home Wi-Fi"| L1 --> SRV
    iOS -->|"Cellular / Anywhere"| P1
    P3 --> SRV
    SRV --> VOL
```

| Scenario | Recommended Bind | `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `SELFLEARNER_ALLOWED_HOSTS` | TLS |
|---|---|---|---|---|
| **Home Wi-Fi / LAN only** | `8091:8091` | `1` | *(empty)* | Optional (trusted LAN) |
| **VPS / Home NAS + Public Domain** | `127.0.0.1:8091:8091` | `0` | `sync.yourdomain.com` | **Required** (Caddy / Nginx) |
| **Home Mac / NAS + Cloudflare Tunnel** | `127.0.0.1:8091:8091` | `0` (or `1` if also using LAN) | `sync.yourdomain.com` | **Automatic** (`SELFLEARNER_TRUST_CF_HEADER=1`) |

---

## Running Without Docker (Bare-Metal Python)

Works natively on **macOS, Ubuntu/Debian, Raspberry Pi OS, or any Linux host** with Python 3.10+. Zero `pip install` needed.

```bash
# Optional: install zstd only if you want to import Zstd-compressed .apkg packages
# macOS: brew install zstd   |   Debian/Ubuntu: sudo apt install zstd

git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server

export SELFLEARNER_HOST=127.0.0.1        # Use 0.0.0.0 only on a trusted LAN
export SELFLEARNER_PORT=8091
export SELFLEARNER_DATA_DIR="$PWD/data"
export SELFLEARNER_TOKENS_PATH="$PWD/data/config/tokens.json"
export SELFLEARNER_ADMIN_USERS=admin
export SELFLEARNER_ALLOW_PRIVATE_HOSTS=1

python3 manage_user.py add admin
python3 manage_user.py set-password admin
python3 sync_server.py
```

<details>
<summary><b>Example systemd unit for Linux / Raspberry Pi</b></summary>

```ini
# /etc/systemd/system/selflearner-sync.service
[Unit]
Description=SelfLearner Sync Server
After=network-online.target

[Service]
Type=simple
User=selflearner
WorkingDirectory=/opt/selflearner-sync-server
Environment=SELFLEARNER_HOST=127.0.0.1
Environment=SELFLEARNER_PORT=8091
Environment=SELFLEARNER_DATA_DIR=/var/lib/selflearner
Environment=SELFLEARNER_TOKENS_PATH=/var/lib/selflearner/config/tokens.json
Environment=SELFLEARNER_AUTH_REQUIRED=1
Environment=SELFLEARNER_ALLOWED_HOSTS=sync.yourdomain.com
ExecStart=/usr/bin/python3 /opt/selflearner-sync-server/sync_server.py
Restart=on-failure
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/var/lib/selflearner

[Install]
WantedBy=multi-user.target
```

</details>

---

## Reverse Proxy Recipes

If you access your sync server outside your home Wi-Fi, **always terminate TLS (HTTPS)** in front of `127.0.0.1:8091` — the iOS app intentionally refuses plaintext `http://` for public domains.

<details open>
<summary><b>Option 1 — Caddy (Automatic Let's Encrypt HTTPS, 3 lines)</b></summary>

```caddy
sync.yourdomain.com {
    reverse_proxy 127.0.0.1:8091 {
        header_up X-Real-IP {remote_host}
    }
}
```

Set in `docker-compose.yml`:
```yaml
SELFLEARNER_ALLOW_PRIVATE_HOSTS: "0"
SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
```

</details>

<details>
<summary><b>Option 2 — Nginx</b></summary>

```nginx
server {
    listen 443 ssl http2;
    server_name sync.yourdomain.com;

    # ssl_certificate / ssl_certificate_key ...
    client_max_body_size 256m;

    location / {
        proxy_pass http://127.0.0.1:8091;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_request_buffering off;
    }
}
```

</details>

<details>
<summary><b>Option 3 — Cloudflare Tunnel (No Open Firewall Ports Needed)</b></summary>

1. Route `sync.yourdomain.com` → `http://127.0.0.1:8091` in your `cloudflared` tunnel ingress config.
2. Set in `docker-compose.yml`:
   ```yaml
   SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
   SELFLEARNER_TRUST_CF_HEADER: "1"
   ```
   *(Enable `SELFLEARNER_TRUST_CF_HEADER=1` **only** when traffic exclusively arrives through Cloudflare Tunnel/Proxy so client-spoofed `CF-Connecting-IP` headers cannot reach the server.)*

</details>

---

## User & Account Management CLI

All user operations are handled via `manage_user.py` (prefix with `docker compose exec -it selflearner-sync` when using Docker):

| Task | Command |
|---|---|
| List all users | `python3 manage_user.py list` |
| Create a new user | `python3 manage_user.py add alice` |
| Set / change password (revokes old sessions) | `python3 manage_user.py set-password alice` |
| Issue static Bearer token | `python3 manage_user.py token alice` |
| Rotate existing Bearer token | `python3 manage_user.py token alice --rotate` |
| Remove a user | `python3 manage_user.py remove alice` |

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SELFLEARNER_HOST` | `127.0.0.1` | Bind address (`0.0.0.0` inside Docker). |
| `SELFLEARNER_PORT` | `8091` | Listening TCP port. |
| `SELFLEARNER_DATA_DIR` | Script dir (`/data` in Docker) | Persistent storage root for `user/`, `decks/`, `config/`, `audio/`. |
| `SELFLEARNER_TOKENS_PATH` | `<DATA_DIR>/config/tokens.json` | Hashed password & Bearer token store (`0600`). |
| `SELFLEARNER_AUTH_REQUIRED` | `1` | Require Bearer auth on all API routes (`1` strongly recommended). |
| `SELFLEARNER_ADMIN_USERS` | `admin` | Comma-separated admin usernames permitted to manage users & shared decks. |
| `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `0` (`1` in Compose) | Allow RFC1918 LAN IPs (`192.168.x.x`, `10.x.x.x`, `172.16–31.x.x`) and `.local` mDNS hostnames in `Host`/`Origin`. |
| `SELFLEARNER_ALLOWED_HOSTS` | *(empty)* | Comma-separated public domain(s) allowed in `Host`/`Origin` (e.g. `sync.example.com`). |
| `SELFLEARNER_TRUSTED_PROXIES` | `127.0.0.1,::1,::ffff:127.0.0.1` | Comma-separated proxy peer IPs allowed to supply `X-Real-IP` / `X-Forwarded-For`. |
| `SELFLEARNER_TRUST_CF_HEADER` | `0` | Set to `1` **only** behind Cloudflare Tunnel/Proxy to trust `CF-Connecting-IP`. |
| `SELFLEARNER_MAX_CONNECTIONS` | `128` | Concurrent socket cap to prevent thread/FD exhaustion (overflow returns `503`). |

---

## Sync Protocol & HTTP API Overview

```mermaid
sequenceDiagram
    autonumber
    participant App as 📱 SelfLearner iOS
    participant Srv as 🐳 Sync Server
    participant Store as 💾 /data (0600)

    App->>Srv: POST /api/auth/login {username, password}
    Note over Srv: Check Host/Origin & IPv6 /64 + User Rate Limit
    Srv->>Store: Read PBKDF2-SHA256 (600k) hash
    Note over Srv: Constant-time verify (+ random-salt dummy work on miss)
    Srv->>Store: Persist SHA-256(session_token) (0600)
    Srv-->>App: 200 OK {token, user, role} (stored in iOS Keychain)

    App->>Srv: GET /api/user/{user} (Authorization: Bearer <token>)
    Srv-->>App: 200 OK (gzip JSON: cards, FSRS intervals, starred, dailyHistory)
    Note over App: Two-way deterministic FSRS/SM-2 state merge on device
    App->>Srv: PUT /api/user/{user} (merged state)
    Srv->>Store: Atomic write user/{user}.json (0600)
    Srv-->>App: 200 OK {updatedAt, cardsCount}

    App->>Srv: GET /api/decks (Authorization: Bearer <token>)
    Srv-->>App: 200 OK (shared decks + user's own private decks only)
```

All endpoints accept both `/api/...` and `/SelfLearner/api/...`:

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| `GET` | `/healthz` | Public | Lightweight container liveness check (`{"ok": true}`). |
| `POST` | `/api/auth/login` | Public (Rate-limited) | Verify username + password (PBKDF2-SHA256) and issue 256-bit Bearer session token. |
| `GET` | `/api/auth/me` | Bearer | Validate current session token and return user profile & role. |
| `POST` | `/api/auth/logout` | Bearer | Revoke current session token. |
| `POST` | `/api/auth/password` | Bearer | Change own password (or admin reset) and revoke old sessions. |
| `GET` / `PUT` | `/api/user/{user}` | Owner or Admin | Download / atomically save study progress, FSRS cards, starred IDs, daily history. |
| `POST` | `/api/user/{user}/reset-progress` | Owner or Admin | Reset remote study progress for `{user}`. |
| `POST` | `/api/user/{user}/import-apkg` | Owner or Admin | Stream-import `.apkg` deck & review progress (250 MB upload / 500 MB uncompressed cap). |
| `GET` | `/api/user/{user}/export-apkg` | Owner or Admin | Export a deck with study progress as `.apkg`. |
| `GET` / `POST` | `/api/decks` | Bearer | List visible decks (shared + own private) or create a custom deck. |
| `GET` / `PUT` / `DELETE` | `/api/decks/{id}` | Visibility / Owner | Read, update, or delete a deck (enforces per-user ownership & protected system deck guards). |
| `POST` | `/api/decks/{id}/words` | Owner or Admin | Append words to a custom deck. |
| `POST` | `/api/decks/import-training-list` | Bearer | Create/update a training deck from CSV or SSRF-checked Google Sheet URL. |
| `GET` / `POST` | `/api/users` | Admin | List or create user accounts. |

---

## Security Architecture

<p align="center">
  <img src="docs/images/security-architecture.jpg" alt="Defense-in-Depth Security Architecture" width="100%"/>
</p>

Every layer has been independently audited with automated scanners (`gitleaks`, `trufflehog`, `semgrep`, `bandit`, `trivy`) and multi-model manual code review:

- **Password & Token Cryptography**:
  - Passwords hashed with **PBKDF2-HMAC-SHA256 (`600,000` rounds, OWASP 2024/2025 recommendation)** + 16-byte random salt, verified with `hmac.compare_digest` and per-call random-salt dummy PBKDF2 timing equalization on unknown/passwordless accounts.
  - 256-bit session tokens (`secrets.token_urlsafe(32)`); only SHA-256 digests are persisted in `tokens.json` (`0600`). User progress JSON files are also written with `0600` permissions.
- **Abuse & DoS Hardening**:
  - `30s` per-socket timeout + bounded connection semaphore (`SELFLEARNER_MAX_CONNECTIONS=128`) defend against Slowloris and HTTP/1.1 keep-alive thread exhaustion.
  - Strict HTTP/1.1 framing checks reject duplicate `Content-Length`, mixed `Transfer-Encoding` + `Content-Length`, negative chunk sizes, and unbounded chunk trailers.
  - Sliding-window login rate limits enforce per-IP (`25 / 5 min`, with IPv6 `/64` prefix bucketing), per-IP+user (`10 / 5 min`), and per-user global (`30 / 5 min`) limits with bounded LRU memory (`10,000` buckets) and explicit trusted-proxy controls (`SELFLEARNER_TRUSTED_PROXIES`, `SELFLEARNER_TRUST_CF_HEADER`).
- **Per-User Access Isolation (IDOR Defense)**:
  - Strict owner checks on `/api/user/{user}`, private deck reads/writes, duplicate-title checks, and `.apkg` lookup matching prevent cross-user enumeration or overwrites.
  - Reserved directory/route names (`user`, `decks`, `audio`, `config`, `api`, `healthz`, etc.) cannot be registered as usernames.
- **Input & Importer Safety**:
  - Custom `safe_xml.py` parser (zero stdlib `xml.*`) blocks all `<!DOCTYPE>` / `<!ENTITY>` XXE attacks and caps bytes, depth, element count, and attributes per element (`128`).
  - XLSX parser caps column index at Excel's XFD limit (`16,384`) and enforces a cumulative ZIP decompression budget.
  - `.apkg` SQLite importer verifies real `TABLE`s in `sqlite_master` (blocking malicious recursive CTE views/virtual tables), attaches a 15-second SQLite progress timeout handler, caps row counts, and unlinks compressed `.zst` intermediates immediately.
  - Google Sheets importer validates DNS-resolved IPs on every redirect hop to prevent SSRF, and response headers strip all control characters (`\r`/`\n`) to prevent CRLF injection.

---

## Backup & Data Directory Layout

Everything you need to back up lives in a single mounted directory (`./data` in Docker):

```text
data/
├── config/
│   └── tokens.json          # Hashed passwords & Bearer token digests (0600)
├── user/
│   └── alice.json           # Per-user FSRS progress, starred words, daily history (0600)
├── decks/
│   └── my_custom_deck.json  # Custom user decks & reference training lists
└── audio/
    └── ...                  # Optional imported deck media files
```

Backing up is as simple as archiving `./data`:

```bash
tar -czf selflearner-backup-$(date +%F).tar.gz ./data
```

---

## Troubleshooting & FAQ

<details>
<summary><b>iOS shows "Host not allowed" or HTTP 403 when connecting via reverse proxy</b></summary>

Add your public hostname to `SELFLEARNER_ALLOWED_HOSTS` (without `https://`):
```yaml
SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
```
Then restart the container: `docker compose up -d`.

</details>

<details>
<summary><b>iOS refuses my public http:// server URL</b></summary>

For your security, the SelfLearner iOS app allows plaintext `http://` **only** for private LAN addresses (`192.168.x.x`, `10.x.x.x`, `172.16–31.x.x`, `*.local`). Public domains must use `https://` behind a reverse proxy (Caddy, Nginx, or Cloudflare Tunnel).

</details>

<details>
<summary><b>Permission denied writing to /data on Linux or Synology NAS</b></summary>

The container runs as non-root UID/GID `10001`. Ensure your host `./data` folder is owned by `10001:10001`:
```bash
sudo chown -R 10001:10001 ./data
```

</details>

<details>
<summary><b>Can I use both iCloud Sync and Self-Hosted Sync Server?</b></summary>

Yes — both merge FSRS card states deterministically by timestamp and review count. Most users pick one primary sync backend (iCloud for zero-config convenience, or Self-Hosted Server for full local control and multi-user accounts).

</details>

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License & Privacy

- **License**: MIT — see [LICENSE](LICENSE).
- **Privacy Policy**: Zero ads, zero tracking, zero personal data collection — see [PRIVACY.md](PRIVACY.md).
