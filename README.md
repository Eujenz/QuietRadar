# ⚡ QuietRadar

> **對抗演算法綁架 · 奪回資訊主控權**  
> 每天一份的科技商業情報：一篇深度專欄、幾則要聞、看得見佐證的趨勢。  
> 告別資訊焦慮、拒絕無效刷題、無人值守自動運轉。

---

## 📖 核心哲學

1. **來源優先**：以精選的獨立站點、科技專欄與論文為主菜。熱榜只用來回答「大眾有沒有在看」，不能單獨讓一則事件入選，也不會成為事實依據。
2. **槓鈴式選材**：約七成核心商業科技，三成跨領域材料（生物、農業、經濟）。
3. **一件事寫深，其他事寫清楚**：專欄只談一個主事件，其餘重要事件放進今日要聞，不再把互不相關的新聞湊成一個趨勢。
4. **可以查證**：佐證強度、趨勢升降、數字比對都由程式計算，查不到出處的數字會如實標示。
5. **低頻批次、看完即走**：平時安靜收集，每天只出刊一次。

---

## ✨ 2.0：以 TrendRadar 為收集底座

2.0 把收集層換成 [TrendRadar](https://github.com/sansan0/TrendRadar)（固定版本的相依套件），編輯台與交付層保留 QuietRadar 原有設計。

| 層 | 負責的事 | 由誰提供 |
| :--- | :--- | :--- |
| 收集 | 熱榜抓取、每日 SQLite、排名與在榜時間 | TrendRadar |
| 收集 | RSS、Feedly 備援、標題漏斗、原文補全 | QuietRadar |
| 事件 | 合併不同來源對同一件事的報導，計算佐證強度 | QuietRadar（熱度加權用 TrendRadar） |
| 趨勢 | 主題升降溫、連續追蹤天數、熱榜溫差 | QuietRadar（主題規則語法用 TrendRadar） |
| 編輯台 | 撰稿、審稿退回一次、來源契約、在地化洗滌 | QuietRadar |
| 交付 | 電子報、Bark 倒序推播、網站、分享圖 | QuietRadar |

### 1. 每期內容
1. **專欄**：深寫一個主事件，包含反面證據與限制，附論文式角注。
2. **今日要聞**：3～5 則，各自說明發生什麼、為什麼重要、還不確定什麼，並附佐證強度，例如「2 個獨立來源 · 同時在知乎熱榜，最高第 3 名 · 第 2 天追蹤」。
3. **趨勢雷達**：追蹤主題與過去 7 次紀錄相比的升降溫。累積滿 3 天才會開始判斷。
4. **熱榜溫差**：大眾正在討論、但精選來源還沒報導的話題，只列標題。
5. **資料透明度**：掃描量、連線失敗的來源、比對不到出處的數字。

### 2. 審稿
模型交稿後，程式會檢查來源代碼、數字是否出現在所引用的原文、標題是否又落入近期寫濫的句型。有問題就附上意見退回修改一次；引用違規的稿子絕不出刊。數字檢查只看「有沒有出現在原文」，不判斷語意是否正確，仍請以原文為準。

### 3. 語言洗滌
OpenCC 轉換加上台灣用語對照，去除公關詞與亢奮 Emoji，驚嘆號改為句號。

### 4. 極致手機閱讀體驗（多裝置 Bark 倒序推送）
* **多裝置支援**：支援單一或多組 Bark Device Key 同步推播。
* **智慧安全分頁**：依據 UTF-8 位元組（≤ 2,400 bytes）自動切分長文，徹底避免 Apple APNs 4KB 與 Bark Nginx 413 限制。
* **倒序排列機制**：多頁推播時採倒序發送（例如 5 → 4 → 3 → 2 → 1），確保手機 iOS 通知中心依序自頂向下連貫閱讀。

### 5. 現代化視覺控制台 (Web GUI)
* 內建基於輕量高效的原生 Web GUI（`python app.py`），提供完整設定面板、串流日誌檢視、訂閱來源編輯、Prompt 模板熱切換與一鍵推播測試。

---

### 6. 自動維護的文章網站（自動選題 × 圖文文章 × GitHub Pages）
* **自動選題**：`topic_planner.py` 會把近期已寫過的主線與分類分布交給 LLM，要求換論點、優先補沒寫過的分類；LLM 同時回傳本期的分類、標籤與導讀，缺漏時由關鍵詞規則補齊。
* **自動產生網站**：`site_builder.py` 把 `data/archive/` 的每日專欄轉成完整的靜態網站，包含首頁、文章頁、分類頁、標籤頁、文章搜尋、RSS 與 sitemap，支援深色模式與手機版。
* **每篇都有圖**：封面預設由程式依文章主題繪製（SVG，不使用任何第三方圖片）；設定 `IMAGE_API_KEY` 後改用 AI 生成封面。文章頁另有「本文脈絡」圖，列出各節與其主要來源。
* **社群分享圖**：`share_card.py` 為每篇文章輸出含標題的 1200×630 PNG，貼連結到社群平台時會顯示預覽。
* **編輯選讀**：各期「今日其他值得一讀」彙整成獨立頁面，首頁顯示最新幾則。
* **來源可查**：內文角注連到文末來源清單；每篇文章與頁尾都標示內容由 AI 撰寫。
* **自動發佈**：每日出刊後，GitHub Actions 會重建網站並發佈到 GitHub Pages，不需人工操作。

---

## 🛠️ 快速開始

### 1. 安裝環境與依賴
需要 **Python 3.12 以上**與 git（TrendRadar 由 GitHub 安裝），請先複製專案並安裝必要套件：
```bash
git clone https://github.com/Eujenz/QuietRadar.git
cd QuietRadar
pip install -r requirements.txt
```

### 2. 環境變數設定 (`.env`)
建立或編輯專案根目錄下的 `.env` 檔案：
```ini
# 資料庫連線（預設使用本機 SQLite）
DATABASE_URL=sqlite:///./quietradar.db

# LLM 端點與模型設定（支援 OpenRouter、NVIDIA NIM、OpenAI 相容端點）
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=baidu/ernie-5.5-flash-preview:free
LLM_API_KEY=your_openrouter_or_openai_api_key

# Bark 推播設定（選填，支援以逗號分隔多組 Device Key）
BARK_SERVER_URL=https://api.day.app
BARK_DEVICE_KEY=your_device_key_1, your_device_key_2
```

### 3. 設定
- `sources.yaml`：訂閱來源、關注與排斥主題、候選池大小、熱榜平台（`hotlist`）、版型與網站資訊。各欄位的說明寫在檔案裡。
- `config/topics.txt`：趨勢雷達追蹤的主題，使用 TrendRadar 的規則語法。想追蹤什麼就在這裡增減。
- `prompts/editorial.md`：專欄與要聞的寫作規範。

`interests` 建議只寫「想看什麼題材」。若寫成「利潤池轉移」這類結論，模型每天都會寫出同一個論點。

---

## 🚀 執行模式

### 1. 執行正式情報雷達 (CLI)
抓取來源、寫入去重指紋庫、生成 `latest_newsletter.md` 並推送至手機：
```bash
python pipeline.py
```

### 2. 安靜收集
只抓熱榜與 RSS 存進 `output/`，不呼叫 LLM、不推播。一天多跑幾次，在榜時間與趨勢才會準，也不會漏掉兩次出刊之間被擠下去的文章：
```bash
python pipeline.py --collect
```

### 3. 環境體檢
```bash
python pipeline.py --doctor
```

### 4. 測試模式 (免污染資料庫)
忽略重複紀錄並跳過歷史防重寫入，方便快速測試 Prompt 效果與版型：
```bash
python pipeline.py --test --force
```

### 5. 產生文章網站並在本機預覽
```bash
python site_builder.py                 # 產生到 _site/
python -m http.server 8000 -d _site    # 瀏覽 http://localhost:8000
```
網站標題、網址等設定在 `sources.yaml` 的 `site:` 區塊。

### 6. 啟動 Web 視覺化管理後台
```bash
python app.py
```
啟動後打開瀏覽器訪問 `http://localhost:8765`，即可即時查看系統狀態、即時日誌、編輯設定與一鍵測試 Bark 推播。

---

## 📁 專案架構

```text
QuietRadar/
├── .github/workflows/
│   ├── radar.yml          # 每日出刊
│   ├── collect.yml        # 一天數次安靜收集
│   └── site.yml           # 建置文章網站並發佈到 GitHub Pages
├── data/
│   ├── archive/           # 歷史電子報與蒸餾結構化 JSON 自動存檔
│   ├── signals/           # 30 天歷史訊號記帳庫 (Signal Ledger)
│   └── trends/            # 每日趨勢快照（趨勢雷達的基準線）
├── prompts/
│   ├── editorial.md       # 專欄與要聞的寫作規範
│   └── archive/           # 舊版模板
├── config/topics.txt      # 趨勢雷達追蹤的主題
├── quietradar/
│   ├── collector.py       # 收集：RSS、熱榜、TrendRadar 資料庫
│   ├── stories.py         # 事件聚合、佐證強度、槓鈴候選池
│   ├── trends.py          # 主題升降溫、追蹤天數、熱榜溫差
│   ├── enrich.py          # 原文補全
│   ├── editor.py          # LLM 撰稿、來源契約、角注
│   ├── briefs.py          # 今日要聞
│   ├── factcheck.py       # 審稿：數字查核、重複論點
│   ├── newsletter.py      # 電子報渲染
│   ├── bark.py            # Bark 分頁與推播
│   ├── text.py            # 在地化與文字清洗
│   └── doctor.py          # 環境體檢
├── app.py                 # 現代化視覺控制台伺服器 (原生標準函式庫高效實作)
├── pipeline.py            # 出刊流程與命令列入口
├── signal_ledger.py       # 歷史訊號記帳引擎與語義去重
├── topic_planner.py       # 自動選題：分類法、近期主線備忘、分類與標籤正規化
├── site_builder.py        # 文章網站產生器（首頁、文章、分類、標籤、RSS、封面圖）
├── sources.yaml           # 訂閱來源清單、使用者畫像與排版模板
├── latest_newsletter.md   # 最新出刊之 Markdown 電子報
├── latest_distilled.json  # 最新蒸餾結構化資料快照
├── requirements.txt       # Python 依賴套件清單
└── README.md              # 專案說明文件
```

---

## ⏰ 自動化與 GitHub Actions

本專案原生支援 GitHub Actions 無人值守排程，工作流程已針對台灣時區（`Asia/Taipei`，UTC+8）調校，於每日離峰時間自動出刊、更新 Repo 存檔並推送至您的手機。

若要在 GitHub 執行，請於 Repository 的 **Settings > Secrets and variables > Actions** 中新增以下 Repository Secrets：
- `LLM_API_KEY`：您的 LLM API 金鑰（如 OpenRouter）。
- `LLM_BASE_URL`：API 端點 URL。
- `LLM_MODEL`：指定使用的模型名稱。
- `BARK_DEVICE_KEY`：您的 Bark 裝置 Key（支援多組以逗號分隔）。
- `BARK_SERVER_URL`：Bark 伺服器網址（預設 `https://api.day.app`）。

### 啟用文章網站（只需設定一次）
1. 到 Repository 的 **Settings > Pages**，把 **Source** 設為 **GitHub Actions**。
2. 若使用自訂網域或 Repo 改名，修改 `sources.yaml` 中 `site.base_url`。
3. （選填）新增 Secrets `IMAGE_API_KEY`、`IMAGE_BASE_URL`、`IMAGE_MODEL`（OpenAI 相容的圖像生成端點），每天的新文章就會改用 AI 生成封面，圖檔存於 `data/covers/`。

Pages 尚未開啟時，流程只會建置網站、不發佈，也不會報錯。開啟之後，每天排程出刊完成，`publish-site` 工作會自動重建並發佈網站；也可在 Actions 頁面手動執行 **QuietRadar Site**。排程與發佈只會在預設分支（`main`）上執行。

---

## 📜 授權協議

QuietRadar 自己的程式碼採用 [MIT License](LICENSE)。

收集層相依的 [TrendRadar](https://github.com/sansan0/TrendRadar) 採用 **GPL-3.0**，由 pip 另外安裝，原始碼不在本儲存庫。若要把兩者合在一起散布（例如打包成執行檔、Docker 映像或交付給客戶），整體須依 GPL-3.0 授權。
