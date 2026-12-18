<div align="center">

# SelfLearner Sync Server（セルフホスト同期サーバー）

**SelfLearner iOS アプリ向けの軽量・依存関係ゼロの Python 製セルフホスト同期サーバー。**

[![Python 3.12](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/依存関係-ゼロ（標準ライブラリのみ）-10B981)](#主な機能)
[![Docker Ready](https://img.shields.io/badge/Docker-非Root%20読み取り専用強化-2496ED?logo=docker&logoColor=white)](#3分クイックスタートdocker-compose)
[![Security Audited](https://img.shields.io/badge/セキュリティ-PBKDF2%20600k%20%7C%20ユーザー隔離-6366F1)](#セキュリティアーキテクチャ)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](LICENSE)

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · **日本語** · [한국어](README.ko.md)

📱 **SelfLearner iOS アプリ使い方ガイド**：[English](docs/APP_GUIDE.md) · [繁體中文](docs/APP_GUIDE.zh-TW.md) · [简体中文](docs/APP_GUIDE.zh-CN.md) · [**日本語**](docs/APP_GUIDE.ja.md) · [한국어](docs/APP_GUIDE.ko.md)

🔒 **プライバシーポリシー**：[PRIVACY.md（English / 繁體中文）](PRIVACY.md)

<br/>

<img src="docs/images/hero-architecture.jpg" alt="SelfLearner Sync Server アーキテクチャ図" width="100%"/>

</div>

---

> [!NOTE]
> **一般ユーザーはこのサーバーを用意する必要がありますか？**
> **いいえ、不要です！** **SelfLearner** iOS アプリは既定の英語 UI に加え、**iCloud 同期**、オフライン対応の 25,000+ 英単語・10,000+ フレーズデータベース、無料の高音質 Kokoro 音声パック、ワンタップで追加できる繁体字中国語・簡体字中国語・日本語・韓国語クラウド言語パックを備えており、インストール後すぐに使えます。
> このサーバーは、**自宅の Mac・Linux・Raspberry Pi・NAS・個人 VPS** 上で学習進捗を完全自社管理したい方、家族・学習グループ向けマルチアカウント運用、カスタムデッキ管理、または `.apkg` パッケージ／Google スプレッドシート取り込みを行いたい方向けのオプション機能です。

---

## 目次

- [主な機能](#主な機能)
- [3分クイックスタート（Docker Compose）](#3分クイックスタートdocker-compose)
- [SelfLearner iOS アプリからの接続手順（画面付き）](#selflearner-ios-アプリからの接続手順画面付き)
- [構成パターン（自宅 LAN vs. 公開 HTTPS）](#構成パターン自宅-lan-vs-公開-https)
- [Docker なしで動かす（Python 直接実行）](#docker-なしで動かすpython-直接実行)
- [リバースプロキシ HTTPS 設定例（Caddy / Nginx / Cloudflare Tunnel）](#リバースプロキシ-https-設定例)
- [アカウント・パスワード管理 CLI](#アカウントパスワード管理-cli)
- [環境変数リファレンス](#環境変数リファレンス)
- [同期プロトコルと HTTP API 一覧](#同期プロトコルと-http-api-一覧)
- [セキュリティアーキテクチャ](#セキュリティアーキテクチャ)
- [データディレクトリ構成とバックアップ](#データディレクトリ構成とバックアップ)
- [トラブルシューティング・FAQ](#トラブルシューティングfaq)
- [テスト実行とライセンス](#テスト実行)

---

## 主な機能

| 機能 | 詳細 |
|---|---|
| **外部依存ゼロ** | Python 3.10+ 標準ライブラリのみで動作し、`pip install` 不要です（Zstd 圧縮 `.apkg` 展開時のみ任意で `zstd` CLI を使用。Docker イメージには同梱済み）。 |
| **FSRS / SM-2 双方向同期** | 複数の iPhone / iPad 間でカードごとの復習間隔、お気に入り（スター）、日次学習履歴、カスタムデッキを決定論的にマージ同期します。 |
| **マルチユーザー隔離** | 複数アカウント（`alice`、`bob` など）と `admin` / `user` 権限をサポートし、プライベートデッキや進捗を厳格に分離します。 |
| **堅牢なデフォルトセキュリティ** | PBKDF2-HMAC-SHA256（`600,000` 回）、256-bit SHA-256 ハッシュ化 Bearer トークン（`0600`）、IPv6 `/64`・ユーザー別ログインレート制限、Host/Origin による DNS リバインディング／CSRF 対策、30 秒ソケットタイムアウト・同時接続上限、SSRF / Zip-Bomb / XXE / CRLF インジェクション対策を実装。 |
| **LAN 直結・リバースプロキシ両対応** | `/api/...`（直結）と `/SelfLearner/api/...`（サブパスプロキシ）の両方を受け付け、Caddy・Nginx・Cloudflare Tunnel とシームレスに連携します。 |
| **カスタムデッキ（CSV / Google シート）** | ローカル CSV/TSV や Google スプレッドシートから自分専用デッキを作成・更新可能（25,000 語辞書への自動マッチまたは 8 列フルカスタム形式 — [単語リスト例](docs/examples/sample-wordlist.csv)・[カスタムカード例](docs/examples/sample-custom-deck.csv)・[使い方ガイド §7](docs/APP_GUIDE.ja.md#7-カスタムデッキ作成csv--tsvgoogle-スプレッドシートapkgサンプル付き)）。 |
| **強化済み Docker イメージ** | 非 root UID `10001`、読み取り専用ルート FS（`read_only: true`）、`cap_drop: ALL`、`no-new-privileges:true`、`pids_limit: 128`、`/healthz` ヘルスチェック内蔵。 |

---

## 3分クイックスタート（Docker Compose）

<p align="center">
  <img src="docs/images/setup-guide.jpg" alt="3分セルフホスト導入ガイド" width="100%"/>
</p>

### ステップ 1 — リポジトリを取得してコンテナ起動

```bash
git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server

# 永続データ用ディレクトリを作成し UID 10001 に権限付与（Linux / NAS で必要。macOS Docker Desktop は不要）
mkdir -p data && sudo chown -R 10001:10001 data

docker compose up -d --build
```

> [!TIP]
> **自宅 Wi-Fi LAN 直結 vs. リバースプロキシのポート設定**
> セキュリティ重視の既定値として、`docker-compose.yml` は `127.0.0.1:8091:8091`（ローカルループバック専用）にバインドされています。
> 自宅 Wi-Fi から iPhone で**直接接続**（例: `192.168.1.10:8091`）する場合は、`docker-compose.yml` の `ports:` を `"8091:8091"` に変更し、`SELFLEARNER_ALLOW_PRIVATE_HOSTS: "1"` のまま起動してください。

疎通確認：

```bash
curl http://127.0.0.1:8091/healthz
# {"ok": true, "service": "selflearner-sync-server"}
```

### ステップ 2 — ユーザーアカウントとパスワードを作成

```bash
# 1. ユーザーを作成（英小文字・数字・_・-）
docker compose exec selflearner-sync python3 manage_user.py add alice

# 2. ログインパスワードを設定（対話入力・PBKDF2-HMAC-SHA256 600,000 回ハッシュ保存）
docker compose exec -it selflearner-sync python3 manage_user.py set-password alice
```

*（任意）* パスワードの代わりに静的 Bearer トークンを使用したい場合：

```bash
docker compose exec selflearner-sync python3 manage_user.py token alice
```

### ステップ 3 — SelfLearner iOS アプリからの接続手順（画面付き）

1. iPhone で **SelfLearner** を開き、**設定（Settings）** → **セルフホスト同期サーバー（詳細）** をタップします。
2. **セルフホスト同期サーバーを有効にする** を **ON** にします。
3. サーバーアドレスを入力します：
   - **HTTPS リバースプロキシ経由（外出先からも同期でき推奨）**：`https://sync.yourdomain.com`
   - **信頼できる自宅 Wi-Fi LAN 直結**：`192.168.1.10:8091` *（プライベート IP / `.local` は自動で `http://`、公開ドメインは `https://` のみ許可されます）*。
4. ステップ 2 で作成した **ユーザー名** と **パスワード** を入力して **ログインして同期** をタップし、**今すぐ同期** を実行します。
5. 下部の **サーバーデッキ選択** から端末へ同期するデッキを自由に選べます。

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/ios-server-setup-ja.png" alt="SelfLearner iOS セルフホストサーバー設定画面" width="320"/><br/>
      <sub><b>画面 1：</b>同期スイッチを ON にしてサーバー URL・ユーザー名・パスワードを入力（同期トークン入力も切替可能）。</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/ios-server-connected-ja.png" alt="SelfLearner iOS 同期接続完了画面" width="320"/><br/>
      <sub><b>画面 2：</b>ログイン後は接続ステータスを確認し、<b>今すぐ同期</b>や同期対象デッキの選択ができます。</sub>
    </td>
  </tr>
</table>

---

## 構成パターン（自宅 LAN vs. 公開 HTTPS）

```mermaid
flowchart LR
    iOS["📱 SelfLearner iOS App<br/>(iPhone / iPad)"]

    subgraph LAN["パターン A — 信頼できる自宅 Wi-Fi LAN"]
        direction TB
        L1["HTTP :8091<br/>192.168.x.x / mymac.local"]
        L2["SELFLEARNER_ALLOW_PRIVATE_HOSTS=1<br/>ports: 8091:8091"]
    end

    subgraph PUB["パターン B — インターネット公開（HTTPS 推奨）"]
        direction TB
        P1["HTTPS :443<br/>https://sync.yourdomain.com"]
        P2["Caddy / Nginx / Cloudflare Tunnel<br/>TLS 終端"]
        P3["ローカル 127.0.0.1:8091<br/>SELFLEARNER_ALLOWED_HOSTS=sync.yourdomain.com"]
        P1 --> P2 --> P3
    end

    SRV["🐳 SelfLearner Sync Server<br/>Pure Python 3.12 · UID 10001<br/>Read-Only RootFS"]
    VOL[("💾 /data ボリューム<br/>user/*.json (0600)<br/>decks/*.json<br/>config/tokens.json (0600)")]

    iOS -->|"自宅 Wi-Fi"| L1 --> SRV
    iOS -->|"モバイル回線 / 外出先"| P1
    P3 --> SRV
    SRV --> VOL
```

| 運用シーン | 推奨ポートバインド | `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `SELFLEARNER_ALLOWED_HOSTS` | TLS 暗号化 |
|---|---|---|---|---|
| **自宅 Wi-Fi のみ** | `8091:8091` | `1` | *（空）* | 任意（信頼済み LAN） |
| **VPS / NAS + 独自ドメイン** | `127.0.0.1:8091:8091` | `0` | `sync.yourdomain.com` | **必須**（Caddy / Nginx） |
| **自宅 Mac / NAS + Cloudflare Tunnel** | `127.0.0.1:8091:8091` | `0`（LAN 直結併用なら `1`） | `sync.yourdomain.com` | **自動暗号化**（`SELFLEARNER_TRUST_CF_HEADER=1`） |

---

## Docker なしで動かす（Python 直接実行）

**macOS・Ubuntu/Debian・Raspberry Pi** の Python 3.10+ 環境でそのまま動作します（`pip install` 不要）。

```bash
# 任意：Zstd 圧縮 .apkg を取り込む場合のみ zstd をインストール
# macOS: brew install zstd   |   Debian/Ubuntu: sudo apt install zstd

git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server

export SELFLEARNER_HOST=127.0.0.1        # 信頼できる LAN のみ 0.0.0.0 に変更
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

## リバースプロキシ HTTPS 設定例

外出先のモバイル回線等から接続する場合は、必ず `127.0.0.1:8091` の前段で HTTPS を終端してください（iOS アプリは公開ドメインへの平文 `http://` を拒否します）。

<details open>
<summary><b>方法 1 — Caddy（Let's Encrypt 自動 HTTPS、わずか 5 行）</b></summary>

```caddy
sync.yourdomain.com {
    reverse_proxy 127.0.0.1:8091 {
        header_up X-Real-IP {remote_host}
    }
}
```

`docker-compose.yml` に設定：
```yaml
SELFLEARNER_ALLOW_PRIVATE_HOSTS: "0"
SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
```

</details>

<details>
<summary><b>方法 2 — Nginx</b></summary>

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
<summary><b>方法 3 — Cloudflare Tunnel（ルーターのポート開放不要）</b></summary>

1. `cloudflared` の ingress 設定で `sync.yourdomain.com` を `http://127.0.0.1:8091` へ転送します。
2. `docker-compose.yml` に追加：
   ```yaml
   SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
   SELFLEARNER_TRUST_CF_HEADER: "1"
   ```
   *（`SELFLEARNER_TRUST_CF_HEADER=1` は**全公開通信が Cloudflare Tunnel/Proxy 経由のみの場合に限り**有効化してください。）*

</details>

---

## アカウント・パスワード管理 CLI

Docker 利用時はコマンドの前に `docker compose exec -it selflearner-sync` を付けて実行します：

| 操作 | コマンド |
|---|---|
| ユーザー一覧表示 | `python3 manage_user.py list` |
| ユーザー新規作成 | `python3 manage_user.py add alice` |
| パスワード設定・変更（旧セッション失効） | `python3 manage_user.py set-password alice` |
| 静的 Bearer トークン発行 | `python3 manage_user.py token alice` |
| Bearer トークンローテーション | `python3 manage_user.py token alice --rotate` |
| ユーザー削除 | `python3 manage_user.py remove alice` |

---

## 環境変数リファレンス

| 変数名 | 既定値 | 説明 |
|---|---|---|
| `SELFLEARNER_HOST` | `127.0.0.1` | バインドアドレス（Docker 内では `0.0.0.0`）。 |
| `SELFLEARNER_PORT` | `8091` | 待受 TCP ポート番号。 |
| `SELFLEARNER_DATA_DIR` | スクリプト階層（Docker は `/data`） | `user/`・`decks/`・`config/`・`audio/` の保存ルート。 |
| `SELFLEARNER_TOKENS_PATH` | `<DATA_DIR>/config/tokens.json` | ハッシュ化認証情報ファイル（`0600`）。 |
| `SELFLEARNER_AUTH_REQUIRED` | `1` | 全 API で Bearer 認証を必須化（`1` 強く推奨）。 |
| `SELFLEARNER_ADMIN_USERS` | `admin` | カンマ区切りの管理者ユーザー名。 |
| `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `0`（Compose は `1`） | RFC1918 プライベート IP および `.local` ホストを許可。 |
| `SELFLEARNER_ALLOWED_HOSTS` | *（空）* | リバースプロキシ経由の公開ドメイン（カンマ区切り）。 |
| `SELFLEARNER_TRUSTED_PROXIES` | `127.0.0.1,::1,::ffff:127.0.0.1` | `X-Real-IP` / `X-Forwarded-For` を信頼するプロキシ IP。 |
| `SELFLEARNER_TRUST_CF_HEADER` | `0` | Cloudflare Tunnel/Proxy 配下のみ `1` に設定して `CF-Connecting-IP` を参照。 |
| `SELFLEARNER_MAX_CONNECTIONS` | `128` | 最大同時接続数（超過時は `503` を返却しスレッド枯渇を防止）。 |

---

## 同期プロトコルと HTTP API 一覧

```mermaid
sequenceDiagram
    autonumber
    participant App as 📱 SelfLearner iOS
    participant Srv as 🐳 Sync Server
    participant Store as 💾 /data (0600)

    App->>Srv: POST /api/auth/login {username, password}
    Note over Srv: Host/Origin 検証 + IPv6 /64・ユーザー別レート制限
    Srv->>Store: PBKDF2-SHA256 (600k) ハッシュ読込
    Note over Srv: 定数時間照合（未登録ユーザーもランダムソルトで等時処理）
    Srv->>Store: SHA-256(session_token) 保存 (0600)
    Srv-->>App: 200 OK {token, user, role}（iOS Keychain に安全保存）

    App->>Srv: GET /api/user/{user} (Authorization: Bearer <token>)
    Srv-->>App: 200 OK（gzip JSON：進捗・FSRS 間隔・スター・学習履歴）
    Note over App: 端末側でタイムスタンプと復習回数に基づき双方向マージ
    App->>Srv: PUT /api/user/{user}（マージ後データを送信）
    Srv->>Store: user/{user}.json をアトミック書込 (0600)
    Srv-->>App: 200 OK {updatedAt, cardsCount}

    App->>Srv: GET /api/decks (Authorization: Bearer <token>)
    Srv-->>App: 200 OK（共有デッキ＋本人のプライベートデッキのみ返却）
```

全エンドポイントは `/api/...` と `/SelfLearner/api/...` の両方に対応しています：

| Method | エンドポイント | 認証 | 用途 |
|---|---|---|---|
| `GET` | `/healthz` | 公開 | コンテナ死活監視（`{"ok": true}`）。 |
| `POST` | `/api/auth/login` | 公開（レート制限） | パスワード検証と 256-bit Bearer セッショントークン発行。 |
| `GET` | `/api/auth/me` | Bearer | トークン有効性確認とロール取得。 |
| `POST` | `/api/auth/logout` | Bearer | 現在のセッショントークンを即時失効。 |
| `POST` | `/api/auth/password` | Bearer | パスワード変更および旧セッション一括失効。 |
| `GET` / `PUT` | `/api/user/{user}` | 本人または管理者 | 学習進捗・FSRS カード・スター・日次履歴の取得／保存。 |
| `POST` | `/api/user/{user}/reset-progress` | 本人または管理者 | サーバー側の学習進捗をリセット。 |
| `POST` | `/api/user/{user}/import-apkg` | 本人または管理者 | `.apkg` デッキ・履歴のストリーミング取込（250 MB / 展開 500 MB 上限）。 |
| `GET` | `/api/user/{user}/export-apkg` | 本人または管理者 | 進捗付き `.apkg` パッケージ出力。 |
| `GET` / `POST` | `/api/decks` | Bearer | 閲覧可能デッキ一覧の取得または新規作成。 |
| `GET` / `PUT` / `DELETE` | `/api/decks/{id}` | 権限別 | デッキの取得・更新・削除（所有者・システム保護チェックあり）。 |
| `POST` | `/api/decks/{id}/words` | 所有者または管理者 | カスタムデッキへの単語追加。 |
| `POST` | `/api/decks/import-training-list` | Bearer | CSV または SSRF 検証済み Google スプレッドシートから作成。 |
| `GET` / `POST` | `/api/users` | 管理者のみ | ユーザー一覧・アカウント追加。 |

---

## セキュリティアーキテクチャ

<p align="center">
  <img src="docs/images/security-architecture.jpg" alt="多層防御セキュリティアーキテクチャ" width="100%"/>
</p>

静的解析ツール群（`gitleaks`、`trufflehog`、`semgrep`、`bandit`、`trivy`）と複数モデルによる独立監査を通過済みです：

- **平文認証情報ゼロ**：OWASP 2024/2025 準拠の **PBKDF2-HMAC-SHA256（`600,000` 回）**＋16-byte ランダムソルト、`hmac.compare_digest` と毎回ランダムソルトによるタイミング攻撃緩和、SHA-256 ハッシュ化トークン、`tokens.json` と `user/*.json` 双方の `0600` 権限制御。
- **DoS・HTTP リクエストスマグリング対策**：30 秒ソケットタイムアウト、最大同時接続 Semaphore（`128`）、重複 `Content-Length`／`Transfer-Encoding` 混在の拒否、負の Chunk サイズ・無制限トレーラー遮断、IPv6 `/64`・ユーザー別ログインレート制限と LRU 上限。
- **厳格なユーザー隔離（IDOR 対策）**：`/api/user/{user}`、プライベートデッキ参照・更新、重複タイトル判定、`.apkg` 照合をすべてアカウント単位で隔離し、システム予約語をユーザー名として禁止。
- **安全なパーサー＆インポーター**：標準 `xml.*` 不使用の `safe_xml.py` による XXE 遮断・要素あたり最大 128 属性制限、XLSX 列上限（`16,384`）＆累積展開サイズ制限、`.apkg` SQLite の実 `TABLE` 検証と 15 秒実行タイムアウト、Google シート取得時の全リダイレクト先 DNS IP 検証（SSRF 対策）とヘッダー制御文字除去（CRLF 対策）。

---

## データディレクトリ構成とバックアップ

バックアップ対象はマウント先の `./data` ディレクトリ 1 つだけです：

```text
data/
├── config/
│   └── tokens.json          # ハッシュ化パスワードとトークン（0600）
├── user/
│   └── alice.json           # ユーザーごとの FSRS 進捗・スター・履歴（0600）
├── decks/
│   └── my_custom_deck.json  # カスタムデッキ・トレーニング単語帳
└── audio/
    └── ...                  # 任意のインポート済み音声ファイル
```

1 コマンドでバックアップできます：

```bash
tar -czf selflearner-backup-$(date +%F).tar.gz ./data
```

---

## トラブルシューティング・FAQ

<details>
<summary><b>リバースプロキシ経由で HTTP 403 または Host エラーになる</b></summary>

`docker-compose.yml` の `SELFLEARNER_ALLOWED_HOSTS` に公開ドメイン（`https://` なし）を追加して再起動してください：
```yaml
SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
```

</details>

<details>
<summary><b>公開ドメインの http:// URL が iOS アプリで拒否される</b></summary>

認証情報保護のため、iOS アプリは平文 `http://` をプライベート LAN（`192.168.x.x`、`10.x.x.x`、`172.16–31.x.x`、`*.local`）のみに限定しています。公開ドメインには Caddy / Nginx / Cloudflare Tunnel 等で `https://` を設定してください。

</details>

<details>
<summary><b>Linux / Synology NAS で /data の書き込み権限エラー（Permission denied）が出る</b></summary>

コンテナは非 root UID/GID `10001` で動作します。ホスト側で権限を設定してください：
```bash
sudo chown -R 10001:10001 ./data
```

</details>

---

## テスト実行

```bash
python3 -m unittest discover -s tests -v
```

## ライセンスとプライバシー

- **ライセンス**：MIT License — [LICENSE](LICENSE) をご覧ください。
- **プライバシーポリシー**：広告なし・トラッキングなし・個人情報の収集なし — [PRIVACY.md](PRIVACY.md) をご覧ください。
