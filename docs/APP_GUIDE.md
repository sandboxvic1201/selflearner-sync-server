<div align="center">

# SelfLearner iOS App User Guide

**Master 25,000+ English words & 10,000+ phrases offline with FSRS spaced repetition, natural Kokoro neural voice audio, and hands-free background loop listening.**

**English** · [繁體中文](APP_GUIDE.zh-TW.md) · [简体中文](APP_GUIDE.zh-CN.md) · [日本語](APP_GUIDE.ja.md) · [한국어](APP_GUIDE.ko.md)

[← Back to Self-Hosted Sync Server Guide](../README.md)

<br/>

<img src="images/app-guide-hero.jpg" alt="SelfLearner iOS App Overview" width="100%"/>

</div>

---

> [!TIP]
> **100% Free, Offline-First, Zero Ads, Zero Tracking**
> You do **not** need an account or server to use SelfLearner. Open the app, pick any Cloud Deck (such as **4000 Core English Words** or **Top 500 Phrases & Idioms**), download its offline audio pack, and start studying immediately. Optional **iCloud Sync** keeps your iPhone and iPad in sync automatically.

---

## Table of Contents

- [1. Getting Started & Downloading Cloud Decks](#1-getting-started--downloading-cloud-decks)
- [2. Flashcard Study & FSRS Spaced Repetition](#2-flashcard-study--fsrs-spaced-repetition)
- [3. Multi-Sense Split Cards & Instant Tap Lookup](#3-multi-sense-split-cards--instant-tap-lookup)
- [4. Hands-Free Background Loop Listening](#4-hands-free-background-loop-listening)
- [5. Word & Phrase Database Browser + Quiz Mode](#5-word--phrase-database-browser--quiz-mode)
- [6. Switching Languages (5 Languages + R2 Language Packs)](#6-switching-languages-5-languages--r2-language-packs)
- [7. Custom Decks: CSV / TSV, Google Sheets & .apkg Import/Export](#7-custom-decks-csv--tsv-google-sheets--apkg-importexport)
- [8. Syncing Across Devices (iCloud & Optional Self-Hosted Server)](#8-syncing-across-devices-icloud--optional-self-hosted-server)
- [9. Privacy, Tip Jar & Open-Source Attribution](#9-privacy-tip-jar--open-source-attribution)

---

## 1. Getting Started & Downloading Cloud Decks

1. Open the **Decks** tab to browse curated **Cloud Decks** ready for one-tap installation:
   - **Top 500 English Phrases & Idioms** (`659` cards incl. multi-sense splits)
   - **4000 Core English Words** (`4,249` cards)
   - **TOEIC 600**, **Oxford 3000**, **Longman 3000**, **NGSL**, **IELTS**, **TOEFL**, **GRE**
   - **Japanese Kana** (Hiragana, Katakana, Voiced & Contracted sounds — `104` cards with audio)
2. Tap **Download** to install a deck and its **Kokoro-82M neural audio pack** (`.tar` bundles downloaded cleanly in the background — even with your screen locked!).
3. If you are on cellular data, SelfLearner warns you with the exact download size before downloading large audio packs.

<p align="center">
  <img src="images/app-decks-en.jpg" alt="SelfLearner Decks and Cloud Library" width="320"/><br/>
  <sub><b>Decks Tab:</b> Manage installed decks, browse curated Cloud Decks, and track offline audio readiness.</sub>
</p>

---

## 2. Flashcard Study & FSRS Spaced Repetition

SelfLearner uses the modern **FSRS (Free Spaced Repetition Scheduler)** algorithm to schedule every card right before you would forget it.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="images/app-study-front-en.jpg" alt="Flashcard Front Face" width="320"/><br/>
      <sub><b>Front Face:</b> Clean headword, IPA phonetic, audio controls, and multi-sense phrase cue (<code>💬 defer payment  1/2</code>).</sub>
    </td>
    <td align="center" width="50%">
      <img src="images/app-study-back-en.jpg" alt="Flashcard Back Face" width="320"/><br/>
      <sub><b>Back Face:</b> Definition, common collocations, highlighted example sentence, and FSRS 4-level rating buttons.</sub>
    </td>
  </tr>
</table>

### Rating Buttons

| Rating | When to Tap | Scheduling Effect |
|---|---|---|
| **Again** | Couldn't recall the meaning | Re-queues quickly in the current session to reinforce memory |
| **Hard** | Recalled with hesitation | Schedules a shorter review interval |
| **Good** | Recalled accurately | Standard FSRS optimal interval growth |
| **Easy** | Instant, effortless recall | Jumps to a longer interval |

### Card Settings Menu (`⚙`)
Tap the **Card Settings** icon in the top bar during study to:
- **Star** important words for quick review
- **Skip / Too Easy** words you already know permanently
- **Manually Split Sense Card** if you want to create an additional sense card
- Adjust **font size**, **playback speed** (per-deck memory), and **daily new-card limits**

---

## 3. Multi-Sense Split Cards & Instant Tap Lookup

- **Dedicated Multi-Sense Cards**: Over **1,570** high-frequency polysemous words (like `defer`, `bark`, `charge`, `spring`, `run`) are pre-split into separate sense cards — each with its own FSRS progress, matching example sentence, collocations, and dedicated Kokoro audio.
- **No-Spoiler Front Hint**: When a word has multiple senses, the front displays a natural English phrase cue (e.g. `💬 defer payment  1/2` vs. `💬 defer to authority  2/2`) so you know which meaning is being tested without spoiling the definition!
- **Interactive Sibling Sense Picker**: Tap the **`N sense cards`** pill on the card back to browse every meaning of the word in a clean picker list, jump straight to any sibling sense card, and tap **Return** to come right back.
- **Tap-to-Lookup Any English Word**: While reading an English definition, collocation, or example sentence on the card back, simply **tap any unfamiliar English word** to look it up instantly in the built-in 25k Word DB & 10k Phrase DB — play its pronunciation, add it to any deck, and tap **Return to Card** to jump straight back where you left off.

---

## 4. Hands-Free Background Loop Listening

Perfect for commuting, walking, or doing chores without looking at your screen:

1. Open **Loop Listening** from the Study or Decks view.
2. Choose **one deck, multiple decks, or All Decks** — and optionally pick **specific Units within each deck** to focus your listening session.
3. Filter by **Due / Learning**, **Reviewed Today**, **Starred**, or **Max Interval Days** (automatically skips words you already mastered long-term).
4. Configure **word + example playback order**, **per-deck speed**, **pause gap**, and an optional **Sleep Timer**.
5. Lock your iPhone — playback continues smoothly in the background with **Lock Screen / AirPods Play, Pause, and Next/Previous** controls!

---

## 5. Word & Phrase Database Browser + Quiz Mode

- **Database Browser (`Library` tab)**: Search instantaneously across all **25,139 English words** and **10,185 English phrases/idioms** offline, listen to natural Kokoro pronunciations, star entries, or **batch-select** words to add into any custom training list without duplicating storage.
- **Quiz Mode (`Quiz` tab)**: Test yourself by unit with **Meaning**, **Listening**, or **Spelling** quizzes and track your accuracy stats.

---

## 6. Switching Languages (5 Languages + R2 Language Packs)

Go to **Settings → Language & Region** to pick your preferred learning mode:

| Mode | Region Variants | Delivery | Coverage |
|---|---|---|---|
| **English Only (Default)** | `en-US`, `en-GB` | Built-in | 100% UI + pure English definitions (zero native-language leaks) |
| **English + 繁體中文** | `zh-Hant-TW`, `zh-Hant-HK` | 1-tap Cloud Pack (`~2.4 MB`) | 100% UI + 25,139 words + 10,185 phrases |
| **English + 简体中文** | `zh-Hans-CN`, `zh-Hans-SG` | 1-tap Cloud Pack (`~2.4 MB`) | 100% UI + 25,139 words + 10,185 phrases |
| **English + 日本語** | `ja-JP` | 1-tap Cloud Pack (`~2.6 MB`) | 100% UI + 25,139 words + 10,185 phrases |
| **English + 한국어** | `ko-KR` | 1-tap Cloud Pack (`~2.4 MB`) | 100% UI + 25,139 words + 10,185 phrases |

> SelfLearner ships in **English by default** to keep the App Store install lean worldwide. All 4 bilingual packs (Traditional Chinese, Simplified Chinese, Japanese, and Korean) download in one tap and work 100% offline afterward.

---

## 7. Custom Decks: CSV / TSV, Google Sheets & .apkg Import/Export

SelfLearner makes it effortless to build and maintain your own **Custom Decks** — whether for exam prep, technical work terms, book reading lists, or team glossaries:

- **Create from the Built-in Word & Phrase Databases**: Create a deck in **Decks → `+`** and add words individually or in bulk from the 25,139-word / 10,185-phrase databases (linked references with zero duplicate storage).
- **Import CSV / TSV Files (Offline)** or **Sync Directly from Google Sheets (No Server Needed!)**: Choose between two flexible formats below.
- **Import `.apkg` / `.colpkg` Packages (Offline)**: Import cards + review history, or choose **Progress-Only** to map your history directly onto SelfLearner's built-in Word Database.
- **Export Backup (Offline)**: Export any deck anytime as **CSV** (UTF-8 with BOM & formula-injection safety) or **JSON**.

---

### Option A — Word List / Training List CSV (Auto-Matched to Built-in 25k Word DB)

If you only list English words (one per line, comma-separated, or with a `word` column), SelfLearner automatically matches inflections via its built-in lemma dictionary (e.g., `running` → `run`, `criteria` → `criterion`), links all pre-split multi-sense cards, and attaches **instant definitions, Kokoro neural audio, and 5-language translations** with zero duplicate storage!

- **Supported headers**: `word` (`headword`, `vocab`, `term`, `front`, `english`, `單字`), optional `word_db_id` (`word_id`, `id`), and optional filter column `include` (`selected`, `enabled`, `in_word_database` — rows marked `no`, `false`, `0`, `n`, `skip`, `否`, `x` are skipped automatically).
- **Downloadable template**: [sample-wordlist.csv](examples/sample-wordlist.csv)

```csv
word,include,notes
resilient,yes,Core engineering & everyday word
defer,yes,Matches both split senses (defer payment & defer to authority)
ubiquitous,yes,High-frequency academic adjective
pragmatic,yes,Practical approach
already_known_word,no,Rows marked no / false / 0 / skip are excluded automatically
```

---

### Option B — Full Custom Flashcards CSV / TSV (Custom Definitions & Examples)

For specialized domain terms, non-English vocabulary, or your own custom notes, use the standard 8-column UTF-8 CSV/TSV format (comma `,` and tab `\t` delimiters are auto-detected; fields containing commas should be wrapped in `"..."`).

| Column | Required | Accepted Header Aliases (Case-Insensitive) | Example |
|---|---|---|---|
| `word` | **Yes** | `word`, `vocab`, `vocabulary`, `term`, `front`, `english`, `korean`, `單字` | `mitigate` |
| `pos` | Optional | `pos`, `part of speech`, `詞性` | `v.` |
| `phonetic` | Optional | `phonetic`, `ipa`, `kk`, `pronunciation`, `romanization`, `音標`, `羅馬拼音` | `/ˈmɪt.ɪ.ɡeɪt/` |
| `meaning_zh` | Optional | `meaning_zh`, `meaning`, `back`, `translation`, `中文`, `釋義`, `解釋` | `減輕；緩和` |
| `meaning_en` | Optional | `meaning_en`, `definition`, `英文解釋` | `to make less severe` |
| `example_en` | Optional | `example_en`, `example`, `sentence`, `例句` | `Rate limiting helps mitigate abuse.` |
| `example_zh` | Optional | `example_zh`, `例句中譯`, `例句翻譯`, `例句中文` | `速率限制有助於緩解濫用。` |
| `unit` | Optional | `unit`, `lesson`, `單元` *(integer ≥ 1, default `1`)* | `1` |

> **Headerless CSV also works**: Columns map positionally as `word, meaning_zh, pos (or example_en), example_en, example_zh, phonetic, meaning_en, unit`.

- **Downloadable template**: [sample-custom-deck.csv](examples/sample-custom-deck.csv)

```csv
word,pos,phonetic,meaning_zh,meaning_en,example_en,example_zh,unit
resilient,adj.,/rɪˈzɪl.jənt/,有韌性的；能迅速恢復的,able to recover quickly from difficult conditions or setbacks,"A resilient system keeps running even when one node fails.",具韌性的系統即使單一節點故障也能持續運作。,1
mitigate,v.,/ˈmɪt.ɪ.ɡeɪt/,減輕；緩和,"to make something less harmful, unpleasant, or severe","Rate limiting helps mitigate brute-force login attempts.",速率限制有助於緩解暴力破解登入攻擊。,1
idempotent,adj.,/ˌaɪ.dəmˈpoʊ.tənt/,冪等的（重複執行結果一致）,producing the same result even when applied multiple times,"Make sure your payment retry API is idempotent.",請確保付款重試 API 具備冪等性。,1
```

---

### Importing Directly from Google Sheets (Step-by-Step)

1. Prepare your sheet in **Google Sheets** using either Option A (word list) or Option B (full 8-column format).
2. Click **Share** → set General access to **"Anyone with the link → Viewer"**.
3. Copy the spreadsheet URL (any of the formats below work automatically):
   - Full edit/view link: `https://docs.google.com/spreadsheets/d/<SHEET_ID>/edit#gid=0`
   - Specific worksheet tab: enter the tab name in the app's **Sheet Tab** field (or append `#sheet=MyTab` to the URL)
   - Bare Spreadsheet ID: `<SHEET_ID>`
   - Direct HTTPS raw `.csv` / `.tsv` URL (e.g. from GitHub raw links)
4. In SelfLearner, open **Decks → `+` → Import CSV / Google Sheet**, paste the link, and tap **Import**.
5. Re-importing the same Google Sheet updates your deck smoothly while keeping all existing FSRS progress intact!

---

## 8. Syncing Across Devices (iCloud & Optional Self-Hosted Server)

```mermaid
flowchart LR
    iPhone["📱 iPhone"] <-->|"Option 1 (Default)<br/>Zero-Config Apple iCloud"| iCloud["☁️ Private iCloud Drive"] <--> iPad["📱 iPad"]
    iPhone <-->|"Option 2 (Optional Advanced)<br/>LAN or HTTPS Self-Hosted"| Server["🐳 SelfLearner Sync Server"] <--> iPad
```

- **iCloud Sync (Recommended for most users)**: Enabled out of the box in **Settings → iCloud Sync**. Merges FSRS progress, starred words, daily history, and custom decks privately inside your personal Apple iCloud container.
- **Self-Hosted Sync Server (Optional Advanced)**: Want multi-user accounts or full local data ownership on your home Mac, NAS, or VPS? Follow the [Self-Hosted Sync Server Guide](../README.md)!

---

## 9. Privacy, Tip Jar & Open-Source Attribution

- **Zero Data Collection**: SelfLearner contains **zero ads, zero analytics SDKs, and zero tracking**. Your learning progress stays on your device, your private iCloud account, or your own self-hosted server. Read the full [Privacy Policy](../PRIVACY.md).
- **Support the Author (Optional Tip Jar)**: Every feature in SelfLearner is 100% free. If the app helps your studies, you can optionally leave a one-time tip in **Settings → Support SelfLearner** via Apple In-App Purchase.
- **Open-Source & Data Attribution**:
  - **Spaced-Repetition Algorithms**: Uses **FSRS (Free Spaced Repetition Scheduler)** by Open Spaced Repetition (MIT License) with legacy compatibility for **Algorithm SM-2**, © Copyright SuperMemo World, 1991 (https://www.supermemo.com).
  - **Audio**: English neural pronunciations are generated with **Kokoro-82M** (Apache License 2.0). Full license text is available inside **Settings → Open-Source Licenses**.
  - **Word Frequency & Lexicon Data**: Built using **wordfreq** (Apache-2.0 code / CC-BY-SA 4.0 frequency data), **ECDICT** (MIT License), and **lemminflect** (MIT License). Example sentences, collocations, and multilingual translations are newly generated original content.
