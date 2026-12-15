# SelfLearner Sync Server

Optional, lightweight, zero-dependency Python sync server for the **SelfLearner** iOS app.

> **Note for regular users**: The SelfLearner iOS app already includes built-in **iCloud Sync** out of the box — you do **not** need to run this server unless you prefer self-hosting your own study progress, multi-user accounts, custom decks, or `.apkg` / Google Sheets imports on your home LAN, NAS, or personal VPS.

---

## Features / 功能特色

- **Pure Python 3.12 standard library** — zero `pip` runtime dependencies (`zstd` optional for Zstd-compressed `.apkg` archives, pre-installed in the Docker image).
- **Multi-user & multi-device sync** — two-way FSRS / SM-2 spaced-repetition progress merge, starred words, daily history, and custom decks.
- **Strong security defaults** — PBKDF2-SHA256 (`260,000` rounds) password authentication, SHA-256 hashed Bearer tokens stored with `0600` permissions, per-user IDOR isolation, Host/Origin DNS-rebinding & CSRF protection, login rate limiting, SSRF-hardened Google Sheets importer, zip-bomb & XXE defense.
- **Direct LAN or reverse-proxy ready** — accepts `/api/...` directly on your local network as well as `/SelfLearner/api/...` behind Caddy, Nginx, or Cloudflare Tunnel.

---

## Quick Start (Docker Compose) / 快速啟動

### 1. Start the server

```bash
git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server
docker compose up -d --build
```

Verify the server is healthy:

```bash
curl http://127.0.0.1:8091/healthz
# {"ok": true, "service": "selflearner-sync-server"}
```

### 2. Create a user and set a password

```bash
# Create user profile (lowercase letters, digits, _ or -)
docker compose exec selflearner-sync python3 manage_user.py add alice

# Set login password (interactive prompt; stored as PBKDF2-SHA256 hash)
docker compose exec -it selflearner-sync python3 manage_user.py set-password alice
```

*(Optional)* If you prefer pasting a static Bearer token instead of username/password login:

```bash
docker compose exec selflearner-sync python3 manage_user.py token alice
```

### 3. Connect from the SelfLearner iOS App

1. Open **SelfLearner** on iOS -> **Settings (設定)** -> **Self-Hosted Server (Advanced) / 自架同步伺服器（進階）**.
2. Toggle **Enable Self-Hosted Sync Server / 啟用自架同步伺服器** ON.
3. Enter your server address:
   - Behind HTTPS reverse proxy (recommended): `https://sync.yourdomain.com`
   - On a trusted home LAN: `<your-mac-or-nas-ip>:8091` (the iOS app automatically selects `http://` for private LAN hosts and `https://` for public domains)
4. Sign in with the username and password you created in Step 2, then tap **Sync Now / 立即同步**.

---

## Running Without Docker (Bare-Metal Python)

Requires Python 3.10+ (macOS, Linux, Raspberry Pi, etc.). Optional: install `zstd` for importing Zstd-compressed `.apkg` packages.

```bash
export SELFLEARNER_HOST=127.0.0.1        # Use 0.0.0.0 only on a trusted LAN or behind HTTPS
export SELFLEARNER_PORT=8091
export SELFLEARNER_DATA_DIR="$PWD/data"
export SELFLEARNER_TOKENS_PATH="$PWD/data/config/tokens.json"
export SELFLEARNER_ADMIN_USERS=admin
export SELFLEARNER_ALLOW_PRIVATE_HOSTS=1

python3 manage_user.py add admin
python3 manage_user.py set-password admin
python3 sync_server.py
```

---

## Environment Variables / 環境變數

| Variable | Default | Description |
|---|---|---|
| `SELFLEARNER_HOST` | `127.0.0.1` | Bind address (`0.0.0.0` in Docker). |
| `SELFLEARNER_PORT` | `8091` | Listening TCP port. |
| `SELFLEARNER_DATA_DIR` | Script directory | Directory storing `user/`, `decks/`, `audio/`, and SQLite index. |
| `SELFLEARNER_TOKENS_PATH` | `~/.config/selflearner/tokens.json` | Path to hashed credential store (`0600`). |
| `SELFLEARNER_AUTH_REQUIRED` | `1` | Require Bearer auth on all sync/deck endpoints (`1` strongly recommended). |
| `SELFLEARNER_ADMIN_USERS` | `admin` | Comma-separated admin usernames allowed to manage shared decks & users. |
| `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `0` (`1` in Compose) | Allow RFC1918 LAN IPs (`192.168.x.x`, `10.x.x.x`, `172.16-31.x.x`) and `.local` hosts in `Host`/`Origin` headers. |
| `SELFLEARNER_ALLOWED_HOSTS` | *(empty)* | Extra comma-separated hostnames (e.g. `sync.example.com`) when running behind HTTPS reverse proxy. |

---

## HTTPS Reverse Proxy Recommendation

Plain HTTP is convenient on a trusted home Wi-Fi LAN, but if you expose your sync server to the public internet, **always terminate TLS (HTTPS)** in front of it using Caddy, Nginx, or Cloudflare Tunnel and set:

```bash
SELFLEARNER_HOST=127.0.0.1
SELFLEARNER_ALLOW_PRIVATE_HOSTS=0
SELFLEARNER_ALLOWED_HOSTS=sync.example.com
```

Example **Caddyfile**:

```caddy
sync.example.com {
    reverse_proxy 127.0.0.1:8091
}
```

---

## Security Design / 安全性設計

- **Password Storage**: PBKDF2-HMAC-SHA256 (`260,000` iterations, 16-byte random salt, constant-time `hmac.compare_digest` with dummy-hash timing equalization for unknown users).
- **Session Tokens**: 256-bit cryptographically random tokens (`secrets.token_urlsafe(32)`); only SHA-256 digests are persisted on disk (`0600` file permissions).
- **Access Control**: Strict per-user isolation on `/api/user/<username>` and private decks (prevents IDOR); admin-only user creation & deletion.
- **Network & Input Defense**:
  - Host & Origin allowlist prevents DNS-rebinding and cross-origin CSRF.
  - Sliding-window login rate limits (`10/5min` per IP+user, `25/5min` per IP).
  - Proxy headers (`X-Forwarded-For`, `CF-Connecting-IP`) are trusted **only** when peer is loopback (`127.0.0.1` / `::1`).
  - Streaming `.apkg` upload caps (250 MB upload / 500 MB uncompressed) and `safe_xml.py` XXE / entity-expansion protection.
  - SSRF-hardened Google Sheets fetcher with DNS-resolved private-IP blocking on every redirect hop.

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
