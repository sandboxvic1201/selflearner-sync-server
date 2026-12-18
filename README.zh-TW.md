<div align="center">

# SelfLearner Sync Server（自架同步伺服器）

**專為 SelfLearner iOS App 打造的輕量、零依賴 Python 自架同步伺服器。**

[![Python 3.12](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/依賴套件-零外部依賴（純標準函式庫）-10B981)](#功能特色)
[![Docker Ready](https://img.shields.io/badge/Docker-非%20Root%20唯讀強化映像-2496ED?logo=docker&logoColor=white)](#三分鐘快速啟動docker-compose)
[![Security Audited](https://img.shields.io/badge/資安防護-PBKDF2%20600k%20%7C%20跨帳號隔離-6366F1)](#資安防護架構)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](LICENSE)

[English](README.md) · **繁體中文** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

📱 **SelfLearner iOS App 使用教學**：[English](docs/APP_GUIDE.md) · [**繁體中文**](docs/APP_GUIDE.zh-TW.md) · [简体中文](docs/APP_GUIDE.zh-CN.md) · [日本語](docs/APP_GUIDE.ja.md) · [한국어](docs/APP_GUIDE.ko.md)

🔒 **隱私權政策**：[PRIVACY.md（英文／繁體中文）](PRIVACY.md)

<br/>

<img src="docs/images/hero-architecture.jpg" alt="SelfLearner Sync Server 系統架構圖" width="100%"/>

</div>

---

> [!NOTE]
> **一般使用者需要架設這台伺服器嗎？**
> **不需要！** **SelfLearner** iOS App 預設以英文介面內建 **iCloud 同步**、離線 25,000+ 單字庫與 10,000+ 片語庫、免費高品質 Kokoro 語音包，並提供一鍵下載繁中／簡中／日文／韓文雲端語言包，下載即可直接使用。
> 只有當您希望在**家中 Mac、Linux、樹莓派、NAS 或個人 VPS** 上自行掌控學習進度、建立多帳號（家人／讀書會）、管理自訂牌組，或匯入 `.apkg` 字卡套件／Google 試算表時，才需要啟用這套選配伺服器。

---

## 目錄

- [功能特色](#功能特色)
- [三分鐘快速啟動（Docker Compose）](#三分鐘快速啟動docker-compose)
- [在 SelfLearner iOS App 連線設定（圖解步驟）](#在-selflearner-ios-app-連線設定圖解步驟)
- [部署架構選擇（家中區網 vs. 公網 HTTPS）](#部署架構選擇家中區網-vs-公網-https)
- [不使用 Docker（macOS / Linux / 樹莓派直接執行）](#不使用-docker直接執行-python)
- [反向代理 HTTPS 範例（Caddy / Nginx / Cloudflare Tunnel）](#反向代理-https-範例)
- [帳號與密碼管理指令](#帳號與密碼管理指令)
- [環境變數完整說明](#環境變數完整說明)
- [同步流程與 HTTP API 總覽](#同步流程與-http-api-總覽)
- [資安防護架構](#資安防護架構)
- [資料目錄結構與備份方式](#資料目錄結構與備份方式)
- [常見問題排除（FAQ）](#常見問題排除faq)
- [執行測試與授權條款](#執行測試)

---

## 功能特色

| 項目 | 說明 |
|---|---|
| **零外部套件依賴** | 純 Python 3.10+ 標準函式庫實作，無需 `pip install`（僅解析 Zstd 壓縮的 `.apkg` 套件時會用到選配 `zstd` 工具，Docker 映像已預先內建）。 |
| **FSRS / SM-2 雙向合併同步** | 跨 iPhone / iPad 自動合併每張卡片的間隔天數、複習紀錄、星號收藏、每日學習統計與自訂牌組。 |
| **多帳號權限隔離** | 支援多組獨立帳號（例如 `alice`、`bob`），區分 `admin` 與一般 `user` 角色，私人牌組與進度嚴格隔離。 |
| **預設強資安防護** | PBKDF2-HMAC-SHA256（`600,000` 次迭代）、256-bit SHA-256 雜湊 Bearer Token（`0600` 權限）、IPv6 `/64` 與帳號級登入速率限制、Host/Origin 防 DNS Rebinding 與 CSRF、30 秒 Socket 逾時與併發上限、防 SSRF / Zip-Bomb / XXE / CRLF 注入。 |
| **區網直連與反向代理兩用** | 同時相容 `/api/...`（直連）與 `/SelfLearner/api/...`（子路徑代理），無縫整合 Caddy、Nginx 與 Cloudflare Tunnel。 |
| **自訂牌組（CSV / Google 試算表）** | 支援透過本機 CSV/TSV 或 Google 試算表建立／更新自訂牌組（支援純單字自動對應 25,000 字庫或完整 8 欄自訂卡片 — 詳見 [單字清單範例](docs/examples/sample-wordlist.csv)、[完整字卡範例](docs/examples/sample-custom-deck.csv) 與 [App 教學第 7 節](docs/APP_GUIDE.zh-TW.md#7-自訂牌組csv--tsvgoogle-試算表與-apkg-匯入匯出附範例)）。 |
| **強化版 Docker 容器** | 非 root 身分（UID `10001`）、唯讀根檔案系統（`read_only: true`）、`cap_drop: ALL`、`no-new-privileges:true`、`pids_limit: 128` 並內建 `/healthz` 健康檢查。 |

---

## 三分鐘快速啟動（Docker Compose）

<p align="center">
  <img src="docs/images/setup-guide.jpg" alt="三分鐘自架同步伺服器步驟圖" width="100%"/>
</p>

### 步驟 1 — 下載程式碼並啟動容器

```bash
git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server

# 建立資料目錄並設定給容器 UID 10001（Linux / Synology NAS 需要；macOS Docker Desktop 可略過 chown）
mkdir -p data && sudo chown -R 10001:10001 data

docker compose up -d --build
```

> [!TIP]
> **家中 Wi-Fi 區網直連 vs. 公網反向代理的 Port 綁定**
> 為了預設安全性，`docker-compose.yml` 預設綁定 `127.0.0.1:8091:8091`（僅本機可連，適合搭配 Caddy / Nginx / Cloudflare Tunnel）。
> 若您要讓手機**在家中 Wi-Fi 直接連線**（例如 `192.168.1.10:8091`），請將 `docker-compose.yml` 的 `ports:` 改為 `"8091:8091"`，並保持 `SELFLEARNER_ALLOW_PRIVATE_HOSTS: "1"`。

確認伺服器已正常運作：

```bash
curl http://127.0.0.1:8091/healthz
# {"ok": true, "service": "selflearner-sync-server"}
```

### 步驟 2 — 建立帳號並設定密碼

```bash
# 1. 建立使用者帳號（小寫英數字、底線 _ 或連字號 -）
docker compose exec selflearner-sync python3 manage_user.py add alice

# 2. 設定登入密碼（互動輸入，系統以 PBKDF2-HMAC-SHA256 600,000 次雜湊儲存）
docker compose exec -it selflearner-sync python3 manage_user.py set-password alice
```

*（選用）* 若偏好使用靜態 Bearer Token 而非帳號密碼登入：

```bash
docker compose exec selflearner-sync python3 manage_user.py token alice
```

### 步驟 3 — 在 SelfLearner iOS App 連線設定（圖解步驟）

1. 開啟 iPhone 上的 **SelfLearner** → 進入 **設定（Settings）** → 點選 **自架同步伺服器（進階）**。
2. 開啟 **啟用自架同步伺服器** 開關。
3. 輸入您的伺服器網址：
   - **透過 HTTPS 反向代理（推薦，外出也能隨時同步）**：`https://sync.yourdomain.com`
   - **信任的家中 Wi-Fi 區網直連**：`192.168.1.10:8091` *（App 會自動對私網 IP / `.local` 使用 `http://`，對公網網域強制要求 `https://`）*。
4. 輸入步驟 2 建立的 **帳號** 與 **密碼**，點擊 **登入**，接著點 **立即同步**。
5. 可在下方 **同步牌組清單** 自由勾選要同步到此手機的伺服器牌組。

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/ios-server-setup-zh.png" alt="SelfLearner iOS 自架伺服器登入畫面" width="320"/><br/>
      <sub><b>畫面 1：</b>開啟自架同步開關、填入伺服器位址，使用帳號密碼登入（或展開貼上靜態 Token）。</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/ios-server-connected-zh.png" alt="SelfLearner iOS 已連線同步畫面" width="320"/><br/>
      <sub><b>畫面 2：</b>登入成功後即時顯示連線狀態，點擊<b>立即同步</b>並勾選需要同步的牌組。</sub>
    </td>
  </tr>
</table>

---

## 部署架構選擇（家中區網 vs. 公網 HTTPS）

```mermaid
flowchart LR
    iOS["📱 SelfLearner iOS App<br/>(iPhone / iPad)"]

    subgraph LAN["方案 A — 信任的家中 Wi-Fi 區網"]
        direction TB
        L1["HTTP :8091<br/>192.168.x.x / mymac.local"]
        L2["SELFLEARNER_ALLOW_PRIVATE_HOSTS=1<br/>ports: 8091:8091"]
    end

    subgraph PUB["方案 B — 外網隨時同步（推薦 HTTPS）"]
        direction TB
        P1["HTTPS :443<br/>https://sync.yourdomain.com"]
        P2["Caddy / Nginx / Cloudflare Tunnel<br/>TLS 憑證加密"]
        P3["本機回環 127.0.0.1:8091<br/>SELFLEARNER_ALLOWED_HOSTS=sync.yourdomain.com"]
        P1 --> P2 --> P3
    end

    SRV["🐳 SelfLearner Sync Server<br/>純 Python 3.12 · UID 10001<br/>唯讀根檔案系統"]
    VOL[("💾 /data 持久資料夾<br/>user/*.json (0600)<br/>decks/*.json<br/>config/tokens.json (0600)")]

    iOS -->|"家中 Wi-Fi"| L1 --> SRV
    iOS -->|"5G / 外出網路"| P1
    P3 --> SRV
    SRV --> VOL
```

| 使用情境 | 建議 Port 綁定 | `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `SELFLEARNER_ALLOWED_HOSTS` | TLS 加密 |
|---|---|---|---|---|
| **僅在家中 Wi-Fi 同步** | `8091:8091` | `1` | *（留空）* | 選用（受信任區網） |
| **VPS / NAS + 自有網域** | `127.0.0.1:8091:8091` | `0` | `sync.yourdomain.com` | **必備**（Caddy / Nginx） |
| **家中 Mac / NAS + Cloudflare Tunnel** | `127.0.0.1:8091:8091` | `0`（若同時區網直連可設 `1`） | `sync.yourdomain.com` | **自動加密**（並設 `SELFLEARNER_TRUST_CF_HEADER=1`） |

---

## 不使用 Docker（直接執行 Python）

原生支援 **macOS、Ubuntu/Debian、樹莓派（Raspberry Pi）**，只需要 Python 3.10+，不需安裝任何 `pip` 套件。

```bash
# 選用：僅在需要匯入 Zstd 壓縮的 .apkg 字卡套件時才需安裝 zstd
# macOS: brew install zstd   |   Debian/Ubuntu: sudo apt install zstd

git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server

export SELFLEARNER_HOST=127.0.0.1        # 僅在信任區網下才改為 0.0.0.0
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

## 反向代理 HTTPS 範例

若要在外出網路（行動數據／公共 Wi-Fi）使用同步伺服器，**請務必在 `127.0.0.1:8091` 前端加上 HTTPS 反向代理**（iOS App 會主動阻擋非區網的明文 `http://` 連線以保障密碼安全）。

<details open>
<summary><b>方案 1 — Caddy（自動申請 Let's Encrypt 憑證，僅 5 行設定）</b></summary>

```caddy
sync.yourdomain.com {
    reverse_proxy 127.0.0.1:8091 {
        header_up X-Real-IP {remote_host}
    }
}
```

並在 `docker-compose.yml` 設定：
```yaml
SELFLEARNER_ALLOW_PRIVATE_HOSTS: "0"
SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
```

</details>

<details>
<summary><b>方案 2 — Nginx</b></summary>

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
<summary><b>方案 3 — Cloudflare Tunnel（免開路由器防火牆 Port）</b></summary>

1. 在 `cloudflared` ingress 設定中，將 `sync.yourdomain.com` 導向 `http://127.0.0.1:8091`。
2. 在 `docker-compose.yml` 加入：
   ```yaml
   SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
   SELFLEARNER_TRUST_CF_HEADER: "1"
   ```
   *（請**僅在所有對外流量皆經過 Cloudflare Tunnel/Proxy 時**開啟 `SELFLEARNER_TRUST_CF_HEADER=1`，避免來源 IP 標頭遭偽造。）*

</details>

---

## 帳號與密碼管理指令

所有帳號管理皆透過 `manage_user.py` 操作（若使用 Docker，請在指令前加上 `docker compose exec -it selflearner-sync`）：

| 操作 | 指令 |
|---|---|
| 查看所有帳號 | `python3 manage_user.py list` |
| 新增帳號 | `python3 manage_user.py add alice` |
| 設定／重設密碼（自動撤銷舊裝置登入） | `python3 manage_user.py set-password alice` |
| 簽發靜態 Bearer Token | `python3 manage_user.py token alice` |
| 輪替現有 Bearer Token | `python3 manage_user.py token alice --rotate` |
| 刪除帳號 | `python3 manage_user.py remove alice` |

---

## 環境變數完整說明

| 環境變數 | 預設值 | 說明 |
|---|---|---|
| `SELFLEARNER_HOST` | `127.0.0.1` | 監聽位址（Docker 容器內為 `0.0.0.0`）。 |
| `SELFLEARNER_PORT` | `8091` | 監聽 TCP 連接埠。 |
| `SELFLEARNER_DATA_DIR` | 程式目錄（Docker 為 `/data`） | 存放 `user/`、`decks/`、`config/`、`audio/` 的根目錄。 |
| `SELFLEARNER_TOKENS_PATH` | `<DATA_DIR>/config/tokens.json` | 雜湊密碼與 Token 儲存檔路徑（權限 `0600`）。 |
| `SELFLEARNER_AUTH_REQUIRED` | `1` | 強制所有同步／牌組 API 皆須 Bearer 驗證（強烈建議維持 `1`）。 |
| `SELFLEARNER_ADMIN_USERS` | `admin` | 以逗號分隔的管理員帳號清單（可管理帳號與共用牌組）。 |
| `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `0`（Compose 為 `1`） | 允許 RFC1918 區網 IP（`192.168.x.x`、`10.x.x.x`、`172.16–31.x.x`）與 `.local` 主機名。 |
| `SELFLEARNER_ALLOWED_HOSTS` | *（空）* | 透過公網反向代理連線時，填入允許的網域名稱（逗號分隔）。 |
| `SELFLEARNER_TRUSTED_PROXIES` | `127.0.0.1,::1,::ffff:127.0.0.1` | 允許傳遞 `X-Real-IP` / `X-Forwarded-For` 的受信任反向代理來源 IP。 |
| `SELFLEARNER_TRUST_CF_HEADER` | `0` | **僅**在使用 Cloudflare Tunnel/Proxy 時設為 `1`，以讀取 `CF-Connecting-IP`。 |
| `SELFLEARNER_MAX_CONNECTIONS` | `128` | 最大同時連線數上限（超過時直接回傳 `503`，防止執行緒耗盡）。 |

---

## 同步流程與 HTTP API 總覽

```mermaid
sequenceDiagram
    autonumber
    participant App as 📱 SelfLearner iOS
    participant Srv as 🐳 Sync Server
    participant Store as 💾 /data (權限 0600)

    App->>Srv: POST /api/auth/login {username, password}
    Note over Srv: 檢查 Host/Origin 與 IPv6 /64 + 帳號登入速率上限
    Srv->>Store: 讀取 PBKDF2-SHA256 (600k) 密碼雜湊
    Note over Srv: 常數時間比對（帳號不存在亦執行等時隨機鹽雜湊）
    Srv->>Store: 儲存 SHA-256(session_token) (0600)
    Srv-->>App: 200 OK {token, user, role}（存入 iOS Keychain）

    App->>Srv: GET /api/user/{user} (Authorization: Bearer <token>)
    Srv-->>App: 200 OK（gzip JSON：進度、FSRS 間隔、星號、每日統計）
    Note over App: 手機端依時間戳與複習紀錄進行 FSRS 雙向合併
    App->>Srv: PUT /api/user/{user}（上傳合併後狀態）
    Srv->>Store: 原子寫入 user/{user}.json (0600)
    Srv-->>App: 200 OK {updatedAt, cardsCount}

    App->>Srv: GET /api/decks (Authorization: Bearer <token>)
    Srv-->>App: 200 OK（僅回傳共用牌組與該帳號私人牌組）
```

所有 API 皆同時支援 `/api/...` 與 `/SelfLearner/api/...` 前綴：

| Method | 路徑 | 權限 | 用途 |
|---|---|---|---|
| `GET` | `/healthz` | 公開 | 容器健康檢查（回傳 `{"ok": true}`）。 |
| `POST` | `/api/auth/login` | 公開（限速） | 驗證帳號密碼並簽發 256-bit Bearer 工作階段 Token。 |
| `GET` | `/api/auth/me` | Bearer | 確認目前 Token 有效並回傳帳號與角色。 |
| `POST` | `/api/auth/logout` | Bearer | 撤銷目前的裝置工作階段 Token。 |
| `POST` | `/api/auth/password` | Bearer | 變更密碼並自動登出其他舊工作階段。 |
| `GET` / `PUT` | `/api/user/{user}` | 本人或管理員 | 讀取／原子更新個人學習進度、星號與每日紀錄。 |
| `POST` | `/api/user/{user}/reset-progress` | 本人或管理員 | 重設伺服器端的個人學習進度。 |
| `POST` | `/api/user/{user}/import-apkg` | 本人或管理員 | 串流匯入 `.apkg` 字卡與進度（250 MB 上傳／500 MB 解壓上限）。 |
| `GET` | `/api/user/{user}/export-apkg` | 本人或管理員 | 將牌組連同學習進度匯出為 `.apkg` 封裝檔。 |
| `GET` / `POST` | `/api/decks` | Bearer | 列出可見牌組（共用＋個人私人）或建立新牌組。 |
| `GET` / `PUT` / `DELETE` | `/api/decks/{id}` | 依權限 | 讀取、更新或刪除牌組（嚴格檢查擁有者與系統受保護牌組）。 |
| `POST` | `/api/decks/{id}/words` | 擁有者或管理員 | 批次新增單字至自訂牌組。 |
| `POST` | `/api/decks/import-training-list` | Bearer | 從 CSV 或經 SSRF 驗證的 Google 試算表建立訓練牌組。 |
| `GET` / `POST` | `/api/users` | 僅管理員 | 查詢或新增使用者帳號。 |

---

## 資安防護架構

<p align="center">
  <img src="docs/images/security-architecture.jpg" alt="縱深防禦資安架構圖" width="100%"/>
</p>

本伺服器已通過自動化靜態掃描（`gitleaks`、`trufflehog`、`semgrep`、`bandit`、`trivy`）與多模型獨立程式碼審查，內建多層防護：

- **零明文密碼與憑證儲存**：密碼採用符合 OWASP 2024/2025 標準的 **PBKDF2-HMAC-SHA256（`600,000` 次迭代）** 搭配 16-byte 隨機鹽，未知帳號亦執行等時隨機鹽計算防止時序側錄；Token 僅儲存 SHA-256 雜湊值且與個人進度檔一律以 `0600` 權限儲存。
- **防阻斷服務（DoS）與 HTTP 走私防護**：強制 30 秒 Socket 逾時、最大同時連線 Semaphore（預設 `128`）、拒絕重複 `Content-Length` / 混用 `Transfer-Encoding`、阻擋負數 Chunk 大小與無上限 Trailer；登入速率限制同時涵蓋單 IP（IPv6 依 `/64` 網段歸併）、IP+帳號與單帳號全域上限，並設有 LRU 記憶體上限防止記憶體膨脹。
- **嚴格跨帳號隔離（防 IDOR）**：`/api/user/{user}`、私人牌組讀寫、重複標題檢查與 `.apkg` 匯入比對皆依使用者隔離，避免洩漏或覆寫其他帳號的私人牌組，並禁用系統目錄保留字作為帳號名稱。
- **輸入與檔案匯入防禦**：自研無外部 XML 依賴的 `safe_xml.py` 徹底阻擋 XXE 與實體展開並限制單元素屬性數（上限 `128`）；XLSX 解析器限制欄位索引上限（Excel XFD `16,384`）與累計解壓配額；`.apkg` SQLite 匯入前驗證真實 `TABLE`（阻擋惡意遞迴 CTE 檢視表）並掛載 15 秒查詢中斷器；Google 試算表下載器於每次重導向檢查 DNS 解析 IP 防 SSRF，且回應標頭自動清除控制字元防 CRLF 注入。

---

## 資料目錄結構與備份方式

所有需要備份的資料都集中在單一掛載資料夾（Docker 下為 `./data`）：

```text
data/
├── config/
│   └── tokens.json          # 雜湊密碼與 Bearer Token 摘要（權限 0600）
├── user/
│   └── alice.json           # 個人 FSRS 學習進度、星號收藏與每日統計（權限 0600）
├── decks/
│   └── my_custom_deck.json  # 自訂牌組與訓練清單
└── audio/
    └── ...                  # 選用之匯入媒體音檔
```

一行指令即可完成完整備份：

```bash
tar -czf selflearner-backup-$(date +%F).tar.gz ./data
```

---

## 常見問題排除（FAQ）

<details>
<summary><b>透過反向代理連線時，App 顯示 HTTP 403 或 Host 不被允許</b></summary>

請在 `docker-compose.yml` 的 `SELFLEARNER_ALLOWED_HOSTS` 加入您的公網網域（不含 `https://`）：
```yaml
SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
```
存檔後執行 `docker compose up -d` 重新啟動容器即可。

</details>

<details>
<summary><b>iOS App 不接受我輸入的公網 http:// 網址</b></summary>

為了保護您的帳號密碼不在公網明文傳輸，SelfLearner iOS App 僅允許在私網區網位址（`192.168.x.x`、`10.x.x.x`、`172.16–31.x.x`、`*.local`）使用 `http://`；公網網域必須搭配 `https://` 反向代理（Caddy / Nginx / Cloudflare Tunnel）。

</details>

<details>
<summary><b>在 Linux 或 Synology NAS 啟動時出現 /data 權限不足（Permission denied）</b></summary>

容器內預設以非 root UID/GID `10001` 執行，請在主機端先將 `./data` 擁有者改為 `10001:10001`：
```bash
sudo chown -R 10001:10001 ./data
```

</details>

<details>
<summary><b>可以同時開啟 iCloud 同步與自架同步伺服器嗎？</b></summary>

可以，兩者都採用依時間戳與複習次數決定的 FSRS 雙向合併演算法；不過一般建議擇一作為主要同步來源（想要零設定開箱即用請選 iCloud，想要完全自主管理與多帳號功能則選自架伺服器）。

</details>

---

## 執行測試

```bash
python3 -m unittest discover -s tests -v
```

## 授權條款與隱私權政策

- **授權條款**：MIT License — 詳見 [LICENSE](LICENSE)。
- **隱私權政策**：零廣告、零追蹤、不蒐集個人資料 — 詳見 [PRIVACY.md](PRIVACY.md)。
