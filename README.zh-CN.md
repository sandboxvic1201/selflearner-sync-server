<div align="center">

# SelfLearner Sync Server（自托管同步服务器）

**专为 SelfLearner iOS App 打造的轻量、零依赖 Python 自托管同步服务器。**

[![Python 3.12](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/依赖包-零外部依赖（纯标准库）-10B981)](#功能特色)
[![Docker Ready](https://img.shields.io/badge/Docker-非%20Root%20只读强化镜像-2496ED?logo=docker&logoColor=white)](#三分钟快速启动docker-compose)
[![Security Audited](https://img.shields.io/badge/安全防护-PBKDF2%20600k%20%7C%20跨账号隔离-6366F1)](#安全防护架构)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](LICENSE)

[English](README.md) · [繁體中文](README.zh-TW.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md)

📱 **SelfLearner iOS App 使用指南**：[English](docs/APP_GUIDE.md) · [繁體中文](docs/APP_GUIDE.zh-TW.md) · [**简体中文**](docs/APP_GUIDE.zh-CN.md) · [日本語](docs/APP_GUIDE.ja.md) · [한국어](docs/APP_GUIDE.ko.md)

🔒 **隐私政策**：[PRIVACY.md（English / 繁體中文）](PRIVACY.md)

<br/>

<img src="docs/images/hero-architecture.jpg" alt="SelfLearner Sync Server 系统架构图" width="100%"/>

</div>

---

> [!NOTE]
> **普通用户需要搭建这台服务器吗？**
> **不需要！** **SelfLearner** iOS App 默认以英文界面内置 **iCloud 同步**、离线 25,000+ 词库与 10,000+ 短语库、免费高质量 Kokoro 语音包，并支持一键下载繁中／简中／日文／韩文云端语言包，安装即可直接使用。
> 仅当您希望在**家中 Mac、Linux、树莓派、NAS 或个人 VPS** 上自行托管学习进度、建立多账号（家庭／学习小组）、管理自定义牌组，或导入 `.apkg` 卡片包／Google 表格时，才需要部署这款可选服务器。

---

## 目录

- [功能特色](#功能特色)
- [三分钟快速启动（Docker Compose）](#三分钟快速启动docker-compose)
- [在 SelfLearner iOS App 中连接设置（图解步骤）](#在-selflearner-ios-app-中连接设置图解步骤)
- [部署方案选择（家庭局域网 vs. 公网 HTTPS）](#部署方案选择家庭局域网-vs-公网-https)
- [不使用 Docker（直接运行 Python）](#不使用-docker直接运行-python)
- [反向代理 HTTPS 配置示例（Caddy / Nginx / Cloudflare Tunnel）](#反向代理-https-配置示例)
- [用户与密码管理命令](#用户与密码管理命令)
- [环境变量完整说明](#环境变量完整说明)
- [同步流程与 HTTP API 概览](#同步流程与-http-api-概览)
- [安全防护架构](#安全防护架构)
- [数据目录结构与备份方式](#数据目录结构与备份方式)
- [常见问题排查（FAQ）](#常见问题排查faq)
- [运行测试与开源协议](#运行测试)

---

## 功能特色

| 特性 | 说明 |
|---|---|
| **零外部运行依赖** | 纯 Python 3.10+ 标准库实现，无需 `pip install`（仅解析 Zstd 压缩的 `.apkg` 卡片包时会用到可选 `zstd` 命令行工具，Docker 镜像已预装）。 |
| **FSRS / SM-2 双向合并同步** | 跨 iPhone / iPad 自动合并每张卡片的复习间隔、稳定性／难度参数、复习记录、星标收藏、每日统计与自定义牌组。 |
| **多账号权限隔离** | 支持创建多个独立账号（如 `alice`、`bob`），区分 `admin` 管理员与普通 `user` 角色，私有牌组与学习数据严格隔离。 |
| **默认高强度安全防护** | PBKDF2-HMAC-SHA256（`600,000` 次迭代）、256-bit SHA-256 摘要 Bearer Token（`0600` 权限）、IPv6 `/64` 与账号级登录限流、Host/Origin 防 DNS Rebinding 与 CSRF、30 秒 Socket 超时与并发上限、防 SSRF / Zip-Bomb / XXE / CRLF 注入。 |
| **局域网直连与反向代理双支持** | 同时兼容 `/api/...`（直连）与 `/SelfLearner/api/...`（子路径代理），无缝适配 Caddy、Nginx、Traefik 与 Cloudflare Tunnel。 |
| **自定义牌组（CSV / Google 表格）** | 支持通过本地 CSV/TSV 或 Google 表格创建／更新自定义牌组（支持纯单词自动匹配 25,000 词库或完整 8 列自定义卡片 — 详见 [单词清单示例](docs/examples/sample-wordlist.csv)、[完整卡片示例](docs/examples/sample-custom-deck.csv) 与 [App 指南第 7 节](docs/APP_GUIDE.zh-CN.md#7-自定义牌组csv--tsvgoogle-表格与-apkg-导入导出附示例)）。 |
| **安全加固 Docker 容器** | 非 root 用户（UID `10001`）、只读根文件系统（`read_only: true`）、`cap_drop: ALL`、`no-new-privileges:true`、`pids_limit: 128` 并内置 `/healthz` 健康检查。 |

---

## 三分钟快速启动（Docker Compose）

<p align="center">
  <img src="docs/images/setup-guide.jpg" alt="三分钟自托管部署步骤图" width="100%"/>
</p>

### 步骤 1 — 克隆仓库并启动容器

```bash
git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server

# 创建持久化数据目录并赋权给容器 UID 10001（Linux / 群晖 NAS 需要；macOS Docker Desktop 可跳过 chown）
mkdir -p data && sudo chown -R 10001:10001 data

docker compose up -d --build
```

> [!TIP]
> **家庭 Wi-Fi 局域网直连 vs. 公网反向代理端口绑定**
> 为确保默认安全，`docker-compose.yml` 默认仅绑定本机回环 `127.0.0.1:8091:8091`（适合配合 Caddy / Nginx / Cloudflare Tunnel）。
> 如果您需要手机**在家中 Wi-Fi 局域网直接访问**（例如 `192.168.1.10:8091`），请将 `docker-compose.yml` 中的 `ports:` 改为 `"8091:8091"`，并保持 `SELFLEARNER_ALLOW_PRIVATE_HOSTS: "1"`。

验证服务健康状态：

```bash
curl http://127.0.0.1:8091/healthz
# {"ok": true, "service": "selflearner-sync-server"}
```

### 步骤 2 — 创建账号并设置密码

```bash
# 1. 创建用户（小写字母、数字、下划线 _ 或连字符 -）
docker compose exec selflearner-sync python3 manage_user.py add alice

# 2. 设置登录密码（交互式输入，以 PBKDF2-HMAC-SHA256 600,000 次哈希存储）
docker compose exec -it selflearner-sync python3 manage_user.py set-password alice
```

*（可选）* 如偏好使用静态 Bearer Token 而非账号密码登录：

```bash
docker compose exec selflearner-sync python3 manage_user.py token alice
```

### 步骤 3 — 在 SelfLearner iOS App 中连接设置（图解步骤）

1. 打开 iPhone 上的 **SelfLearner** → 进入 **设置（Settings）** → 点击 **自托管同步服务器（高级）**。
2. 打开 **启用自托管同步服务器** 开关。
3. 填写服务器地址：
   - **通过 HTTPS 反向代理（推荐，外出也能随时同步）**：`https://sync.yourdomain.com`
   - **受信任的家庭 Wi-Fi 局域网直连**：`192.168.1.10:8091` *（App 会自动对私网 IP / `.local` 使用 `http://`，对公网域名强制要求 `https://`）*。
4. 输入步骤 2 创建的 **用户名** 与 **密码**，点击 **登录并同步**，接着点击 **立即同步**。
5. 可在下方 **同步牌组列表** 自由勾选需要同步到当前设备的服务器牌组。

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/ios-server-setup-zh-cn.png" alt="SelfLearner iOS 自托管服务器登录界面" width="320"/><br/>
      <sub><b>界面 1：</b>开启自托管同步开关、填写服务器地址，输入账号密码登录（或展开使用同步密钥）。</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/ios-server-connected-zh-cn.png" alt="SelfLearner iOS 已连接同步界面" width="320"/><br/>
      <sub><b>界面 2：</b>登录成功后实时显示连接状态，点击<b>立即同步</b>并选择需要同步的牌组。</sub>
    </td>
  </tr>
</table>

---

## 部署方案选择（家庭局域网 vs. 公网 HTTPS）

```mermaid
flowchart LR
    iOS["📱 SelfLearner iOS App<br/>(iPhone / iPad)"]

    subgraph LAN["方案 A — 受信任的家庭 Wi-Fi 局域网"]
        direction TB
        L1["HTTP :8091<br/>192.168.x.x / mymac.local"]
        L2["SELFLEARNER_ALLOW_PRIVATE_HOSTS=1<br/>ports: 8091:8091"]
    end

    subgraph PUB["方案 B — 外网随时同步（推荐 HTTPS）"]
        direction TB
        P1["HTTPS :443<br/>https://sync.yourdomain.com"]
        P2["Caddy / Nginx / Cloudflare Tunnel<br/>TLS 证书加密"]
        P3["本机回环 127.0.0.1:8091<br/>SELFLEARNER_ALLOWED_HOSTS=sync.yourdomain.com"]
        P1 --> P2 --> P3
    end

    SRV["🐳 SelfLearner Sync Server<br/>纯 Python 3.12 · UID 10001<br/>只读根文件系统"]
    VOL[("💾 /data 持久化目录<br/>user/*.json (0600)<br/>decks/*.json<br/>config/tokens.json (0600)")]

    iOS -->|"家庭 Wi-Fi"| L1 --> SRV
    iOS -->|"5G / 外部网络"| P1
    P3 --> SRV
    SRV --> VOL
```

| 使用场景 | 推荐端口绑定 | `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `SELFLEARNER_ALLOWED_HOSTS` | TLS 加密 |
|---|---|---|---|---|
| **仅在家庭 Wi-Fi 同步** | `8091:8091` | `1` | *（留空）* | 可选（受信任局域网） |
| **VPS / NAS + 自有域名** | `127.0.0.1:8091:8091` | `0` | `sync.yourdomain.com` | **必须**（Caddy / Nginx） |
| **家中 Mac / NAS + Cloudflare Tunnel** | `127.0.0.1:8091:8091` | `0`（若兼顾局域网直连可设 `1`） | `sync.yourdomain.com` | **自动加密**（并设 `SELFLEARNER_TRUST_CF_HEADER=1`） |

---

## 不使用 Docker（直接运行 Python）

原生支持 **macOS、Ubuntu/Debian、树莓派（Raspberry Pi）**，仅需 Python 3.10+，无需安装任何 `pip` 包。

```bash
# 可选：仅在需要导入 Zstd 压缩的 .apkg 卡片包时才需安装 zstd
# macOS: brew install zstd   |   Debian/Ubuntu: sudo apt install zstd

git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server

export SELFLEARNER_HOST=127.0.0.1        # 仅在受信任局域网下才改为 0.0.0.0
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

## 反向代理 HTTPS 配置示例

若需在移动数据或外部网络下使用同步服务器，**请务必在 `127.0.0.1:8091` 前端配置 HTTPS 反向代理**（iOS App 会主动拒绝非局域网的明文 `http://` 地址以保护账号安全）。

<details open>
<summary><b>方案 1 — Caddy（自动申请 Let's Encrypt 证书，仅 5 行）</b></summary>

```caddy
sync.yourdomain.com {
    reverse_proxy 127.0.0.1:8091 {
        header_up X-Real-IP {remote_host}
    }
}
```

并在 `docker-compose.yml` 中配置：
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
<summary><b>方案 3 — Cloudflare Tunnel（无需在路由器开放端口）</b></summary>

1. 在 `cloudflared` ingress 配置中，将 `sync.yourdomain.com` 转发到 `http://127.0.0.1:8091`。
2. 在 `docker-compose.yml` 中设置：
   ```yaml
   SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
   SELFLEARNER_TRUST_CF_HEADER: "1"
   ```
   *（仅当全部公网流量均经过 Cloudflare Tunnel/Proxy 时才开启 `SELFLEARNER_TRUST_CF_HEADER=1`，防止客户端伪造 `CF-Connecting-IP`。）*

</details>

---

## 用户与密码管理命令

所有账号操作均通过 `manage_user.py` 完成（Docker 环境请在命令前加 `docker compose exec -it selflearner-sync`）：

| 操作 | 命令 |
|---|---|
| 列出所有用户 | `python3 manage_user.py list` |
| 创建新用户 | `python3 manage_user.py add alice` |
| 设置／重置密码（自动撤销旧会话） | `python3 manage_user.py set-password alice` |
| 签发静态 Bearer Token | `python3 manage_user.py token alice` |
| 轮换现有 Bearer Token | `python3 manage_user.py token alice --rotate` |
| 删除用户 | `python3 manage_user.py remove alice` |

---

## 环境变量完整说明

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `SELFLEARNER_HOST` | `127.0.0.1` | 监听地址（Docker 容器内为 `0.0.0.0`）。 |
| `SELFLEARNER_PORT` | `8091` | 监听 TCP 端口。 |
| `SELFLEARNER_DATA_DIR` | 脚本目录（Docker 为 `/data`） | 存放 `user/`、`decks/`、`config/`、`audio/` 的根目录。 |
| `SELFLEARNER_TOKENS_PATH` | `<DATA_DIR>/config/tokens.json` | 哈希密码与 Token 存储文件路径（权限 `0600`）。 |
| `SELFLEARNER_AUTH_REQUIRED` | `1` | 强制所有同步／牌组 API 需要 Bearer 鉴权（强烈建议保持 `1`）。 |
| `SELFLEARNER_ADMIN_USERS` | `admin` | 逗号分隔的管理员用户名列表（可管理用户与共享牌组）。 |
| `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `0`（Compose 为 `1`） | 允许 RFC1918 私网 IP（`192.168.x.x`、`10.x.x.x`、`172.16–31.x.x`）与 `.local` 主机名。 |
| `SELFLEARNER_ALLOWED_HOSTS` | *（空）* | 通过公网反向代理访问时，填入允许的域名（逗号分隔）。 |
| `SELFLEARNER_TRUSTED_PROXIES` | `127.0.0.1,::1,::ffff:127.0.0.1` | 允许透传 `X-Real-IP` / `X-Forwarded-For` 的受信任代理来源 IP。 |
| `SELFLEARNER_TRUST_CF_HEADER` | `0` | **仅**在 Cloudflare Tunnel/Proxy 后方时设为 `1`，以信任 `CF-Connecting-IP`。 |
| `SELFLEARNER_MAX_CONNECTIONS` | `128` | 最大并发连接数上限（超限时返回 `503`，防止线程耗尽）。 |

---

## 同步流程与 HTTP API 概览

```mermaid
sequenceDiagram
    autonumber
    participant App as 📱 SelfLearner iOS
    participant Srv as 🐳 Sync Server
    participant Store as 💾 /data (权限 0600)

    App->>Srv: POST /api/auth/login {username, password}
    Note over Srv: 校验 Host/Origin 与 IPv6 /64 + 账号级登录限流
    Srv->>Store: 读取 PBKDF2-SHA256 (600k) 密码哈希
    Note over Srv: 常量时间校验（未知账号执行等时随机盐哈希）
    Srv->>Store: 保存 SHA-256(session_token) (0600)
    Srv-->>App: 200 OK {token, user, role}（存入 iOS 钥匙串 Keychain）

    App->>Srv: GET /api/user/{user} (Authorization: Bearer <token>)
    Srv-->>App: 200 OK（gzip JSON：进度、FSRS 间隔、星标、每日统计）
    Note over App: 客户端按时间戳与复习次数进行 FSRS 双向确定性合并
    App->>Srv: PUT /api/user/{user}（上传合并后的状态）
    Srv->>Store: 原子写入 user/{user}.json (0600)
    Srv-->>App: 200 OK {updatedAt, cardsCount}

    App->>Srv: GET /api/decks (Authorization: Bearer <token>)
    Srv-->>App: 200 OK（仅返回共享牌组与当前用户的私有牌组）
```

所有接口同时支持 `/api/...` 与 `/SelfLearner/api/...` 路径前缀：

| Method | 路径 | 权限 | 说明 |
|---|---|---|---|
| `GET` | `/healthz` | 公开 | 容器健康检查（返回 `{"ok": true}`）。 |
| `POST` | `/api/auth/login` | 公开（限流） | 校验用户名与密码并签发 256-bit Bearer 会话 Token。 |
| `GET` | `/api/auth/me` | Bearer | 验证当前 Token 并返回用户信息与角色。 |
| `POST` | `/api/auth/logout` | Bearer | 撤销当前设备会话 Token。 |
| `POST` | `/api/auth/password` | Bearer | 修改密码并自动注销旧设备会话。 |
| `GET` / `PUT` | `/api/user/{user}` | 本人或管理员 | 读取／原子保存个人学习进度、星标与每日统计。 |
| `POST` | `/api/user/{user}/reset-progress` | 本人或管理员 | 重置服务器端的个人学习进度。 |
| `POST` | `/api/user/{user}/import-apkg` | 本人或管理员 | 流式导入 `.apkg` 卡片与进度（250 MB 上传／500 MB 解压上限）。 |
| `GET` | `/api/user/{user}/export-apkg` | 本人或管理员 | 将牌组及学习进度导出为 `.apkg` 卡片包。 |
| `GET` / `POST` | `/api/decks` | Bearer | 列出可见牌组（共享＋个人私有）或创建新牌组。 |
| `GET` / `PUT` / `DELETE` | `/api/decks/{id}` | 按权限 | 读取、更新或删除牌组（严格校验归属权与受保护系统牌组）。 |
| `POST` | `/api/decks/{id}/words` | 所有者或管理员 | 批量向自定义牌组添加单词。 |
| `POST` | `/api/decks/import-training-list` | Bearer | 从 CSV 或经 SSRF 校验的 Google 表格创建训练牌组。 |
| `GET` / `POST` | `/api/users` | 仅管理员 | 列出或创建用户账号。 |

---

## 安全防护架构

<p align="center">
  <img src="docs/images/security-architecture.jpg" alt="纵深防御安全架构图" width="100%"/>
</p>

本服务已通过自动化静态安全扫描（`gitleaks`、`trufflehog`、`semgrep`、`bandit`、`trivy`）及多模型代码审计，具备多层纵深防御：

- **零明文凭据存储**：密码使用符合 OWASP 2024/2025 标准的 **PBKDF2-HMAC-SHA256（`600,000` 次迭代）** 与 16-byte 随机盐，未知账号同样执行等时随机盐计算防范时序攻击；Token 仅持久化 SHA-256 摘要，并与用户进度文件统一采用 `0600` 权限。
- **防 DoS 与 HTTP 走私**：强制 30 秒 Socket 超时与最大并发 Semaphore（默认 `128`）；拒绝重复 `Content-Length`、混用 `Transfer-Encoding`、负数 Chunk 长度与无限 Trailer；登录限流同时覆盖单 IP（IPv6 按 `/64` 聚合）、IP+账号及单账号全局上限，并以 LRU 限制内存占用。
- **跨用户严格隔离（防 IDOR）**：`/api/user/{user}`、私有牌组读写、重名检测及 `.apkg` 匹配均按用户隔离，禁止注册系统目录保留字作为用户名。
- **输入与导入安全**：自研无外部 XML 依赖的 `safe_xml.py` 彻底阻止 XXE / 实体扩展并限制单元素属性数（上限 `128`）；XLSX 解析器限制最大列索引（Excel XFD `16,384`）及累计解压配额；`.apkg` SQLite 导入前验证真实 `TABLE`（阻止恶意递归 CTE 视图）并挂载 15 秒查询超时中断；Google 表格抓取器在每次重定向验证 DNS 解析 IP 防 SSRF，响应头过滤控制字符防 CRLF 注入。

---

## 数据目录结构与备份方式

所有需要备份的数据都位于单一持久化目录（Docker 下为 `./data`）：

```text
data/
├── config/
│   └── tokens.json          # 哈希密码与 Bearer Token 摘要（权限 0600）
├── user/
│   └── alice.json           # 个人 FSRS 学习进度、星标与每日统计（权限 0600）
├── decks/
│   └── my_custom_deck.json  # 自定义牌组与训练词单
└── audio/
    └── ...                  # 可选的导入媒体音频文件
```

一行命令即可打包完整备份：

```bash
tar -czf selflearner-backup-$(date +%F).tar.gz ./data
```

---

## 常见问题排查（FAQ）

<details>
<summary><b>通过反向代理连接时，App 提示 HTTP 403 或 Host 不被允许</b></summary>

请在 `docker-compose.yml` 的 `SELFLEARNER_ALLOWED_HOSTS` 中添加您的公网域名（不含 `https://`）：
```yaml
SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
```
保存后运行 `docker compose up -d` 重启容器。

</details>

<details>
<summary><b>iOS App 拒绝我输入的公网 http:// 地址</b></summary>

为防止账号密码在公网明文传输，SelfLearner iOS App 仅允许对私网局域网地址（`192.168.x.x`、`10.x.x.x`、`172.16–31.x.x`、`*.local`）使用 `http://`；公网域名必须通过 `https://` 反向代理访问（Caddy / Nginx / Cloudflare Tunnel）。

</details>

<details>
<summary><b>在 Linux 或群晖 NAS 上启动时报 /data 权限不足（Permission denied）</b></summary>

容器默认以非 root UID/GID `10001` 运行，请在宿主机将 `./data` 所有者修改为 `10001:10001`：
```bash
sudo chown -R 10001:10001 ./data
```

</details>

<details>
<summary><b>可以同时开启 iCloud 同步和自托管同步服务器吗？</b></summary>

可以，两者均按时间戳与复习次数进行 FSRS 确定性合并；日常建议选定一个主力同步后端（开箱即用选 iCloud，完全自主托管或多账号协作选自托管服务器）。

</details>

---

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```

## 开源协议与隐私政策

- **开源协议**：MIT License — 详见 [LICENSE](LICENSE)。
- **隐私政策**：零广告、零追踪、不收集个人数据 — 详见 [PRIVACY.md](PRIVACY.md)。
