<div align="center">

# SelfLearner Sync Server（셀프 호스팅 동기화 서버）

**SelfLearner iOS 앱을 위한 가볍고 외부 의존성이 없는 Python 셀프 호스팅 동기화 서버입니다.**

[![Python 3.12](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/의존성-제로（표준%20라이브러리만%20사용）-10B981)](#주요-기능)
[![Docker Ready](https://img.shields.io/badge/Docker-Non--Root%20읽기%20전용%20강화-2496ED?logo=docker&logoColor=white)](#3분-빠른-시작docker-compose)
[![Security Audited](https://img.shields.io/badge/보안-PBKDF2%20600k%20%7C%20계정별%20격리-6366F1)](#보안-아키텍처)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](LICENSE)

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · **한국어**

📱 **SelfLearner iOS 앱 사용 가이드**：[English](docs/APP_GUIDE.md) · [繁體中文](docs/APP_GUIDE.zh-TW.md) · [简体中文](docs/APP_GUIDE.zh-CN.md) · [日本語](docs/APP_GUIDE.ja.md) · [**한국어**](docs/APP_GUIDE.ko.md)

🔒 **개인정보 처리방침**：[PRIVACY.md（English / 繁體中文）](PRIVACY.md)

<br/>

<img src="docs/images/hero-architecture.jpg" alt="SelfLearner Sync Server 아키텍처 다이어그램" width="100%"/>

</div>

---

> [!NOTE]
> **일반 사용자도 이 서버를 설치해야 하나요?**
> **아니요, 필요하지 않습니다!** **SelfLearner** iOS 앱은 기본 영어 UI와 함께 **iCloud 동기화**, 오프라인 25,000+ 영단어 및 10,000+ 구문 데이터베이스, 무료 고음질 Kokoro 음성 팩, 원탭으로 내려받는 번체·간체 중국어·일본어·한국어 클라우드 언어 팩을 제공하여 설치 즉시 사용할 수 있습니다.
> 이 서버는 **가정용 Mac, Linux, 라즈베리 파이, NAS 또는 개인 VPS**에서 학습 기록을 직접 보관하거나, 가족/스터디용 다중 계정, 사용자 지정 덱, `.apkg` 패키지 및 Google 스프레드시트 가져오기를 원하는 고급 사용자를 위한 선택 기능입니다.

---

## 목차

- [주요 기능](#주요-기능)
- [3분 빠른 시작（Docker Compose）](#3분-빠른-시작docker-compose)
- [SelfLearner iOS 앱 연결 가이드（스크린샷）](#selflearner-ios-앱-연결-가이드스크린샷)
- [배포 구성（가정용 LAN vs. 공용 HTTPS）](#배포-구성가정용-lan-vs-공용-https)
- [Docker 없이 실행하기（Python 직접 실행）](#docker-없이-실행하기)
- [리버스 프록시 HTTPS 설정 예시（Caddy / Nginx / Cloudflare Tunnel）](#리버스-프록시-https-설정-예시)
- [계정 및 비밀번호 관리 CLI](#계정-및-비밀번호-관리-cli)
- [환경 변수 안내](#환경-변수-안내)
- [동기화 프로토콜 및 HTTP API 개요](#동기화-프로토콜-및-http-api-개요)
- [보안 아키텍처](#보안-아키텍처)
- [데이터 디렉터리 구조 및 백업](#데이터-디렉터리-구조-및-백업)
- [문제 해결 및 FAQ](#문제-해결-및-faq)
- [테스트 실행 및 라이선스](#테스트-실행)

---

## 주요 기능

| 항목 | 설명 |
|---|---|
| **외부 런타임 의존성 제로** | 순수 Python 3.10+ 표준 라이브러리로 동작하며 `pip install`이 필요 없습니다（Zstd 압축 `.apkg` 해제 시에만 선택적 `zstd` CLI 사용, Docker 이미지 기본 포함）. |
| **FSRS / SM-2 양방향 동기화** | 여러 iPhone / iPad 기기 간 카드별 복습 간격, 별표(즐겨찾기), 일별 학습 기록, 사용자 지정 덱을 결정론적으로 병합합니다. |
| **다중 사용자 권한 격리** | 개별 계정（`alice`, `bob` 등）과 `admin` / `user` 역할을 분리하여 비공개 덱과 학습 진도를 철저히 격리합니다. |
| **강력한 기본 보안 설계** | PBKDF2-HMAC-SHA256（`600,000`회）, 256-bit SHA-256 해시 Bearer 토큰（`0600` 권한）, IPv6 `/64` 및 계정별 로그인 속도 제한, Host/Origin DNS 리바인딩·CSRF 방어, 30초 소켓 타임아웃 및 동시 연결 제한, SSRF / Zip-Bomb / XXE / CRLF 방어를 내장했습니다. |
| **LAN 직결 및 리버스 프록시 호환** | `/api/...`（직접 연결）와 `/SelfLearner/api/...`（하위 경로 프록시）를 모두 지원하여 Caddy, Nginx, Cloudflare Tunnel과 매끄럽게 연동됩니다. |
| **사용자 지정 덱（CSV / Google 시트）** | 로컬 CSV/TSV 또는 Google 스프레드시트로 나만의 덱 생성·갱신（25,000 단어 사전 자동 매칭 또는 8열 전체 사용자 정의 카드 지원 — [단어 목록 예제](docs/examples/sample-wordlist.csv)·[전체 카드 예제](docs/examples/sample-custom-deck.csv)·[앱 가이드 §7](docs/APP_GUIDE.ko.md#7-사용자-지정-덱csv--tsv--google-스프레드시트--apkg-가져오기내보내기예제-포함)）. |
| **보안 강화 Docker 컨테이너** | Non-root UID `10001`, 읽기 전용 루트 FS（`read_only: true`）, `cap_drop: ALL`, `no-new-privileges:true`, `pids_limit: 128`, 내장 `/healthz` 헬스체크. |

---

## 3분 빠른 시작（Docker Compose）

<p align="center">
  <img src="docs/images/setup-guide.jpg" alt="3분 셀프 호스팅 설치 가이드" width="100%"/>
</p>

### 1단계 — 저장소 복제 및 컨테이너 실행

```bash
git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server

# 영구 데이터 디렉터리 생성 및 UID 10001 권한 설정（Linux / NAS 필요, macOS Docker Desktop은 생략 가능）
mkdir -p data && sudo chown -R 10001:10001 data

docker compose up -d --build
```

> [!TIP]
> **가정용 Wi-Fi LAN 직결 vs. 리버스 프록시 포트 바인딩**
> 기본 보안을 위해 `docker-compose.yml`은 `127.0.0.1:8091:8091`（로컬 루프백 전용）에 바인딩됩니다.
> 집 Wi-Fi에서 iPhone으로 **직접 연결**（예: `192.168.1.10:8091`）하려면 `docker-compose.yml`의 `ports:`를 `"8091:8091"`로 변경하고 `SELFLEARNER_ALLOW_PRIVATE_HOSTS: "1"`을 유지하세요.

정상 동작 확인：

```bash
curl http://127.0.0.1:8091/healthz
# {"ok": true, "service": "selflearner-sync-server"}
```

### 2단계 — 사용자 계정 생성 및 비밀번호 설정

```bash
# 1. 사용자 계정 생성（영문 소문자, 숫자, _ 또는 -）
docker compose exec selflearner-sync python3 manage_user.py add alice

# 2. 로그인 비밀번호 설정（대화형 입력, PBKDF2-HMAC-SHA256 600,000회 해시 저장）
docker compose exec -it selflearner-sync python3 manage_user.py set-password alice
```

*（선택）* 비밀번호 대신 정적 Bearer 토큰 로그인을 선호하는 경우：

```bash
docker compose exec selflearner-sync python3 manage_user.py token alice
```

### 3단계 — SelfLearner iOS 앱 연결 가이드（스크린샷）

1. iPhone에서 **SelfLearner** 열기 → **설정（Settings）** → **셀프 호스팅 동기화 서버（고급）** 로 이동합니다.
2. **셀프 호스팅 동기화 서버 사용** 스위치를 **ON**으로 켭니다.
3. 서버 주소를 입력합니다：
   - **HTTPS 리버스 프록시 사용（외부에서도 동기화 가능, 권장）**：`https://sync.yourdomain.com`
   - **신뢰할 수 있는 가정용 Wi-Fi LAN 직결**：`192.168.1.10:8091` *（사설 IP / `.local`은 자동으로 `http://`를 사용하며, 공용 도메인은 `https://`만 허용됩니다）*。
4. 2단계에서 만든 **사용자 이름**과 **비밀번호**로 **로그인 및 동기화**를 누른 뒤 **지금 동기화**를 탭합니다.
5. 아래 **서버 덱 선택**에서 기기에 동기화할 덱을 자유롭게 체크할 수 있습니다.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/ios-server-setup-ko.png" alt="SelfLearner iOS 셀프 호스팅 서버 로그인 화면" width="320"/><br/>
      <sub><b>화면 1：</b>서버 동기화를 켜고 주소와 계정 정보를 입력해 로그인합니다（정적 토큰 입력도 지원）.</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/ios-server-connected-ko.png" alt="SelfLearner iOS 동기화 연결 완료 화면" width="320"/><br/>
      <sub><b>화면 2：</b>로그인 완료 후 연결 상태를 확인하고 <b>지금 동기화</b> 및 동기화할 덱을 선택합니다.</sub>
    </td>
  </tr>
</table>

---

## 배포 구성（가정용 LAN vs. 공용 HTTPS）

```mermaid
flowchart LR
    iOS["📱 SelfLearner iOS App<br/>(iPhone / iPad)"]

    subgraph LAN["옵션 A — 신뢰할 수 있는 가정용 Wi-Fi LAN"]
        direction TB
        L1["HTTP :8091<br/>192.168.x.x / mymac.local"]
        L2["SELFLEARNER_ALLOW_PRIVATE_HOSTS=1<br/>ports: 8091:8091"]
    end

    subgraph PUB["옵션 B — 외부 인터넷 동기화（HTTPS 권장）"]
        direction TB
        P1["HTTPS :443<br/>https://sync.yourdomain.com"]
        P2["Caddy / Nginx / Cloudflare Tunnel<br/>TLS 암호화 종단"]
        P3["로컬 127.0.0.1:8091<br/>SELFLEARNER_ALLOWED_HOSTS=sync.yourdomain.com"]
        P1 --> P2 --> P3
    end

    SRV["🐳 SelfLearner Sync Server<br/>Pure Python 3.12 · UID 10001<br/>Read-Only RootFS"]
    VOL[("💾 /data 볼륨<br/>user/*.json (0600)<br/>decks/*.json<br/>config/tokens.json (0600)")]

    iOS -->|"가정용 Wi-Fi"| L1 --> SRV
    iOS -->|"5G / 외부 네트워크"| P1
    P3 --> SRV
    SRV --> VOL
```

| 운영 환경 | 권장 포트 바인딩 | `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `SELFLEARNER_ALLOWED_HOSTS` | TLS 암호화 |
|---|---|---|---|---|
| **가정용 Wi-Fi 전용** | `8091:8091` | `1` | *（비워둠）* | 선택（신뢰 LAN） |
| **VPS / NAS + 개인 도메인** | `127.0.0.1:8091:8091` | `0` | `sync.yourdomain.com` | **필수**（Caddy / Nginx） |
| **Mac / NAS + Cloudflare Tunnel** | `127.0.0.1:8091:8091` | `0`（LAN 병행 시 `1`） | `sync.yourdomain.com` | **자동 암호화**（`SELFLEARNER_TRUST_CF_HEADER=1`） |

---

## Docker 없이 실행하기

**macOS, Ubuntu/Debian, 라즈베리 파이**의 Python 3.10+ 환경에서 `pip install` 없이 바로 실행됩니다.

```bash
# 선택 사항: Zstd 압축 .apkg 가져오기가 필요할 때만 zstd 설치
# macOS: brew install zstd   |   Debian/Ubuntu: sudo apt install zstd

git clone https://github.com/sandboxvic1201/selflearner-sync-server.git
cd selflearner-sync-server

export SELFLEARNER_HOST=127.0.0.1        # 신뢰 LAN에서만 0.0.0.0 사용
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

## 리버스 프록시 HTTPS 설정 예시

외부 네트워크에서 접속할 때는 반드시 `127.0.0.1:8091` 앞단에 HTTPS 리버스 프록시를 두어야 합니다（iOS 앱은 공용 도메인에 대한 평문 `http://`를 차단합니다）.

<details open>
<summary><b>방법 1 — Caddy（Let's Encrypt 자동 인증서, 5줄 구성）</b></summary>

```caddy
sync.yourdomain.com {
    reverse_proxy 127.0.0.1:8091 {
        header_up X-Real-IP {remote_host}
    }
}
```

`docker-compose.yml` 설정：
```yaml
SELFLEARNER_ALLOW_PRIVATE_HOSTS: "0"
SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
```

</details>

<details>
<summary><b>방법 2 — Nginx</b></summary>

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
<summary><b>방법 3 — Cloudflare Tunnel（공유기 포트 포워딩 불필요）</b></summary>

1. `cloudflared` ingress 설정에서 `sync.yourdomain.com`을 `http://127.0.0.1:8091`로 연결합니다.
2. `docker-compose.yml`에 추가：
   ```yaml
   SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
   SELFLEARNER_TRUST_CF_HEADER: "1"
   ```
   *（`SELFLEARNER_TRUST_CF_HEADER=1`은 **모든 외부 트래픽이 Cloudflare Tunnel/Proxy만 거치는 경우**에만 활성화하세요.）*

</details>

---

## 계정 및 비밀번호 관리 CLI

Docker 사용 시 명령어 앞에 `docker compose exec -it selflearner-sync`를 붙여 실행합니다：

| 작업 | 명령어 |
|---|---|
| 사용자 목록 조회 | `python3 manage_user.py list` |
| 새 사용자 추가 | `python3 manage_user.py add alice` |
| 비밀번호 설정/변경（기존 세션 폐기） | `python3 manage_user.py set-password alice` |
| 정적 Bearer 토큰 발급 | `python3 manage_user.py token alice` |
| Bearer 토큰 재발급（로테이션） | `python3 manage_user.py token alice --rotate` |
| 사용자 삭제 | `python3 manage_user.py remove alice` |

---

## 환경 변수 안내

| 변수명 | 기본값 | 설명 |
|---|---|---|
| `SELFLEARNER_HOST` | `127.0.0.1` | 바인드 주소（Docker 내부는 `0.0.0.0`）. |
| `SELFLEARNER_PORT` | `8091` | 수신 TCP 포트. |
| `SELFLEARNER_DATA_DIR` | 스크립트 경로（Docker `/data`） | `user/`, `decks/`, `config/`, `audio/` 영구 저장 루트. |
| `SELFLEARNER_TOKENS_PATH` | `<DATA_DIR>/config/tokens.json` | 해시 비밀번호 및 토큰 저장소（`0600`）. |
| `SELFLEARNER_AUTH_REQUIRED` | `1` | 모든 동기화/덱 API에 Bearer 인증 강제（`1` 강력 권장）. |
| `SELFLEARNER_ADMIN_USERS` | `admin` | 쉼표로 구분된 관리자 계정 목록. |
| `SELFLEARNER_ALLOW_PRIVATE_HOSTS` | `0`（Compose `1`） | RFC1918 사설 IP 및 `.local` 호스트 허용. |
| `SELFLEARNER_ALLOWED_HOSTS` | *（비어있음）* | 리버스 프록시 공용 도메인 허용 목록（쉼표 구분）. |
| `SELFLEARNER_TRUSTED_PROXIES` | `127.0.0.1,::1,::ffff:127.0.0.1` | `X-Real-IP` / `X-Forwarded-For` 헤더를 신뢰할 프록시 IP. |
| `SELFLEARNER_TRUST_CF_HEADER` | `0` | Cloudflare Tunnel/Proxy 환경에서만 `1`로 설정해 `CF-Connecting-IP` 사용. |
| `SELFLEARNER_MAX_CONNECTIONS` | `128` | 최대 동시 연결 수（초과 시 `503` 반환으로 스레드 고갈 방지）. |

---

## 동기화 프로토콜 및 HTTP API 개요

```mermaid
sequenceDiagram
    autonumber
    participant App as 📱 SelfLearner iOS
    participant Srv as 🐳 Sync Server
    participant Store as 💾 /data (0600)

    App->>Srv: POST /api/auth/login {username, password}
    Note over Srv: Host/Origin 검사 + IPv6 /64·계정별 로그인 속도 제한
    Srv->>Store: PBKDF2-SHA256 (600k) 해시 조회
    Note over Srv: 상수 시간 비교（미등록 계정도 랜덤 솔트로 동일 시간 처리）
    Srv->>Store: SHA-256(session_token) 저장 (0600)
    Srv-->>App: 200 OK {token, user, role}（iOS Keychain 안전 보관）

    App->>Srv: GET /api/user/{user} (Authorization: Bearer <token>)
    Srv-->>App: 200 OK（gzip JSON: 진도, FSRS 간격, 별표, 일별 기록）
    Note over App: 기기에서 타임스탬프와 복습 횟수 기준 양방향 병합
    App->>Srv: PUT /api/user/{user}（병합 결과 업로드）
    Srv->>Store: user/{user}.json 원자적 저장 (0600)
    Srv-->>App: 200 OK {updatedAt, cardsCount}

    App->>Srv: GET /api/decks (Authorization: Bearer <token>)
    Srv-->>App: 200 OK（공유 덱 + 본인 비공개 덱만 반환）
```

모든 엔드포인트는 `/api/...`와 `/SelfLearner/api/...`를 모두 지원합니다：

| Method | 엔드포인트 | 인증 | 설명 |
|---|---|---|---|
| `GET` | `/healthz` | 공개 | 컨테이너 헬스체크（`{"ok": true}`）. |
| `POST` | `/api/auth/login` | 공개（속도 제한） | 비밀번호 검증 및 256-bit Bearer 세션 토큰 발급. |
| `GET` | `/api/auth/me` | Bearer | 현재 세션 토큰 유효성 및 역할 조회. |
| `POST` | `/api/auth/logout` | Bearer | 현재 기기 세션 토큰 즉시 폐기. |
| `POST` | `/api/auth/password` | Bearer | 비밀번호 변경 및 기존 세션 일괄 무효화. |
| `GET` / `PUT` | `/api/user/{user}` | 본인 또는 관리자 | 학습 진도, FSRS 카드, 별표, 일별 통계 조회/저장. |
| `POST` | `/api/user/{user}/reset-progress` | 본인 또는 관리자 | 서버 측 개인 학습 진도 초기화. |
| `POST` | `/api/user/{user}/import-apkg` | 본인 또는 관리자 | `.apkg` 덱·진도 스트리밍 가져오기（250 MB 업로드 / 500 MB 해제 제한）. |
| `GET` | `/api/user/{user}/export-apkg` | 본인 또는 관리자 | 진도 포함 `.apkg` 패키지 내보내기. |
| `GET` / `POST` | `/api/decks` | Bearer | 접근 가능한 덱 목록 조회 또는 새 덱 생성. |
| `GET` / `PUT` / `DELETE` | `/api/decks/{id}` | 권한별 | 덱 조회/수정/삭제（소유권 및 시스템 보호 덱 검증）. |
| `POST` | `/api/decks/{id}/words` | 소유자 또는 관리자 | 사용자 지정 덱에 단어 일괄 추가. |
| `POST` | `/api/decks/import-training-list` | Bearer | CSV 또는 SSRF 검증된 Google 스프레드시트로 덱 생성. |
| `GET` / `POST` | `/api/users` | 관리자 전용 | 사용자 목록 조회 및 계정 생성. |

---

## 보안 아키텍처

<p align="center">
  <img src="docs/images/security-architecture.jpg" alt="심층 방어 보안 아키텍처" width="100%"/>
</p>

자동화 정적 분석 도구（`gitleaks`, `trufflehog`, `semgrep`, `bandit`, `trivy`）와 다중 모델 코드 감사를 통과했습니다：

- **평문 자격 증명 제로**：OWASP 2024/2025 기준 **PBKDF2-HMAC-SHA256（`600,000`회）** 및 16-byte 랜덤 솔트, 미등록 계정 타이밍 공격 완화（매 호출 랜덤 솔트）, SHA-256 해시 토큰, `tokens.json` 및 `user/*.json` 모두 `0600` 권한 적용.
- **DoS 및 HTTP 스머글링 방어**：30초 소켓 타임아웃, 최대 동시 연결 Semaphore（`128`）, 중복 `Content-Length` 및 혼합 `Transfer-Encoding` 차단, 음수 청크 크기·무제한 트레일러 차단, IPv6 `/64`·계정별 로그인 속도 제한 및 LRU 메모리 상한.
- **사용자별 철저한 격리（IDOR 방어）**：`/api/user/{user}`, 비공개 덱 접근/수정, 중복 제목 검사 및 `.apkg` 매칭을 모두 사용자별로 격리하며 시스템 예약어는 계정 이름으로 등록할 수 없습니다.
- **안전한 파서 및 임포터**：표준 `xml.*` 없는 `safe_xml.py`로 XXE 원천 차단 및 요소당 최대 128개 속성 제한, XLSX 열 인덱스 상한（`16,384`）및 누적 해제 용량 제한, `.apkg` SQLite 실제 `TABLE` 검증과 15초 쿼리 타임아웃, Google 시트 리다이렉트마다 DNS IP 검증（SSRF 방어）및 응답 헤더 제어 문자 제거（CRLF 방어）.

---

## 데이터 디렉터리 구조 및 백업

백업이 필요한 모든 데이터는 단일 볼륨（Docker 기준 `./data`）에 저장됩니다：

```text
data/
├── config/
│   └── tokens.json          # 해시 비밀번호 및 토큰 요약（0600）
├── user/
│   └── alice.json           # 사용자별 FSRS 진도, 별표, 일별 기록（0600）
├── decks/
│   └── my_custom_deck.json  # 사용자 지정 덱 및 단어장
└── audio/
    └── ...                  # 선택적 가져온 미디어 음성 파일
```

명령어 한 줄로 전체 백업이 가능합니다：

```bash
tar -czf selflearner-backup-$(date +%F).tar.gz ./data
```

---

## 문제 해결 및 FAQ

<details>
<summary><b>리버스 프록시 연결 시 HTTP 403 또는 Host 오류가 발생합니다</b></summary>

`docker-compose.yml`의 `SELFLEARNER_ALLOWED_HOSTS`에 공용 도메인（`https://` 제외）을 추가한 뒤 컨테이너를 재시작하세요：
```yaml
SELFLEARNER_ALLOWED_HOSTS: "sync.yourdomain.com"
```

</details>

<details>
<summary><b>공용 도메인 http:// 주소가 iOS 앱에서 거부됩니다</b></summary>

계정 보안상 SelfLearner iOS 앱은 평문 `http://`를 사설 LAN（`192.168.x.x`, `10.x.x.x`, `172.16–31.x.x`, `*.local`）에서만 허용합니다. 공용 도메인은 Caddy, Nginx 또는 Cloudflare Tunnel로 `https://`를 구성해 주세요.

</details>

<details>
<summary><b>Linux / Synology NAS에서 /data 권한 오류（Permission denied）가 발생합니다</b></summary>

컨테이너는 Non-root UID/GID `10001`로 실행됩니다. 호스트에서 디렉터리 소유권을 변경해 주세요：
```bash
sudo chown -R 10001:10001 ./data
```

</details>

---

## 테스트 실행

```bash
python3 -m unittest discover -s tests -v
```

## 라이선스 및 개인정보 보호

- **라이선스**：MIT License — [LICENSE](LICENSE) 참조.
- **개인정보 처리방침**：광고 없음 · 추적 없음 · 개인정보 수집 없음 — [PRIVACY.md](PRIVACY.md) 참조.
