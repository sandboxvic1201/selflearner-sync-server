<div align="center">

# SelfLearner iOS App 使用指南

**融合 FSRS 间隔重复算法、25,000+ 词库与 10,000+ 短语离线数据库、Kokoro 自然神经语音及锁屏循环听力，助你高效积累英语词汇。**

[English](APP_GUIDE.md) · [繁體中文](APP_GUIDE.zh-TW.md) · **简体中文** · [日本語](APP_GUIDE.ja.md) · [한국어](APP_GUIDE.ko.md)

[← 返回自托管同步服务器指南](../README.zh-CN.md)

<br/>

<img src="images/app-guide-hero.jpg" alt="SelfLearner iOS App 功能总览" width="100%"/>

</div>

---

> [!TIP]
> **完全免费、离线优先、零广告、零追踪**
> 普通用户**无需**注册账号或搭建服务器！打开 App 即可从云端牌组库一键下载（例如 **4000 核心英语单词** 或 **常用英文短语·习语 Top 500**）及离线音频包，并默认支持 **iCloud 自动跨设备同步**。

---

## 目录

- [1. 快速开始与下载云端牌组](#1-快速开始与下载云端牌组)
- [2. 卡片复习与 FSRS 间隔重复](#2-卡片复习与-fsrs-间隔重复)
- [3. 多义词义分卡与点词即查](#3-多义词义分卡与点词即查)
- [4. 通勤锁屏循环播放（免看屏幕练听力）](#4-通勤锁屏循环播放免看屏幕练听力)
- [5. 词库／短语库浏览与测验模式](#5-词库短语库浏览与测验模式)
- [6. 切换 5 种学习语言（含轻量云端语言包）](#6-切换-5-种学习语言含轻量云端语言包)
- [7. 自定义牌组：CSV / TSV、Google 表格与 .apkg 导入导出（附示例）](#7-自定义牌组csv--tsvgoogle-表格与-apkg-导入导出附示例)
- [8. 跨设备同步（iCloud 与可选自托管服务器）](#8-跨设备同步icloud-与可选自托管服务器)
- [9. 隐私保护、赞赏支持与开源协议](#9-隐私保护赞赏支持与开源协议)

---

## 1. 快速开始与下载云端牌组

1. 切换到 **牌组（Decks）** 标签页，可一键下载精选 **云端公开牌组**：
   - **常用英文短语·习语 Top 500**（含多义分卡共 `659` 张）
   - **4000 核心英语单词**（含多义分卡共 `4,249` 张）
   - **TOEIC 600**、**Oxford 3000**、**Longman 3000**、**NGSL**、**IELTS**、**TOEFL**、**GRE**
   - **日本五十音**（平假名、片假名、浊音、半浊音与拗音共 `104` 张，附完整发音）
2. 点击下载后会通过高速 `.tar` 音频包下载 **Kokoro-82M 自然女声发音**，**支持锁屏后台下载**，无需停留在前台等待。
3. 若当前使用移动数据而非 Wi-Fi，App 会在下载大体积音频包前提示预估大小并请求确认，避免误耗流量。

<p align="center">
  <img src="images/app-decks-zh-cn.jpg" alt="SelfLearner 牌组与云端词库界面" width="320"/><br/>
  <sub><b>牌组页：</b>管理已安装牌组、一键下载云端牌组并查看离线音频就绪状态。</sub>
</p>

---

## 2. 卡片复习与 FSRS 间隔重复

SelfLearner 采用现代 **FSRS（Free Spaced Repetition Scheduler）** 算法，精准推算每张卡片的记忆稳定性与遗忘曲线，在即将遗忘前安排复习。

<table>
  <tr>
    <td align="center" width="50%">
      <img src="images/app-study-front-zh-cn.jpg" alt="卡片正面界面" width="320"/><br/>
      <sub><b>卡片正面：</b>大字体单词、音标、语音按钮，以及不剧透的多义常用短语提示（<code>💬 defer payment  1/2</code>）。</sub>
    </td>
    <td align="center" width="50%">
      <img src="images/app-study-back-zh-cn.jpg" alt="卡片背面界面" width="320"/><br/>
      <sub><b>卡片背面：</b>中英释义、高频搭配短语、高亮例句与 4 档 FSRS 评分按钮。</sub>
    </td>
  </tr>
</table>

### 四档记忆评分

| 评分 | 适用情况 | 调度效果 |
|---|---|---|
| **重来（Again）** | 忘记或答错 | 短时间内在当前轮次重新出现以强化记忆 |
| **困难（Hard）** | 思考较久才想起 | 安排较短的下次复习间隔 |
| **良好（Good）** | 正常回忆起释义 | 按 FSRS 最优曲线自然拉长间隔 |
| **简单（Easy）** | 瞬间脱口而出 | 大幅拉长下次复习天数 |

### 字卡设置菜单（`⚙`）
学习时点击右上角 **字卡设置** 可集中管理：
- **收藏星标**重点词汇（收纳进菜单防误触）
- **太简单跳过**已彻底掌握的单词
- **手动拆分词义卡**（按需新建独立词义卡片）
- 调节**字体大小**、**各牌组独立语速**与**每日新词上限**

---

## 3. 多义词义分卡与点词即查

- **全词库预拆多义卡**：已将超过 **1,570** 个高频多义词（如 `defer`、`bark`、`charge`、`spring`、`run`）拆分为独立词义卡，**每个词义拥有各自独立的 FSRS 进度**、专属例句、常用短语与独立 Kokoro 发音。
- **常用短语正面提示**：多义卡正面只展示纯英文高频搭配（如 `💬 defer payment  1/2` 与 `💬 defer to authority  2/2`），明确提示当前考查语境且绝不提前剧透中文意思。
- **同词异义列表跳转**：在卡片背面点击「**N 张词义卡**」胶囊，即可展开该单词全部词义列表，直接跳转查看任意一张同词异义卡，并可一键返回原卡片。
- **英文释义／例句点词即查**：阅读背面英文释义、短语或例句时遇到生词，**直接点击该英文单词**即可即时查阅内置 25,000 词库与 10,000 短语库、播放发音或加入牌组，查完点「返回原卡片」即可无缝回到复习位置。

---

## 4. 通勤锁屏循环播放（免看屏幕练听力）

适合通勤、散步、健身或做家务时用听觉高效复习：

1. 在学习页或牌组页打开 **循环播放（Loop Listening）**。
2. 自由勾选 **单个牌组、多个牌组或全部牌组**，并可进一步**选择各个牌组内的特定单元（Unit）**精准精听。
3. 支持按 **待复习／学习中**、**今日复习过**、**已标星** 或 **最大间隔天数** 筛选（自动跳过已长期记牢的单词）。
4. 自定义 **单词／例句播放顺序**、**语速**、**停顿间隔** 与 **睡眠定时**。
5. 锁屏后仍可在后台流畅播放，并完整支持 **锁屏界面与 AirPods 播放／暂停／切歌** 控制。

---

## 5. 词库／短语库浏览与测验模式

- **词库浏览（`字库` 标签页）**：离线瞬时搜索全部 **25,139 个英语单词** 与 **10,185 个常用短语习语**，支持单条试听、标星以及**批量勾选加入自定义牌组**（引用链接零重复占用空间）。
- **测验模式（`测验` 标签页）**：按单元进行 **词义选择**、**听力测验** 或 **拼写测验** 并统计正确率。

---

## 6. 切换 5 种学习语言（含轻量云端语言包）

进入 **设置 → 语言与地区** 自由切换：

| 语言模式 | 地区用语 | 获取方式 | 覆盖率 |
|---|---|---|---|
| **纯英文（English Only，默认）** | 美国 (`en-US`)、英国 (`en-GB`) | App 内置 | 100% 界面＋纯英释义（零非英文泄露） |
| **英文 + 繁體中文** | 台湾 (`zh-Hant-TW`)、香港 (`zh-Hant-HK`) | 云端一键下载（`~2.4 MB`） | 100% 界面＋25,139 单词＋10,185 短语 |
| **英文 + 简体中文** | 中国大陆 (`zh-Hans-CN`)、新加坡 (`zh-Hans-SG`) | 云端一键下载（`~2.4 MB`） | 100% 界面＋25,139 单词＋10,185 短语 |
| **英文 + 日本語** | 日本 (`ja-JP`) | 云端一键下载（`~2.6 MB`） | 100% 界面＋25,139 单词＋10,185 短语 |
| **英文 + 한국어** | 韩国 (`ko-KR`) | 云端一键下载（`~2.4 MB`） | 100% 界面＋25,139 单词＋10,185 短语 |

> App 默认仅内置 **纯英文** 以保持安装包轻巧；繁体中文、简体中文、日文与韩文均支持云端一键下载，下载后全部界面与 35,324 张卡片均 100% 离线可用。

---

## 7. 自定义牌组：CSV / TSV、Google 表格与 .apkg 导入导出（附示例）

SelfLearner 完整支持创建与维护专属的 **自定义牌组（Custom Decks）**，无论是备考词表、工作专业术语、阅读生词本还是团队共享词汇表都能轻松管理：

- **从内置词库／短语库创建**：在 **牌组 → `+`** 新建牌组后，可从 25,139 词库与 10,185 短语库单条或批量添加（引用链接、零重复占空间）。
- **离线导入 CSV / TSV 文件** 或 **直接联动 Google 表格（无需服务器！）**：支持以下两种灵活格式。
- **离线导入 `.apkg` / `.colpkg` 卡片包**：支持导入完整卡片与复习记录，或选**「仅导入进度」**直接映射到内置词库。
- **离线导出备份**：随时在设备本地将任意牌组导出为 **CSV**（UTF-8 BOM 且内置表格公式注入防护）或 **JSON**。

---

### 格式 A — 单词清单 CSV（自动匹配内置 25,000 词库，免手动填释义）

只需列出英文单词（每行一词、逗号分隔，或包含 `word` 列），SelfLearner 会通过内置词形还原索引自动匹配变形（如 `running` → `run`、`criteria` → `criterion`），并自动关联**多义词分卡、释义、Kokoro 自然发音与全 5 种语言翻译**！

- **支持表头别名**：`word`（`headword`、`vocab`、`term`、`front`、`english`、`單字`、`英文`）、可选 `word_db_id`（`word_id`、`id`）以及可选筛选列 `include`（`selected`、`enabled`、`勾選`、`是否收錄` —— 填入 `no`、`false`、`0`、`n`、`skip`、`否`、`x` 的行将自动跳过）。
- **下载示例文件**：[sample-wordlist.csv](examples/sample-wordlist.csv)

```csv
word,include,notes
resilient,yes,Core engineering & everyday word
defer,yes,Matches both split senses (defer payment & defer to authority)
ubiquitous,yes,High-frequency academic adjective
pragmatic,yes,Practical approach
already_known_word,no,Rows marked no / false / 0 / skip are excluded automatically
```

---

### 格式 B — 完整自定义卡片 CSV / TSV（自定义释义、例句与单元）

适合专业术语、非英语词汇或个人笔记；采用标准 8 列 UTF-8 CSV/TSV 格式（自动识别逗号 `,` 或制表符 `\t` 分隔；字段内含逗号时请用双引号 `"..."` 包裹）。

| 列名 | 是否必填 | 支持的表头别名（不区分大小写） | 示例 |
|---|---|---|---|
| `word` | **必填** | `word`, `vocab`, `vocabulary`, `term`, `front`, `english`, `korean`, `單字` | `mitigate` |
| `pos` | 可选 | `pos`, `part of speech`, `詞性` | `v.` |
| `phonetic` | 可选 | `phonetic`, `ipa`, `kk`, `pronunciation`, `romanization`, `音標`, `羅馬拼音` | `/ˈmɪt.ɪ.ɡeɪt/` |
| `meaning_zh` | 可选 | `meaning_zh`, `meaning`, `back`, `translation`, `中文`, `釋義`, `解釋` | `减轻；缓和` |
| `meaning_en` | 可选 | `meaning_en`, `definition`, `英文解釋` | `to make less severe` |
| `example_en` | 可选 | `example_en`, `example`, `sentence`, `例句` | `Rate limiting helps mitigate abuse.` |
| `example_zh` | 可选 | `example_zh`, `例句中譯`, `例句翻譯`, `例句中文` | `速率限制有助于缓解滥用。` |
| `unit` | 可选 | `unit`, `lesson`, `單元` *（正整数 ≥ 1，默认 `1`）* | `1` |

> **无表头 CSV 也可直接导入**：默认按顺序映射为 `word, meaning_zh, pos(或 example_en), example_en, example_zh, phonetic, meaning_en, unit`。

- **下载示例文件**：[sample-custom-deck.csv](examples/sample-custom-deck.csv)

```csv
word,pos,phonetic,meaning_zh,meaning_en,example_en,example_zh,unit
resilient,adj.,/rɪˈzɪl.jənt/,有韧性的；能迅速恢复的,able to recover quickly from difficult conditions or setbacks,"A resilient system keeps running even when one node fails.",具韧性的系统即使单一节点故障也能持续运行。,1
mitigate,v.,/ˈmɪt.ɪ.ɡeɪt/,减轻；缓和,"to make something less harmful, unpleasant, or severe","Rate limiting helps mitigate brute-force login attempts.",速率限制有助于缓解暴力破解登录攻击。,1
idempotent,adj.,/ˌaɪ.dəmˈpoʊ.tənt/,幂等的（重复执行结果一致）,producing the same result even when applied multiple times,"Make sure your payment retry API is idempotent.",请确保付款重试 API 具备幂等性。,1
```

---

### Google 表格直接导入步骤

1. 在 **Google 表格（Google Sheets）** 中按格式 A（单词清单）或格式 B（完整 8 列）创建表格。
2. 点击右上角 **共享（Share）** → 将常规访问权限设为 **「知道链接的任何人 → 查看者」**。
3. 复制链接（以下格式均自动支持）：
   - 完整链接：`https://docs.google.com/spreadsheets/d/<表格ID>/edit#gid=0`
   - 指定工作表标签页：在 App 的 **工作表名称（Tab）** 栏填入标签名（或在链接末尾加上 `#sheet=标签名`）
   - 仅粘贴纯表格 ID：`<表格ID>`
   - 直接 HTTPS `.csv` / `.tsv` 原始链接（如 GitHub Raw CSV）
4. 在 App 中打开 **牌组 → `+` → 导入 CSV / Google 表格**，粘贴链接并点击 **导入**。
5. 后续在表格中增改单词后，重新导入同一份表格即可自动更新牌组并完整保留现有 FSRS 学习进度！

---

## 8. 跨设备同步（iCloud 与可选自托管服务器）

```mermaid
flowchart LR
    iPhone["📱 iPhone"] <-->|"方式一（默认推荐）<br/>免配置 Apple iCloud"| iCloud["☁️ 个人私密 iCloud Drive"] <--> iPad["📱 iPad"]
    iPhone <-->|"方式二（高级可选）<br/>局域网或 HTTPS 自托管"| Server["🐳 SelfLearner Sync Server"] <--> iPad
```

- **iCloud 同步（大多数用户推荐）**：在 **设置 → iCloud 同步** 开启即可，进度、星标与自定义牌组私密保存在您的个人 Apple iCloud 容器中，自动跨设备合并。
- **自托管同步服务器（高级可选）**：如需在家中电脑、NAS 或 VPS 上自主管理数据与多账号，请查看 [自托管同步服务器指南](../README.zh-CN.md)。

---

## 9. 隐私保护、赞赏支持与开源协议

- **零广告、零追踪**：App 不集成任何广告或第三方统计 SDK，不收集用户隐私数据，详见 [隐私政策（Privacy Policy）](../PRIVACY.md)。
- **自愿赞赏作者**：核心功能 100% 免费开放；如果这款 App 对您的学习有帮助，欢迎在 **设置 → 赞助支持开发者** 通过 Apple 应用内购买随心请喝一杯咖啡。
- **开源与数据许可归属**：
  - **间隔重复算法**：采用 Open Spaced Repetition 社区的 **FSRS（Free Spaced Repetition Scheduler）**（MIT License），并兼容 **Algorithm SM-2**, © Copyright SuperMemo World, 1991 (https://www.supermemo.com)。
  - **语音模型**：英语自然神经发音由 **Kokoro-82M**（Apache License 2.0）生成，完整许可声明可在 App 内 **设置 → 开源许可信息** 查看。
  - **词频与词典数据**：词频与词形参考 **wordfreq**（代码 Apache-2.0 / 词频数据 CC-BY-SA 4.0）、**ECDICT**（MIT License）与 **lemminflect**（MIT License）；例句、短语搭配与多语翻译均为原创生成内容。
