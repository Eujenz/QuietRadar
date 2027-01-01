> 出刊時間：2027-01-01 11:55 ｜ 本期精選：5 則

---

# 當前沿模型關上開源的門，利潤池流向把模型焊進物理系統的人

SpaceX 旗下 Grok 5 在 Artificial Analysis 智慧指數上拿下 60 分，超越 Google Gemini 4 Neon、逼近 OpenAI GPT-6.3 Astra 與 Anthropic Claude Opus 5.6，躍居全球第三、知識工作與 AI 研究類別第一[¹](https://latent.space/p/ainews-grok-5/)。但 SpaceX 並未把這份成績單當作招牌，真正的測試場在火箭導引系統、晶片設計與車輛模擬——Grok 5 是用 SpaceX 工程師在可重複使用火箭制導上遇到的真實問題訓練出來的[²](http://www.geekpark.net/news/376244)。同週，Alibaba 發布 Qwen Image 3.5（影像生成全球第三）與 Qwen Audio 4（語音合成全球第一），卻在標題裡寫明「不再開源」[³](https://latent.space/p/ainews-alibaba-ships-the-3-image-model-and-the-1-tts-model-qwen-image-3-5-and-qwen-audio-4-but-no-lo/)；Google 則承認 Gemini 4 Hydrogen 與 Carbon 兩款頂級模型的專有程式碼在測試環境被竊，雖未確認權重外洩，但 Alphabet 已向 SEC 申報重大事件[⁴](http://www.geekpark.net/news/376122)。另一邊，OpenAI 讓 Codex 直接在 iPhone 上寫出可預覽、可下載 Xcode 專案的 App，五分鐘繞過 App Store 與 Mac 建置鏈[⁵](http://www.geekpark.net/news/376182)。這幾則看似獨立的新聞，共同指向同一個結構性轉向：**前沿模型的競爭邊界，已從「誰的開放權重跑得快」移向「誰能把模型焊進專屬的物理資料與執行環境裡」**。

### 火箭導引系統裡的基準測試

Grok 5 的亮眼分數固然重要，但 SpaceX 選擇公開的基準測試細節更耐人尋味。公司表示測試集包含晶片設計、車輛模擬與開放性研究問題，並特別點出「SpaceX 與特斯拉的真實工程基準測試中超越所有其他前沿模型」[²](http://www.geekpark.net/news/376244)。這意味著模型的優勢不再來自通用語料的堆疊，而是來自擁有火箭發射遙測、晶片規劃驗證、製造良率資料等專屬物理世界反饋迴路的垂直整合能力。當模型能力在通用基準上趨近收斂——Grok 5、GPT-6.3 Astra、Claude Opus 5.6 在智慧指數上僅相差幾分——**定價權與護城河便轉移到擁有不可複製的物理資料與驗證環節的一方**。這與近期前沿實驗室將資本支出大幅轉向驗證管線（Anthropic 投入 1 億美元驗證 230 萬科學假說）的動作遙相呼應：模型層的單位經濟正在失效，驗證層的單位經濟正在成形。

### 關上門的頂級模型，與被盜的模型程式碼

Alibaba 將 Qwen Image 3.5 與 Audio 4 定位為頂級商用模型並明確收回開放權重[³](https://latent.space/p/ainews-alibaba-ships-the-3-image-model-and-the-1-tts-model-qwen-image-3-5-and-qwen-audio-4-but-no-lo/)，Google 則因測試環境被滲透導致兩款 Gemini 4 系列模型程式碼外洩[⁴](http://www.geekpark.net/news/376122)。一開一合，實則同樣說明：**頂級模型的智慧財產權價值已高到值得國家級攻擊者與商業巨頭以「閉源」或「盜竊」為代價去爭奪**。程式碼本身難以直接複刻模型（Google 強調僅程式碼副本難以重現），但程式碼揭示了架構細節、訓練技巧與安全護欄實作——這些正是開源社群最難反向工程出來的「隱性知識」。當開源模型在通用任務上逼近閉源旗艦（Qwen 4 35B 在 Terminal-Bench 已以 1/10 成本擊敗閉源競品），閉源廠商的回應不是開放更多，而是把最有價值的能力——多模態生成、長時程推理、物理世界一致性——鎖進需要專屬算力、專屬資料、專屬驗證流程的商用服務裡。

### 開發環境深入基層到手機，應用商店失去閘門權

OpenAI 在 iPhone 上讓 Codex 直接產出可互動預覽與完整 Xcode 專案[⁵](http://www.geekpark.net/news/376182)，配合 unkernel 將 Linux 核心編譯為 WebAssembly 在瀏覽器與伺服器端原生執行的進展，標誌著**推理與構建的邊界正從雲端向客戶端、從集中式應用商店向原子化、可遠端呼叫的能力封裝延伸**。這不只是開發體驗的改善，而是分配權力的轉移：當模型能在手機上直接生成、編譯、部署原生 App，App Store 的審核與抽成邏輯、雲端 IDE 的訂閱模式、甚至「預訓練大模型＋微調」的範式，都面臨被繞過的風險。結合近期桌面端原生 AI 應用（AI Mate、Minimail）將雲端工作流完整封裝於本機執行的趨勢，推理成本的邊際遞減正把「誰控制執行環境」變成比「誰擁有最強模型」更關鍵的問題。

這輪前沿競爭的重寫，並非模型層歸零，而是**利潤池正從「賣模型能力」流向「賣模型與物理系統的整合確定性」**。SpaceX 用火箭導引資料鎖定 Grok 5 的工程優勢，Alibaba 用閉源守住多模態商用押金，Google 在程式碼失竊後被迫重新評估測試環境的信任邊界，OpenAI 則嘗試把構建環境深入基層到使用者口袋裡。誰掌握專屬的物理反饋迴路、誰控制可驗證的執行沙箱、誰能在合規框架內把模型焊進高風險流程，誰就拿走下一階段的超額利潤。開源社群仍會追趕通用基準，但前沿的定義權，已經握在願意為驗證付費、為整合負責的系統整合者手中。

---

1. [[AINews] Grok 5 beats Neon, puts SpaceXSI back on the frontier: #3 overall, #1 in knowledge work and AI research](https://latent.space/p/ainews-grok-5/) · Latent Space (AI產品落地)

2. [SpaceX 推出 Grok 5，媲美友商旗艦模型；騰訊發全員信：所有業務站上 AI 前線，重啟創業；全球 3.5 億部 iPhone 面臨安全威脅](http://www.geekpark.net/news/376244) · 極客公園

3. [[AINews] Alibaba ships the #3 Image model (and the #1 TTS model): Qwen Image 3.5 and Qwen Audio 4... but no longer open](https://latent.space/p/ainews-alibaba-ships-the-3-image-model-and-the-1-tts-model-qwen-image-3-5-and-qwen-audio-4-but-no-lo/) · Latent Space (AI產品落地)

4. [Google 遭攻擊，Carbon 等模型資料被盜；傳 SpaceX 要規劃「月鏈」衛星；騰訊推個人 AI 助手「小元」](http://www.geekpark.net/news/376122) · 極客公園

5. [iPhone 上五分鐘自制 App，OpenAI 想讓你告別應用商店](http://www.geekpark.net/news/376182) · 極客公園

---