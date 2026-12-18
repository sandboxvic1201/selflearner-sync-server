<div align="center">

# SelfLearner iOS App 使用教學

**結合 FSRS 間隔重複演算法、25,000+ 單字與 10,000+ 片語離線資料庫、Kokoro 自然神經語音與鎖屏循環聽力，陪你高效累積英文實力。**

[English](APP_GUIDE.md) · **繁體中文** · [简体中文](APP_GUIDE.zh-CN.md) · [日本語](APP_GUIDE.ja.md) · [한국어](APP_GUIDE.ko.md)

[← 返回自架同步伺服器指南](../README.zh-TW.md)

<br/>

<img src="images/app-guide-hero.jpg" alt="SelfLearner iOS App 功能總覽" width="100%"/>

</div>

---

> [!TIP]
> **完全免費、離線優先、零廣告、零追蹤**
> 一般使用者**完全不需要**註冊帳號或架設伺服器！打開 App 後即可從雲端牌組庫一鍵下載（例如 **4000 核心英語單字** 或 **常用英文片語 Top 500**）與離線語音包，並預設支援 **iCloud 自動跨裝置同步**。

---

## 目錄

- [1. 快速開始與下載雲端牌組](#1-快速開始與下載雲端牌組)
- [2. 字卡複習與 FSRS 間隔重複](#2-字卡複習與-fsrs-間隔重複)
- [3. 多義詞義分卡與點字即查](#3-多義詞義分卡與點字即查)
- [4. 通勤鎖屏循環播放（免看螢幕練聽力）](#4-通勤鎖屏循環播放免看螢幕練聽力)
- [5. 單字庫／片語庫瀏覽與測驗模式](#5-單字庫片語庫瀏覽與測驗模式)
- [6. 切換 5 種學習語系（含免佔容量雲端語言包）](#6-切換-5-種學習語系含免佔容量雲端語言包)
- [7. 自訂牌組：CSV / TSV、Google 試算表與 .apkg 匯入匯出（附範例）](#7-自訂牌組csv--tsvgoogle-試算表與-apkg-匯入匯出附範例)
- [8. 跨裝置同步（iCloud 與選配自架伺服器）](#8-跨裝置同步icloud-與選配自架伺服器)
- [9. 隱私權、自由贊助與開源授權](#9-隱私權自由贊助與開源授權)

---

## 1. 快速開始與下載雲端牌組

1. 切換到 **牌組（Decks）** 分頁，即可一鍵下載精選 **雲端公開牌組**：
   - **常用英文片語・慣用語 Top 500**（含多義分卡共 `659` 張）
   - **4000 核心英語單字**（含多義分卡共 `4,249` 張）
   - **TOEIC 600**、**Oxford 3000**、**Longman 3000**、**NGSL**、**IELTS**、**TOEFL**、**GRE**
   - **日本五十音**（平假名、片假名、濁音、半濁音與拗音共 `104` 張，附完整發音）
2. 點選下載後會透過高速 `.tar` 語音封包下載 **Kokoro-82M 自然女聲發音**，**支援鎖屏背景下載**，不需一直停留在畫面等待。
3. 若目前使用行動數據而非 Wi-Fi，App 會在下載前顯示預估容量並提醒確認，避免誤耗流量。

<p align="center">
  <img src="images/app-decks-zh-tw.jpg" alt="SelfLearner 牌組與雲端字庫畫面" width="320"/><br/>
  <sub><b>牌組分頁：</b>管理已安裝牌組、一鍵下載雲端牌組與離線語音包。</sub>
</p>

---

## 2. 字卡複習與 FSRS 間隔重複

SelfLearner 採用現代 **FSRS（Free Spaced Repetition Scheduler）** 演算法，精準推算每張卡片的記憶穩定度與遺忘曲線，只在快忘記前安排複習。

<table>
  <tr>
    <td align="center" width="50%">
      <img src="images/app-study-front-zh-tw.jpg" alt="字卡正面畫面" width="320"/><br/>
      <sub><b>字卡正面：</b>大字體單字、音標、語音控制，以及不破題的多義常見片語提示（<code>💬 defer payment  1/2</code>）。</sub>
    </td>
    <td align="center" width="50%">
      <img src="images/app-study-back-zh-tw.jpg" alt="字卡背面畫面" width="320"/><br/>
      <sub><b>字卡背面：</b>中英釋義、高頻搭配詞、高亮例句與 4 段 FSRS 評分按鈕。</sub>
    </td>
  </tr>
</table>

### 四段記憶評分按鈕

| 按鈕 | 適用情況 | 排程效果 |
|---|---|---|
| **重來（Again）** | 忘記或答錯 | 短時間內再次出現加強記憶 |
| **困難（Hard）** | 想了很久才答對 | 安排較短的複習間隔 |
| **良好（Good）** | 正常回憶起來 | 依照 FSRS 最佳遺忘曲線拉長間隔 |
| **簡單（Easy）** | 一秒反射答對 | 大幅拉長下次複習天數 |

### 字卡設定選單（`⚙`）
學習時點擊右上角 **字卡設定**，可集中操作：
- **加星號收藏**重點字卡（移至選單內避免誤觸）
- **太簡單跳過**已完全熟記的單字
- **手動拆分詞義卡**（將同字不同意思拆成獨立卡片）
- 調整**字體大小**、**各牌組獨立語速**與**每日新字上限**

---

## 3. 多義詞義分卡與點字即查

- **全字庫預先多義分卡**：已將超過 **1,570** 個常見多義詞（如 `defer`、`bark`、`charge`、`spring`、`run`）拆成獨立詞義卡片，**每一個意思皆有獨立的 FSRS 學習進度**、專屬例句、搭配片語與獨立 Kokoro 發音。
- **常見片語正面提示**：多義卡正面只顯示純英文高頻搭配（例如 `💬 defer payment  1/2` 與 `💬 defer to authority  2/2`），讓你知道這張卡考的是哪個語境，又不會提前洩漏中文答案。
- **同字異義清單跳轉**：在卡片背面點擊「**N 張詞義卡**」標籤，即可展開該單字所有不同詞義的清單，直接跳轉檢視任一張同字異義卡，並可一鍵返回原本進度。
- **英文釋義／例句點字即查**：看到背面英文釋義、片語或例句中有不懂的英文單字，**直接點擊該單字**即可即時查詢內建 25,000 字庫與 10,000 片語庫、試聽發音或加入牌組，查完點「返回原卡片」即可無縫回到原本複習頁面。

---

## 4. 通勤鎖屏循環播放（免看螢幕練聽力）

適合搭車、散步、運動或做家事時用「聽」的強化記憶：

1. 從學習頁或牌組頁開啟 **循環播放（Loop Listening）**。
2. 自由勾選 **單一牌組、多個牌組或全部牌組**，並可進一步**指定各牌組內的特定單元（Unit）**精準聽讀。
3. 可依 **待複習／學習中**、**今日複習過**、**已加星號** 或 **最大間隔天數** 篩選（自動過濾已經背熟的長間隔卡片）。
4. 自訂 **單字／例句播放順序**、**語速**、**間隔停頓秒數** 與 **睡眠定時器**。
5. 鎖定螢幕後仍會持續背景播放，並完整支援 **鎖屏畫面與 AirPods 暫停／播放／上下一首** 控制。

---

## 5. 單字庫／片語庫瀏覽與測驗模式

- **字庫瀏覽（`字庫` 分頁）**：離線秒搜全部 **25,139 個英文單字** 與 **10,185 個片語慣用語**，支援單筆試聽、收藏與**批次勾選加入自訂牌組**（連結引用零重複佔空間）。
- **測驗模式（`測驗` 分頁）**：依單元進行 **字義選擇**、**聽力測驗** 或 **拼寫測驗**，即時記錄答對率。

---

## 6. 切換 5 種學習語系（含免佔容量雲端語言包）

進入 **設定 → 語言與地區** 即可自由切換學習模式：

| 語言模式 | 地區慣用語 | 提供方式 | 覆蓋率 |
|---|---|---|---|
| **純英文（English Only，預設）** | 美國 (`en-US`)、英國 (`en-GB`) | App 內建 | 100% 介面＋全英釋義（完全不出現非英文） |
| **英文 + 繁體中文** | 台灣 (`zh-Hant-TW`)、香港 (`zh-Hant-HK`) | 雲端一鍵下載（`~2.4 MB`） | 100% 介面＋25,139 單字＋10,185 片語 |
| **英文 + 简体中文** | 中國大陸 (`zh-Hans-CN`)、新加坡 (`zh-Hans-SG`) | 雲端一鍵下載（`~2.4 MB`） | 100% 介面＋25,139 單字＋10,185 片語 |
| **英文 + 日本語** | 日本 (`ja-JP`) | 雲端一鍵下載（`~2.6 MB`） | 100% 介面＋25,139 單字＋10,185 片語 |
| **英文 + 한국어** | 韓國 (`ko-KR`) | 雲端一鍵下載（`~2.4 MB`） | 100% 介面＋25,139 單字＋10,185 片語 |

> App 預設僅內建 **純英文** 以維持全球安裝包輕量；繁體中文、簡體中文、日文與韓文皆採用一鍵下載的輕量雲端語言包，下載後即 100% 離線運作。

---

## 7. 自訂牌組：CSV / TSV、Google 試算表與 .apkg 匯入匯出（附範例）

SelfLearner 完整支援打造並持續維護專屬的 **自訂牌組（Custom Decks）**，不論是考試單字表、工作專業術語、閱讀生詞筆記或團隊共編字彙表都能輕鬆管理：

- **從內建字庫／片語庫建立**：在 **牌組 → `+`** 建立自訂牌組後，可從 25,139 單字庫與 10,185 片語庫單筆或批次加入（連結引用、零重複佔用空間）。
- **離線匯入 CSV / TSV 檔** 或 **直接連動 Google 試算表（免架伺服器！）**：支援以下兩種彈性格式。
- **離線匯入 `.apkg` / `.colpkg` 字卡套件**：可匯入完整卡片與複習紀錄，或選**「僅匯入進度」**直接對應到內建字庫。
- **離線匯出備份**：隨時可將任何牌組本機匯出為 **CSV**（UTF-8 BOM 並內建試算表公式注入防護）或 **JSON**。

---

### 格式 A — 單字清單 CSV（自動對應內建 25,000 字庫，免自己填解釋）

只要貼上英文單字清單（每行一字、逗號分隔，或含 `word` 欄位），SelfLearner 會自動透過詞形還原索引匹配變化形（如 `running` → `run`、`criteria` → `criterion`），連同**預先拆分的多義詞卡、釋義、Kokoro 自然發音與全 5 語系翻譯**一次自動補齊！

- **支援標題別名**：`word`（`headword`、`vocab`、`term`、`front`、`english`、`單字`、`英文`）、選用 `word_db_id`（`word_id`、`id`），以及選用篩選欄 `include`（`selected`、`enabled`、`勾選`、`是否收錄` —— 填入 `no`、`false`、`0`、`n`、`skip`、`否`、`x` 的列會自動略過）。
- **下載範例檔**：[sample-wordlist.csv](examples/sample-wordlist.csv)

```csv
word,include,notes
resilient,yes,Core engineering & everyday word
defer,yes,Matches both split senses (defer payment & defer to authority)
ubiquitous,yes,High-frequency academic adjective
pragmatic,yes,Practical approach
already_known_word,no,Rows marked no / false / 0 / skip are excluded automatically
```

---

### 格式 B — 完整自訂字卡 CSV / TSV（自填解釋、例句與單元）

適合專業領域名詞、非英文語言或自寫筆記；採用標準 8 欄 UTF-8 CSV/TSV 格式（自動偵測逗號 `,` 或 Tab `\t` 分隔；若欄位內容本身含有逗號，請以雙引號 `"..."` 包覆）。

| 欄位名稱 | 是否必填 | 支援的標題別名（不分大小寫） | 範例 |
|---|---|---|---|
| `word` | **必填** | `word`, `vocab`, `vocabulary`, `term`, `front`, `english`, `korean`, `單字` | `mitigate` |
| `pos` | 選填 | `pos`, `part of speech`, `詞性` | `v.` |
| `phonetic` | 選填 | `phonetic`, `ipa`, `kk`, `pronunciation`, `romanization`, `音標`, `羅馬拼音` | `/ˈmɪt.ɪ.ɡeɪt/` |
| `meaning_zh` | 選填 | `meaning_zh`, `meaning`, `back`, `translation`, `中文`, `中文解釋`, `釋義`, `解釋` | `減輕；緩和` |
| `meaning_en` | 選填 | `meaning_en`, `definition`, `英文解釋` | `to make less severe` |
| `example_en` | 選填 | `example_en`, `example`, `sentence`, `例句` | `Rate limiting helps mitigate abuse.` |
| `example_zh` | 選填 | `example_zh`, `例句中譯`, `例句翻譯`, `例句中文` | `速率限制有助於緩解濫用。` |
| `unit` | 選填 | `unit`, `lesson`, `單元` *（正整數 ≥ 1，預設 `1`）* | `1` |

> **無標題列也能直接匯入**：系統會自動依序對應 `單字, 中文解釋, 詞性(或例句), 英文例句, 例句翻譯, 音標, 英文解釋, 單元`。

- **下載範例檔**：[sample-custom-deck.csv](examples/sample-custom-deck.csv)

```csv
word,pos,phonetic,meaning_zh,meaning_en,example_en,example_zh,unit
resilient,adj.,/rɪˈzɪl.jənt/,有韌性的；能迅速恢復的,able to recover quickly from difficult conditions or setbacks,"A resilient system keeps running even when one node fails.",具韌性的系統即使單一節點故障也能持續運作。,1
mitigate,v.,/ˈmɪt.ɪ.ɡeɪt/,減輕；緩和,"to make something less harmful, unpleasant, or severe","Rate limiting helps mitigate brute-force login attempts.",速率限制有助於緩解暴力破解登入攻擊。,1
idempotent,adj.,/ˌaɪ.dəmˈpoʊ.tənt/,冪等的（重複執行結果一致）,producing the same result even when applied multiple times,"Make sure your payment retry API is idempotent.",請確保付款重試 API 具備冪等性。,1
```

---

### Google 試算表直接匯入步驟

1. 在 **Google 試算表（Google Sheets）** 中依上述格式 A（單字清單）或格式 B（完整 8 欄）建立表格。
2. 點擊右上角 **共用（Share）** → 將一般存取權設為 **「知道連結的任何人 → 檢視者」**。
3. 複製網址（以下格式全部自動支援）：
   - 完整網址：`https://docs.google.com/spreadsheets/d/<試算表ID>/edit#gid=0`
   - 指定特定工作表分頁：於 App 的 **工作表名稱（Tab）** 欄位填入分頁名稱（或在網址尾端加上 `#sheet=分頁名`）
   - 僅貼上純試算表 ID：`<試算表ID>`
   - 直接 HTTPS 原始 `.csv` / `.tsv` 連結（例如 GitHub Raw CSV）
4. 在 App 開啟 **牌組 → `+` → 匯入 CSV / Google 試算表**，貼上連結並點 **匯入** 即可。
5. 日後在試算表新增單字後，再次匯入同一份試算表就會自動更新牌組並完整保留既有的 FSRS 學習進度！

---

## 8. 跨裝置同步（iCloud 與選配自架伺服器）

```mermaid
flowchart LR
    iPhone["📱 iPhone"] <-->|"方式一（預設推薦）<br/>免設定 Apple iCloud"| iCloud["☁️ 個人私密 iCloud Drive"] <--> iPad["📱 iPad"]
    iPhone <-->|"方式二（進階選配）<br/>區網或 HTTPS 自架伺服器"| Server["🐳 SelfLearner Sync Server"] <--> iPad
```

- **iCloud 同步（多數人推薦）**：在 **設定 → iCloud 同步** 開啟即可，學習進度、星號與自訂牌組全程存於您個人 Apple iCloud 容器中，自動跨裝置合併。
- **自架同步伺服器（進階選配）**：若想自行在家中電腦、NAS 或 VPS 掌控資料與多帳號，請參閱 [自架同步伺服器完整指南](../README.zh-TW.md)。

---

## 9. 隱私權、自由贊助與開源授權

- **零追蹤、零廣告**：App 不含任何廣告 SDK 或第三方分析工具，不蒐集使用者個資，詳見 [隱私權政策（Privacy Policy）](../PRIVACY.md)。
- **自由贊助作者**：SelfLearner 核心功能 100% 免費無鎖功能；若這個工具對您的學習有幫助，可在 **設定 → 贊助支持開發者** 透過 Apple 官方 App 內購隨喜請喝咖啡。
- **開源與資料授權署名**：
  - **間隔重複演算法**：採用 Open Spaced Repetition 社群之 **FSRS（Free Spaced Repetition Scheduler）**（MIT License），並相容 **Algorithm SM-2**, © Copyright SuperMemo World, 1991 (https://www.supermemo.com)。
  - **語音模型**：英文自然神經語音採用 **Kokoro-82M**（Apache License 2.0）產生，完整授權全文可於 App 內 **設定 → 開源授權資訊** 查閱。
  - **詞頻與詞典資料**：詞表與詞形參考 **wordfreq**（程式碼 Apache-2.0／詞頻資料 CC-BY-SA 4.0）、**ECDICT**（MIT License）與 **lemminflect**（MIT License）；例句、搭配片語與多語翻譯均為全新原創生成內容。
