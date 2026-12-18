<div align="center">

# SelfLearner iOS 앱 사용 가이드

**FSRS 간격 반복 알고리즘, 오프라인 25,000+ 영단어·10,000+ 구문 데이터베이스, Kokoro 자연 신경망 음성, 잠금 화면 백그라운드 반복 청취로 영어 실력을 체계적으로 쌓으세요.**

[English](APP_GUIDE.md) · [繁體中文](APP_GUIDE.zh-TW.md) · [简体中文](APP_GUIDE.zh-CN.md) · [日本語](APP_GUIDE.ja.md) · **한국어**

[← 셀프 호스팅 동기화 서버 가이드로 돌아가기](../README.ko.md)

<br/>

<img src="images/app-guide-hero.jpg" alt="SelfLearner iOS 앱 주요 기능 개요" width="100%"/>

</div>

---

> [!TIP]
> **100% 무료 · 오프라인 우선 · 광고 제로 · 추적 제로**
> 계정 가입이나 별도 서버 구축이 **전혀 필요 없습니다!** 앱을 열고 클라우드 덱（예: **핵심 영단어 4000**, **자주 쓰는 영어 구문 Top 500**）과 오프라인 음성 팩을 내려받기만 하면 바로 학습할 수 있으며, 기본 **iCloud 동기화**로 iPhone·iPad 간 진도가 자동 연동됩니다.

---

## 목차

