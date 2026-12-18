<div align="center">

# SelfLearner iOS アプリ使い方ガイド

**FSRS 間隔反復アルゴリズム、25,000+ 英単語＆10,000+ フレーズのオフライン辞書、Kokoro 自然ニューラル音声、ロック画面バックグラウンド聴き流しで効率的に英語力を定着。**

[English](APP_GUIDE.md) · [繁體中文](APP_GUIDE.zh-TW.md) · [简体中文](APP_GUIDE.zh-CN.md) · **日本語** · [한국어](APP_GUIDE.ko.md)

[← セルフホスト同期サーバーガイドに戻る](../README.ja.md)

<br/>

<img src="images/app-guide-hero.jpg" alt="SelfLearner iOS アプリ機能概要" width="100%"/>

</div>

---

> [!TIP]
> **完全無料・オフライン優先・広告ゼロ・トラッキングゼロ**
> アカウント登録もサーバー構築も**不要**です！アプリを開いてクラウドデッキ（例：**コア英単語 4000** や **頻出英語フレーズ Top 500**）とオフライン音声パックをダウンロードするだけで今すぐ学習を始められます。標準の **iCloud 同期** で iPhone・iPad 間の進捗も自動連携します。

---

## 目次

- [1. はじめに＆クラウドデッキのダウンロード](#1-はじめにクラウドデッキのダウンロード)
- [2. フラッシュカード学習と FSRS 間隔反復](#2-フラッシュカード学習と-fsrs-間隔反復)
- [3. 多義語の語義別カード＆タップ即辞書引き](#3-多義語の語義別カードタップ即辞書引き)
- [4. 通勤向けバックグラウンド連続再生（ループリスニング）](#4-通勤向けバックグラウンド連続再生ループリスニング)
- [5. 単語・フレーズデータベース検索＆クイズ](#5-単語フレーズデータベース検索クイズ)
- [6. 5 言語の切り替え（クラウド言語パック対応）](#6-5-言語の切り替えクラウド言語パック対応)
- [7. カスタムデッキ作成：CSV / TSV・Google スプレッドシート・.apkg（サンプル付き）](#7-カスタムデッキ作成csv--tsvgoogle-スプレッドシートapkgサンプル付き)
- [8. 複数端末同期（iCloud ＆任意セルフホストサーバー）](#8-複数端末同期icloud-任意セルフホストサーバー)
- [9. プライバシー・任意の応援チップ・オープンソース表記](#9-プライバシー任意の応援チップオープンソース表記)

---

## 1. はじめに＆クラウドデッキのダウンロード

1. **デッキ（Decks）** タブを開き、厳選 **クラウド公開デッキ** をワンタップで追加できます：
   - **頻出英語フレーズ・イディオム Top 500**（多義分割込み `659` 枚）
   - **コア英単語 4000**（多義分割込み `4,249` 枚）
   - **TOEIC 600**、**Oxford 3000**、**Longman 3000**、**NGSL**、**IELTS**、**TOEFL**、**GRE**
   - **日本語五十音**（ひらがな・カタカナ・濁音・半濁音・拗音 `104` 枚、音声付き）
2. ダウンロードすると高速 `.tar` パック経由で **Kokoro-82M 自然ニューラル音声** を取得します。**画面ロック中のバックグラウンドダウンロード**にも対応しています。
3. モバイル回線（Wi-Fi 以外）の場合は、ダウンロード前にデータ容量を表示して確認アラートを出します。

<p align="center">
  <img src="images/app-decks-ja.jpg" alt="SelfLearner デッキ管理画面" width="320"/><br/>
  <sub><b>デッキタブ：</b>インストール済みデッキとクラウド公開デッキ、オフライン音声状況を一覧管理。</sub>
</p>

---

## 2. フラッシュカード学習と FSRS 間隔反復

SelfLearner は最新の **FSRS（Free Spaced Repetition Scheduler）** アルゴリズムにより、忘却直前の最適なタイミングで復習を出題します。

<table>
  <tr>
    <td align="center" width="50%">
      <img src="images/app-study-front-ja.jpg" alt="カード表面" width="320"/><br/>
      <sub><b>カード表面：</b>見やすい見出し語・発音記号・音声ボタン、ネタバレなしの多義フレーズヒント（<code>💬 defer payment  1/2</code>）。</sub>
    </td>
    <td align="center" width="50%">
      <img src="images/app-study-back-ja.jpg" alt="カード裏面" width="320"/><br/>
      <sub><b>カード裏面：</b>日本語訳・英英定義・頻出コロケーション・ハイライト例文・4 段階 FSRS 評価ボタン。</sub>
    </td>
  </tr>
</table>

### 4 段階の評価ボタン

| ボタン | 目安 | スケジュール効果 |
|---|---|---|
| **もう一度（Again）** | 思い出せなかった | セッション内にすぐ再出題して定着を補強 |
| **難しい（Hard）** | 迷いながら思い出した | 短めの間隔で復習を設定 |
| **普通（Good）** | 正確に思い出せた | FSRS 最適間隔で次回出題 |
| **簡単（Easy）** | 一瞬で答えられた | 次回までの間隔を大きく延長 |

### カード設定メニュー（`⚙`）
学習画面右上の **カード設定** から以下をまとめて操作できます：
- **スター（お気に入り）登録**（誤タップ防止のためメニュー内に格納）
- **簡単すぎてスキップ**（習得済み単語を永久除外）
- **手動で語義カード分割**
- **文字サイズ**・**デッキ別再生速度**・**1 日の新規カード上限** の調整

---

## 3. 多義語の語義別カード＆タップ即辞書引き

- **多義語の事前分割**：`defer`、`bark`、`charge`、`spring`、`run` など **1,570 語以上** の多義語を語義別の独立カードに分割済み。**語義ごとに独立した FSRS 進捗**・専用例文・専用 Kokoro 音声を持ちます。
- **ネタバレなしの英語フレーズヒント**：多義カードの表面には自然な英語コロケーション（例：`💬 defer payment  1/2` / `💬 defer to authority  2/2`）を表示するため、訳を見せずにどの意味かを判別できます。
- **同語異義カード一覧ピッカー**：裏面の「**N 件の語義カード**」バッジをタップすると、その単語のすべての語義一覧が開き、任意の語義カードへ直接ジャンプしてワンタップで元に戻れます。
- **英単語タップ即辞書引き**：裏面の英英定義・コロケーション・例文に出てくる分からない英単語を**そのままタップ**すると、内蔵の 25,000 単語＆10,000 フレーズ辞書で即座に意味と発音を確認し、デッキ追加や「元のカードへ戻る」がワンタップで完結します。

---

## 4. 通勤向けバックグラウンド連続再生（ループリスニング）

画面を見ずに移動中・散歩中・家事中に耳で復習できます：

1. 学習画面またはデッキ画面から **ループリスニング** を開きます。
2. **単一デッキ・複数デッキ・全デッキ**に加え、**デッキごとの特定ユニット（Unit）**まで細かく指定してリスニング可能。
3. **復習対象／学習中**・**今日復習済み**・**スター付き**・**最大間隔日数** でフィルタリング可能（長期定着済みの単語を自動スキップ）。
4. **単語＋例文の再生順**・**デッキ別速度**・**間隔ポーズ**・**スリープタイマー** を設定。
5. 画面ロック後もバックグラウンド再生を継続し、**ロック画面や AirPods での再生／一時停止／曲送り** に対応しています。

---

## 5. 単語・フレーズデータベース検索＆クイズ

- **データベース閲覧（`辞書` タブ）**：全 **25,139 英単語** と **10,185 英語フレーズ・イディオム** をオフラインで高速検索。試聴・スター登録・**複数選択でカスタムデッキへ一括追加**（重複保存なし）に対応。
- **クイズモード（`クイズ` タブ）**：ユニット別に **意味選択**・**リスニング**・**スペリング** の 3 形式で腕試しできます。

---

## 6. 5 言語の切り替え（クラウド言語パック対応）

**設定 → 言語と地域** からいつでも切り替えられます：

| 言語モード | 地域バリエーション | 提供方法 | カバー率 |
|---|---|---|---|
| **英語のみ（English Only・既定）** | 米国 (`en-US`)、英国 (`en-GB`) | アプリ内蔵 | UI 100%＋英英定義のみ（他言語非表示） |
| **英語 + 繁體中文** | 台湾 (`zh-Hant-TW`)、香港 (`zh-Hant-HK`) | ワンタップ言語パック（`~2.4 MB`） | UI 100%＋25,139 単語＋10,185 フレーズ |
| **英語 + 简体中文** | 中国大陸 (`zh-Hans-CN`)、シンガポール (`zh-Hans-SG`) | ワンタップ言語パック（`~2.4 MB`） | UI 100%＋25,139 単語＋10,185 フレーズ |
| **英語 + 日本語** | 日本 (`ja-JP`) | ワンタップ言語パック（`~2.6 MB`） | UI 100%＋25,139 単語＋10,185 フレーズ |
| **英語 + 한국어** | 韓国 (`ko-KR`) | ワンタップ言語パック（`~2.4 MB`） | UI 100%＋25,139 単語＋10,185 フレーズ |

> アプリ既定は**英語のみ**で容量を最小限に抑えています。繁体字中国語・簡体字中国語・日本語・韓国語の 4 言語パックはいずれもワンタップでダウンロードでき、取得後は全 35,324 枚と UI を 100% オフラインで利用できます。

---

## 7. カスタムデッキ作成：CSV / TSV・Google スプレッドシート・.apkg（サンプル付き）

SelfLearner では、試験対策リスト・業務専門用語・読書ノート・チーム共有用語集など、自分だけの **カスタムデッキ（Custom Decks）** を柔軟に作成・更新できます：

- **内蔵 25,139 単語＆10,185 フレーズ辞書から作成**：**デッキ → `+`** で新規作成し、辞書タブから 1 語ずつ／複数選択で一括追加（参照リンク方式で容量を重複消費しません）。
- **CSV / TSV オフライン取り込み** および **Google スプレッドシート直接取り込み（サーバー不要！）**：用途に合わせて下記 2 形式に対応。
- **`.apkg` / `.colpkg` オフライン取り込み**：カード＋履歴の一括取り込みに加え、**「進捗のみ取り込み」**で内蔵辞書へ履歴だけ反映可能。
- **オフラインエクスポート**：任意のデッキを端末内で **CSV**（UTF-8 BOM・数式インジェクション対策済み）または **JSON** として出力できます。

---

### 形式 A — 単語リスト CSV（内蔵 25,000 語辞書へ自動マッチ・意味入力不要）

英単語だけを並べたリスト（1 行 1 語、カンマ区切り、または `word` 列付き）を読み込むと、内蔵見出し語（レンマ）辞書で活用形を自動照合（例：`running` → `run`、`criteria` → `criterion`）し、**多義語分割カード・定義・Kokoro 自然音声・全 5 言語翻訳**を自動で紐付けます！

- **対応ヘッダー別名**：`word`（`headword`, `vocab`, `term`, `front`, `english`）、任意の `word_db_id`（`word_id`, `id`）、任意のフィルタ列 `include`（`selected`, `enabled`, `in_word_database` —— `no`, `false`, `0`, `n`, `skip`, `x` の行を自動除外）。
- **サンプル CSV ダウンロード**：[sample-wordlist.csv](examples/sample-wordlist.csv)

```csv
word,include,notes
resilient,yes,Core engineering & everyday word
defer,yes,Matches both split senses (defer payment & defer to authority)
ubiquitous,yes,High-frequency academic adjective
pragmatic,yes,Practical approach
already_known_word,no,Rows marked no / false / 0 / skip are excluded automatically
```

---

### 形式 B — フルカスタム単語帳 CSV / TSV（独自の定義・例文を登録）

専門用語や独自メモを登録する場合は標準 8 列の UTF-8 CSV / TSV 形式を使用します（カンマ `,` とタブ `\t` を自動判別。セル内にカンマを含む場合は `"..."` で囲んでください）。

| 列名 | 必須 | 対応ヘッダー別名（大小文字区別なし） | 例 |
|---|---|---|---|
| `word` | **必須** | `word`, `vocab`, `vocabulary`, `term`, `front`, `english`, `korean` | `mitigate` |
| `pos` | 任意 | `pos`, `part of speech` | `v.` |
| `phonetic` | 任意 | `phonetic`, `ipa`, `kk`, `pronunciation`, `romanization` | `/ˈmɪt.ɪ.ɡeɪt/` |
| `meaning_zh` | 任意 | `meaning_zh`, `meaning`, `back`, `translation` | `緩和する；軽減する` |
| `meaning_en` | 任意 | `meaning_en`, `definition` | `to make less severe` |
| `example_en` | 任意 | `example_en`, `example`, `sentence` | `Rate limiting helps mitigate abuse.` |
| `example_zh` | 任意 | `example_zh` | `レート制限は悪用の緩和に役立つ。` |
| `unit` | 任意 | `unit`, `lesson` *（1 以上の整数、既定 `1`）* | `1` |

> **ヘッダーなし CSV も自動対応**：先頭から `word, meaning_zh, pos (または example_en), example_en, example_zh, phonetic, meaning_en, unit` の順で読み込みます。

- **サンプル CSV ダウンロード**：[sample-custom-deck.csv](examples/sample-custom-deck.csv)

```csv
word,pos,phonetic,meaning_zh,meaning_en,example_en,example_zh,unit
resilient,adj.,/rɪˈzɪl.jənt/,回復力のある；しなやかな,able to recover quickly from difficult conditions or setbacks,"A resilient system keeps running even when one node fails.",回復力の高いシステムは1ノード障害時も稼働し続ける。,1
mitigate,v.,/ˈmɪt.ɪ.ɡeɪt/,軽減する；緩和する,"to make something less harmful, unpleasant, or severe","Rate limiting helps mitigate brute-force login attempts.",レート制限は総当たり攻撃の緩和に役立つ。,1
idempotent,adj.,/ˌaɪ.dəmˈpoʊ.tənt/,べき等の（何度実行しても同じ結果）,producing the same result even when applied multiple times,"Make sure your payment retry API is idempotent.",決済リトライAPIはべき等になるよう設計してください。,1
```

---

### Google スプレッドシート直接取り込み手順

1. **Google スプレッドシート**で形式 A（単語リスト）または形式 B（8 列カスタム形式）を作成します。
2. 右上の **共有** → 一般的なアクセスを **「リンクを知っている全員 → 閲覧者」** に設定します。
3. URL をコピーします（以下いずれも自動認識）：
   - 通常 URL：`https://docs.google.com/spreadsheets/d/<SHEET_ID>/edit#gid=0`
   - 特定シート指定：アプリの **シート名（Tab）** 欄に入力（または URL 末尾に `#sheet=シート名` を付与）
   - スプレッドシート ID 単体：`<SHEET_ID>`
   - 直接 HTTPS の `.csv` / `.tsv` URL（GitHub Raw CSV 等）
4. アプリで **デッキ → `+` → CSV / Google シート取り込み** を開き、URL を貼って **取り込み** をタップ。
5. シートを更新後に再取り込みすると、既存の FSRS 学習進捗を保ったままデッキ内容だけを安全に更新できます！

---

## 8. 複数端末同期（iCloud ＆任意セルフホストサーバー）

```mermaid
flowchart LR
    iPhone["📱 iPhone"] <-->|"方法 1（既定・推奨）<br/>設定不要の Apple iCloud"| iCloud["☁️ 個人用 iCloud Drive"] <--> iPad["📱 iPad"]
    iPhone <-->|"方法 2（上級者向け任意）<br/>自宅 LAN / HTTPS 自前サーバー"| Server["🐳 SelfLearner Sync Server"] <--> iPad
```

- **iCloud 同期（一般ユーザー推奨）**：**設定 → iCloud 同期** をオンにするだけで、ご自身の Apple iCloud コンテナ内に FSRS 進捗・スター・カスタムデッキを安全に同期します。
- **セルフホスト同期サーバー（任意の上級機能）**：自宅の Mac・NAS・VPS でマルチアカウント運用したい場合は [セルフホスト同期サーバーガイド](../README.ja.md) をご覧ください。

---

## 9. プライバシー・任意の応援チップ・オープンソース表記

- **広告なし・トラッキングなし**：分析 SDK や広告 SDK は一切組み込んでおらず、個人情報を収集しません。詳細は [プライバシーポリシー（Privacy Policy）](../PRIVACY.md) をご覧ください。
- **開発者への任意チップ**：全機能が完全無料です。学習に役立ったと感じていただけた場合のみ、**設定 → 開発者を応援する** から Apple アプリ内課金で任意にチップを送れます。
- **オープンソース・データライセンス表記**：
  - **間隔反復アルゴリズム**：Open Spaced Repetition コミュニティの **FSRS（Free Spaced Repetition Scheduler）**（MIT License）を採用し、**Algorithm SM-2**, © Copyright SuperMemo World, 1991 (https://www.supermemo.com) との互換性を備えています。
  - **音声モデル**：英語ニューラル音声は **Kokoro-82M**（Apache License 2.0）で生成しています。詳細はアプリ内の **設定 → オープンソースライセンス** をご確認ください。
  - **頻度・辞書データ**：**wordfreq**（コード Apache-2.0／頻度データ CC-BY-SA 4.0）、**ECDICT**（MIT License）、**lemminflect**（MIT License）を活用し、例文・コロケーション・多言語訳はオリジナル生成コンテンツです。
