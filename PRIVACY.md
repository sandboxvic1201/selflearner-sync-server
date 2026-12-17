# Privacy Policy — SelfLearner

**Effective Date:** December 17, 2026  
**Last Updated:** December 17, 2026

[English](#english) | [繁體中文](#繁體中文)

---

## English

SelfLearner ("the App") is an offline-first spaced-repetition vocabulary and flashcard learning app for iOS and iPadOS. We respect your privacy and designed the App so that **we do not collect, sell, share, or track your personal data**.

### 1. Data We Collect
**None.** SelfLearner does not require an account, does not contain advertisements, does not embed third-party analytics or tracking SDKs, and does not track you across apps or websites (`NSPrivacyTracking = false`, `NSPrivacyCollectedDataTypes = []`).

### 2. Local-First Storage
Your study progress, FSRS review schedules, custom flashcards, settings, and downloaded offline audio/language packs are stored locally on your device.

### 3. Optional iCloud Drive Sync
If you enable iCloud Drive sync, your study progress is stored exclusively in your own private Apple iCloud container (`iCloud.com.vic.SelfLearner`). The developer cannot read, access, or recover your iCloud data. iCloud storage is governed by [Apple's Privacy Policy](https://www.apple.com/legal/privacy/).

### 4. Optional Self-Hosted / LAN Sync Server
SelfLearner optionally allows you to connect to a self-hosted sync server that **you** operate (for example, on your own Mac, Linux machine, or Docker host over local Wi-Fi/LAN or your own HTTPS domain):
- iOS Local Network permission is requested only if you use local Wi-Fi/LAN sync.
- Any sync server URL, username, or token you enter is stored securely on your device (with credentials stored in the iOS Keychain) and transmitted solely to the server address you configure.
- The developer does not operate a centralized user-data sync server and never receives your synced study records.

### 5. Optional Offline Language Packs & Audio Packs
When you choose to download optional language packs or offline voice packs inside the App, the App fetches static, read-only files over HTTPS from a public Cloudflare R2 CDN (`audio.vic-cch.dev`). No user account, advertising identifier, or personal profile data is sent with these downloads. Standard CDN transport metadata (such as IP address for network delivery) is handled under [Cloudflare's Privacy Policy](https://www.cloudflare.com/privacypolicy/).

### 6. Custom Deck Imports
When you import custom decks from local files (CSV, TSV, JSON, or flashcard packages), files are processed directly on your device. If you paste a public Google Sheets link to import a deck, the App fetches that spreadsheet URL directly from your device on your explicit request.

### 7. Optional In-App Purchases (Tip Jar)
SelfLearner offers optional, voluntary Tip Jar contributions handled entirely through Apple's App Store and StoreKit 2. All billing and payment information is processed exclusively by Apple; the developer never receives or stores your payment details.

### 8. Children's Privacy
Because SelfLearner does not collect personal information from any user, it does not knowingly collect personal information from children under 13 (or the applicable age of digital consent in your jurisdiction).

### 9. Changes to This Policy
If we make material changes to this Privacy Policy, we will update this page and revise the "Last Updated" date above.

### 10. Contact
If you have questions about this Privacy Policy or the App, please open an issue on our official support repository:  
https://github.com/sandboxvic1201/selflearner-sync-server/issues

---

## 繁體中文

SelfLearner（以下簡稱「本 App」）是一款離線優先的間隔重複單字與字卡學習應用程式（iOS / iPadOS）。我們非常重視您的隱私，本 App 的核心設計原則為：**不收集、不販售、不分享、不追蹤任何個人資料**。

### 1. 我們收集哪些資料？
**不收集任何個人資料。** 本 App 不需要註冊帳號、不含任何廣告、未內嵌任何第三方分析或追蹤 SDK，也不會跨 App 或跨網站追蹤您（`NSPrivacyTracking = false`、`NSPrivacyCollectedDataTypes = []`）。

### 2. 本機優先儲存
您的學習進度、FSRS 複習排程、自訂牌組、設定值與下載的離線語言包／語音包，均直接儲存在您的裝置本機。

### 3. 選配功能：iCloud Drive 同步
若您主動開啟 iCloud Drive 同步，學習進度僅會儲存在**您個人的私有 iCloud 容器**（`iCloud.com.vic.SelfLearner`）中，開發者無法存取、檢視或取得您的 iCloud 內容。iCloud 服務受 [Apple 隱私權政策](https://www.apple.com/tw/legal/privacy/) 規範。

### 4. 選配功能：自架／區域網路同步伺服器
本 App 支援您自行連接由**您本人架設**的同步伺服器（例如家中 Wi-Fi 區網內的 Mac / Linux / Docker 伺服器或您自有的 HTTPS 網域）：
- 僅於您使用區網同步時，系統才會請求 iOS「區域網路」權限。
- 您輸入的伺服器網址、帳號與密碼／權杖皆儲存在裝置本機（憑證受 iOS Keychain 保護），且僅傳送至您自行指定的伺服器位址。
- 開發者不營運集中式使用者資料伺服器，也不會收到您的同步資料。

### 5. 選配功能：離線語言包與語音包下載
當您於 App 內選擇下載語言包或離線語音包時，App 會透過 HTTPS 從公開的 Cloudflare R2 CDN（`audio.vic-cch.dev`）下載靜態唯讀檔案，過程不附帶任何帳號、廣告識別碼或個人資訊。CDN 網路傳輸層的基本連線處理受 [Cloudflare 隱私權政策](https://www.cloudflare.com/privacypolicy/) 規範。

### 6. 自訂牌組匯入
從本機匯入 CSV、TSV、JSON 或字卡封包時，檔案完全於您的裝置端解析處理；若您貼上公開的 Google 試算表連結匯入牌組，App 僅會在您主動操作時由裝置直接向該網址讀取表格內容。

### 7. 選配功能：App 內購贊助（Tip Jar）
本 App 提供自願性的贊助（Tip Jar）內購項目，交易全程透過 Apple App Store 與 StoreKit 2 處理。開發者無法也不會取得或儲存您的付款卡號或帳單資訊。

### 8. 兒童隱私
由於本 App 不收集任何使用者的個人資料，因此不會收集未滿 13 歲（或當地法定年齡）兒童的個人資訊。

### 9. 隱私權政策修訂
若本政策有重大更新，我們將更新此頁面並標註最新修訂日期。

### 10. 聯絡方式
若您對本隱私權政策或本 App 有任何疑問，歡迎透過官方支援頁面聯繫：  
https://github.com/sandboxvic1201/selflearner-sync-server/issues