- [1. 시작하기 및 클라우드 덱 다운로드](#1-시작하기-및-클라우드-덱-다운로드)
- [2. 플래시카드 학습 및 FSRS 간격 반복](#2-플래시카드-학습-및-fsrs-간격-반복)
- [3. 다의어 의미별 분리 카드 및 탭 즉시 사전 조회](#3-다의어-의미별-분리-카드-및-탭-즉시-사전-조회)
- [4. 출퇴근용 백그라운드 반복 청취（루프 리스닝）](#4-출퇴근용-백그라운드-반복-청취루프-리스닝)
- [5. 단어·구문 데이터베이스 검색 및 퀴즈 모드](#5-단어구문-데이터베이스-검색-및-퀴즈-모드)
- [6. 5개 학습 언어 전환（클라우드 언어 팩 지원）](#6-5개-학습-언어-전환클라우드-언어-팩-지원)
- [7. 사용자 지정 덱：CSV / TSV · Google 스프레드시트 · .apkg 가져오기/내보내기（예제 포함）](#7-사용자-지정-덱csv--tsv--google-스프레드시트--apkg-가져오기내보내기예제-포함)
- [8. 기기 간 동기화（iCloud 및 선택형 셀프 호스팅 서버）](#8-기기-간-동기화icloud-및-선택형-셀프-호스팅-서버)
- [9. 개인정보 보호, 자율 후원 및 오픈소스 라이선스](#9-개인정보-보호-자율-후원-및-오픈소스-라이선스)

---

## 1. 시작하기 및 클라우드 덱 다운로드

1. **덱（Decks）** 탭에서 엄선된 **클라우드 공개 덱**을 원탭으로 설치할 수 있습니다：
   - **자주 쓰는 영어 구문·관용구 Top 500**（다의어 분카드 포함 `659`장）
   - **핵심 영단어 4000**（다의어 분카드 포함 `4,249`장）
   - **TOEIC 600**, **Oxford 3000**, **Longman 3000**, **NGSL**, **IELTS**, **TOEFL**, **GRE**
   - **일본어 50음도**（히라가나·가타카나·탁음·반탁음·요음 `104`장, 발음 포함）
2. 다운로드 시 고속 `.tar` 오디오 팩으로 **Kokoro-82M 자연 신경망 음성**을 내려받으며, **화면 잠금 상태에서도 백그라운드 다운로드**가 안정적으로 이어집니다.
3. Wi-Fi가 아닌 셀룰러 데이터 연결 상태일 때는 예상 용량을 먼저 안내하고 확인을 받습니다.

<p align="center">
  <img src="images/app-decks-ko.jpg" alt="SelfLearner 덱 관리 화면" width="320"/><br/>
  <sub><b>덱 탭：</b>설치된 덱과 클라우드 공개 덱, 오프라인 음성 준비 상태를 한눈에 관리합니다.</sub>
</p>

---

## 2. 플래시카드 학습 및 FSRS 간격 반복

SelfLearner는 최신 **FSRS（Free Spaced Repetition Scheduler）** 알고리즘을 사용하여 망각 직전의 최적 시점에 복습 일정을 자동 계산합니다.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="images/app-study-front-ko.jpg" alt="플래시카드 앞면" width="320"/><br/>
      <sub><b>카드 앞면：</b>선명한 표제어, 발음 기호, 음성 버튼과 스포일러 없는 다의어 구문 힌트（<code>💬 defer payment  1/2</code>）.</sub>
    </td>
    <td align="center" width="50%">
      <img src="images/app-study-back-ko.jpg" alt="플래시카드 뒷면" width="320"/><br/>
      <sub><b>카드 뒷면：</b>한국어 뜻, 영영 정의, 자주 쓰는 연어·구문, 강조된 예문 및 4단계 FSRS 평가 버튼.</sub>
    </td>
  </tr>
</table>

### 4단계 기억 평가 버튼

| 버튼 | 선택 기준 | 일정 계산 효과 |
|---|---|---|
| **다시（Again）** | 뜻이 기억나지 않음 | 현재 세션에서 빠르게 다시 출제해 기억 강화 |
| **어려움（Hard）** | 망설인 끝에 떠올림 | 짧은 복습 간격으로 예약 |
| **보통（Good）** | 정확하게 기억해 냄 | FSRS 최적 망각 곡선에 따라 간격 확장 |
| **쉬움（Easy）** | 즉시 자연스럽게 떠올림 | 다음 복습 간격을 크게 연장 |

### 카드 설정 메뉴（`⚙`）
학습 화면 우측 상단의 **카드 설정**에서 다음 기능을 모아 사용할 수 있습니다：
- **별표（즐겨찾기）** 등록（실수 탭 방지를 위해 메뉴 안에 정리）
- **너무 쉬움 건너뛰기**（완전히 숙지한 단어 영구 제외）
- **수동 의미 카드 분할**
- **글자 크기**, **덱별 재생 속도**, **일일 신규 카드 한도** 조정

---

## 3. 다의어 의미별 분리 카드 및 탭 즉시 사전 조회

- **다의어 사전 분할**：`defer`, `bark`, `charge`, `spring`, `run` 등 **1,570개 이상**의 빈출 다의어가 의미별 독립 카드로 분리되어 있으며, **각 의미마다 독립된 FSRS 진도**·전용 예문·전용 Kokoro 음성이 제공됩니다.
- **스포일러 없는 영어 구문 힌트**：다의어 카드 앞면에는 자연스러운 영어 연어（예: `💬 defer payment  1/2` / `💬 defer to authority  2/2`）만 표시해 정답 뜻을 노출하지 않고 출제 문맥을 명확히 알려 줍니다.
- **동음이의어 의미 카드 목록 바로가기**：카드 뒷면의「**N개 의미 카드**」배지를 탭하면 해당 단어의 모든 의미 목록이 열리며, 원하는 의미 카드로 즉시 이동한 뒤 원탭으로 돌아올 수 있습니다.
- **영단어 탭 즉시 사전 조회**：뒷면의 영영 정의·구문·예문에 모르는 영단어가 나오면 **해당 단어를 바로 탭**해 내장 25,000 단어·10,000 구문 데이터베이스에서 뜻과 발음을 즉시 확인하고, 덱 추가 후「원래 카드로 돌아가기」로 바로 복귀할 수 있습니다.

---

## 4. 출퇴근용 백그라운드 반복 청취（루프 리스닝）

화면을 보지 않고 이동·산책·운동 중 귀로 복습할 수 있습니다：

1. 학습 또는 덱 화면에서 **반복 청취（Loop Listening）** 를 엽니다.
2. **단일 덱, 여러 덱 또는 전체 덱**은 물론 **각 덱 내부의 특정 유닛（Unit）**까지 골라 집중 반복 청취할 수 있습니다.
3. **복습 예정/학습 중**, **오늘 복습한 카드**, **별표 카드**, **최대 복습 간격(일)** 조건으로 필터링할 수 있습니다.
4. **단어＋예문 재생 순서**, **덱별 재생 속도**, **간격 휴지 시간**, **취침 타이머**를 설정합니다.
5. 화면을 잠가도 백그라운드 재생이 유지되며 **잠금 화면 및 AirPods 재생/일시정지/다음·이전** 제어를 완벽 지원합니다.

---

## 5. 단어·구문 데이터베이스 검색 및 퀴즈 모드

- **데이터베이스 탐색（`단어장` 탭）**：오프라인에서 **25,139개 영단어**와 **10,185개 영어 구문·관용구**를 즉시 검색하고 발음 청취, 별표 등록, **다중 선택으로 사용자 덱에 일괄 추가**（중복 저장 없음）할 수 있습니다.
- **퀴즈 모드（`퀴즈` 탭）**：유닛별로 **뜻 맞추기**, **듣기 퀴즈**, **철자 퀴즈**를 풀고 정답률을 기록합니다.

---

## 6. 5개 학습 언어 전환（클라우드 언어 팩 지원）

**설정 → 언어 및 지역**에서 언제든 전환할 수 있습니다：

| 언어 모드 | 지역 표기 | 제공 방식 | 지원 범위 |
|---|---|---|---|
| **영어 전용（English Only · 기본）** | 미국 (`en-US`), 영국 (`en-GB`) | 앱 내장 | UI 100% + 순수 영영 정의（모국어 노출 제로） |
| **영어 + 繁體中文** | 대만 (`zh-Hant-TW`), 홍콩 (`zh-Hant-HK`) | 원탭 클라우드 팩（`~2.4 MB`） | UI 100% + 25,139 단어 + 10,185 구문 |
| **영어 + 简体中文** | 중국 본토 (`zh-Hans-CN`), 싱가포르 (`zh-Hans-SG`) | 원탭 클라우드 팩（`~2.4 MB`） | UI 100% + 25,139 단어 + 10,185 구문 |
| **영어 + 日本語** | 일본 (`ja-JP`) | 원탭 클라우드 팩（`~2.6 MB`） | UI 100% + 25,139 단어 + 10,185 구문 |
| **영어 + 한국어** | 대한민국 (`ko-KR`) | 원탭 클라우드 팩（`~2.4 MB`） | UI 100% + 25,139 단어 + 10,185 구문 |

> 앱 기본 언어는 **영어 전용**으로 설치 용량을 가볍게 유지하며, 번체 중국어·간체 중국어·일본어·한국어 4개 언어 팩 모두 원탭으로 다운로드해 100% 오프라인으로 사용할 수 있습니다.

---

## 7. 사용자 지정 덱：CSV / TSV · Google 스프레드시트 · .apkg 가져오기/내보내기（예제 포함）

SelfLearner는 시험 대비 단어장, 업무 전문 용어, 독서 단어 노트, 스터디 공유 단어장 등 나만의 **사용자 지정 덱（Custom Decks）** 을 손쉽게 만들고 지속적으로 업데이트할 수 있습니다：

- **내장 25,139 단어·10,185 구문 사전에서 생성**：**덱 → `+`** 로 새 덱을 만든 뒤 사전 탭에서 개별 또는 다중 선택으로 일괄 추가（참조 링크 방식으로 중복 저장 없음）.
- **CSV / TSV 오프라인 가져오기** 및 **Google 스프레드시트 직접 연동（서버 불필요!）**：목적에 따라 아래 2가지 형식을 모두 지원합니다.
- **`.apkg` / `.colpkg` 오프라인 가져오기**：카드＋복습 기록 일괄 가져오기 또는 **「진도만 가져오기」**로 내장 사전에 복습 기록만 매핑 가능.
- **오프라인 백업 내보내기**：모든 덱을 기기에서 바로 **CSV**（UTF-8 BOM·수식 인젝션 방어 적용）또는 **JSON**으로 내보낼 수 있습니다.

---

### 형식 A — 단어 목록 CSV（내장 25,000 단어 사전 자동 매칭 · 뜻 입력 불필요）

영단어 목록만 적어 넣으면（한 줄에 한 단어, 쉼표 구분, 또는 `word` 열 포함）내장 표제어（원형）사전이 굴절형까지 자동 매칭（예: `running` → `run`, `criteria` → `criterion`）하여 **다의어 분리 카드, 뜻, Kokoro 자연 음성, 5개 언어 번역**을 자동으로 연결해 줍니다！

- **지원 헤더 별칭**：`word`（`headword`, `vocab`, `term`, `front`, `english`）, 선택 열 `word_db_id`（`word_id`, `id`）, 선택 필터 열 `include`（`selected`, `enabled`, `in_word_database` — `no`, `false`, `0`, `n`, `skip`, `x`로 표시된 행은 자동 제외）.
- **예제 CSV 다운로드**：[sample-wordlist.csv](examples/sample-wordlist.csv)

```csv
word,include,notes
resilient,yes,Core engineering & everyday word
defer,yes,Matches both split senses (defer payment & defer to authority)
ubiquitous,yes,High-frequency academic adjective
pragmatic,yes,Practical approach
already_known_word,no,Rows marked no / false / 0 / skip are excluded automatically
```

---

### 형식 B — 전체 사용자 정의 플래시카드 CSV / TSV（직접 뜻·예문 작성）

전문 용어나 나만의 설명·예문을 직접 넣고 싶을 때는 표준 8열 UTF-8 CSV / TSV 형식을 사용하세요（쉼표 `,` 와 탭 `\t` 구분자를 자동 감지하며, 값 안에 쉼표가 있으면 `"..."` 로 감싸세요）.

| 열 이름 | 필수 여부 | 허용 헤더 별칭（대소문자 무관） | 예시 |
|---|---|---|---|
| `word` | **필수** | `word`, `vocab`, `vocabulary`, `term`, `front`, `english`, `korean` | `mitigate` |
| `pos` | 선택 | `pos`, `part of speech` | `v.` |
| `phonetic` | 선택 | `phonetic`, `ipa`, `kk`, `pronunciation`, `romanization` | `/ˈmɪt.ɪ.ɡeɪt/` |
| `meaning_zh` | 선택 | `meaning_zh`, `meaning`, `back`, `translation` | `완화하다; 줄이다` |
| `meaning_en` | 선택 | `meaning_en`, `definition` | `to make less severe` |
| `example_en` | 선택 | `example_en`, `example`, `sentence` | `Rate limiting helps mitigate abuse.` |
| `example_zh` | 선택 | `example_zh` | `속도 제한은 악용을 완화하는 데 도움이 된다.` |
| `unit` | 선택 | `unit`, `lesson` *（1 이상 정수, 기본값 `1`）* | `1` |

> **헤더 없는 CSV도 지원**：앞에서부터 `word, meaning_zh, pos(또는 example_en), example_en, example_zh, phonetic, meaning_en, unit` 순서로 자동 매핑됩니다.

- **예제 CSV 다운로드**：[sample-custom-deck.csv](examples/sample-custom-deck.csv)

```csv
word,pos,phonetic,meaning_zh,meaning_en,example_en,example_zh,unit
resilient,adj.,/rɪˈzɪl.jənt/,회복력이 강한; 탄력적인,able to recover quickly from difficult conditions or setbacks,"A resilient system keeps running even when one node fails.",탄력적인 시스템은 노드 하나가 실패해도 계속 작동한다.,1
mitigate,v.,/ˈmɪt.ɪ.ɡeɪt/,완화하다; 경감하다,"to make something less harmful, unpleasant, or severe","Rate limiting helps mitigate brute-force login attempts.",속도 제한은 무차별 대입 로그인 시도를 완화한다.,1
idempotent,adj.,/ˌaɪ.dəmˈpoʊ.tənt/,멱등적인（여러 번 실행해도 동일 결과）,producing the same result even when applied multiple times,"Make sure your payment retry API is idempotent.",결제 재시도 API는 멱등성을 보장해야 한다.,1
```

---

### Google 스프레드시트 직접 가져오기 단계

1. **Google 스프레드시트（Google Sheets）** 에서 형식 A（단어 목록）또는 형식 B（8열 전체 형식）로 시트를 작성합니다.
2. 우측 상단 **공유（Share）** → 일반 액세스를 **「링크가 있는 모든 사용자 → 뷰어」** 로 설정합니다.
3. 주소를 복사합니다（아래 형식 모두 자동 인식）：
   - 전체 링크：`https://docs.google.com/spreadsheets/d/<SHEET_ID>/edit#gid=0`
   - 특정 탭 지정：앱의 **시트 탭（Tab）** 입력란에 탭 이름 입력（또는 링크 끝에 `#sheet=탭이름` 추가）
   - 스프레드시트 ID만 입력：`<SHEET_ID>`
   - 직접 HTTPS `.csv` / `.tsv` 링크（예: GitHub Raw CSV）
4. 앱에서 **덱 → `+` → CSV / Google 시트 가져오기** 를 열고 링크를 붙여넣은 뒤 **가져오기** 를 탭하세요.
5. 나중에 시트에 단어를 추가하고 같은 링크를 다시 가져오면 기존 FSRS 학습 진도를 그대로 유지하면서 덱만 깔끔하게 갱신됩니다！

---

## 8. 기기 간 동기화（iCloud 및 선택형 셀프 호스팅 서버）

```mermaid
flowchart LR
    iPhone["📱 iPhone"] <-->|"방법 1（기본 권장）<br/>설정 불필요 Apple iCloud"| iCloud["☁️ 개인 iCloud Drive"] <--> iPad["📱 iPad"]
    iPhone <-->|"방법 2（고급 선택）<br/>LAN / HTTPS 자체 서버"| Server["🐳 SelfLearner Sync Server"] <--> iPad
```

- **iCloud 동기화（대부분의 사용자 권장）**：**설정 → iCloud 동기화**를 켜기만 하면 개인 Apple iCloud 컨테이너에 FSRS 진도·별표·사용자 덱이 안전하게 동기화됩니다.
- **셀프 호스팅 동기화 서버（선택형 고급 기능）**：가정용 Mac·NAS·VPS에서 다중 계정이나 로컬 데이터 주권을 원한다면 [셀프 호스팅 동기화 서버 가이드](../README.ko.md)를 참고하세요.

---

## 9. 개인정보 보호, 자율 후원 및 오픈소스 라이선스

- **광고 없음 · 추적 없음**：광고 SDK나 제3자 분석 도구를 전혀 포함하지 않으며 사용자 개인정보를 수집하지 않습니다. 자세한 내용은 [개인정보 처리방침（Privacy Policy）](../PRIVACY.md)을 참고하세요.
- **개발자 자율 후원（팁 박스）**：모든 핵심 기능은 100% 무료입니다. 학습에 도움이 되었다면 **설정 → 개발자 후원하기**에서 Apple 앱 내 결제로 커피 한 잔을 후원하실 수 있습니다.
- **오픈소스 및 데이터 라이선스 고지**：
  - **간격 반복 알고리즘**：Open Spaced Repetition 커뮤니티의 **FSRS（Free Spaced Repetition Scheduler）**（MIT License）를 사용하며 **Algorithm SM-2**, © Copyright SuperMemo World, 1991 (https://www.supermemo.com) 호환을 지원합니다.
  - **음성 모델**：영어 신경망 발음은 **Kokoro-82M**（Apache License 2.0）으로 생성되었습니다. 상세 라이선스는 앱 내 **설정 → 오픈소스 라이선스**에서 확인할 수 있습니다.
  - **단어 빈도·어휘 데이터**：**wordfreq**（코드 Apache-2.0 / 빈도 데이터 CC-BY-SA 4.0）, **ECDICT**（MIT License）, **lemminflect**（MIT License）를 기반으로 구축되었으며, 예문·연어 및 다국어 번역은 새롭게 생성된 오리지널 콘텐츠입니다.
