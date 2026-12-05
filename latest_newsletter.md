> 出刊時間：2026-12-05 12:37 ｜ 本期精選：5 則

---

# 代理人開始在別人的場地裡做事，價值隨之移往場地所有者

12月2日，OpenAI 宣佈 ChatGPT Plus 訂閱使用者可以使用 Dots 代理人，這個九月推出的產品擁有自己的虛擬電腦，並會呼叫使用者先前與 ChatGPT 的互動紀錄[¹](http://www.geekpark.net/news/374816)。隔一天，抖音開放平臺推出命令列工具 Douyin CLI，個人帳號得以接入 AI 智慧體，授權後代理人可讀取瀏覽、點讚與搜尋紀錄，也能代為發布作品[²](http://www.geekpark.net/news/374930)。同一週，一名商船上的開發者把五十個影像、音訊與 PDF 工具放進瀏覽器，檔案不上傳，模型下載一次後離線可用[³](https://offlaneai.com/)。**代理人的能力正被當成零件，決定它能做多少事的是它被放進誰的場域。**

### 帳號被接上一支命令列

抖音的動作比表面具體。12月3日推出的 Douyin CLI 一次開放三項能力，抖音 CLI、AI 分身 CLI 與興趣卡 CLI，把使用者的抖音帳號與 AI Agent 連線起來[²](http://www.geekpark.net/news/374930)。授權完成後，代理人可以讀取帳號的影片瀏覽、點讚、收藏、評論等互動記錄，也能取得直播觀看記錄、關注列表、搜尋歷史、個人資料與作品內容；寫入的一端同樣開放，使用者以自然語言下指令，代理人即可代為發布影片、發表評論和傳送訊息[²](http://www.geekpark.net/news/374930)。AI 分身 CLI 側重帳號營運，允許藉第三方工具調整分身人設並管理相關內容與互動，興趣卡 CLI 則以文字描述生成互動內容專案後再修改發布[²](http://www.geekpark.net/news/374930)。

這意味著代理人要完成的工作，很大一部分不是推理，而是操作一個既存的帳號，而帳號的讀寫權只由平臺發放。平臺把操作面做成命令列，維護成本落在介面本身，收益是把代理人的使用留在自己的場域，並讓互動紀錄成為代理人必須回頭索取的資料。對依附其上的代理人產品來說，能力上限由平臺開放的範圍界定，模型再強也繞不開一次授權。

### 虛擬電腦與瀏覽器，兩種把代理人留在自己場域的做法

OpenAI 走了另一條路，自己蓋場域。Dots 最早在今年九月推出，用來應對 Instinct、Meta 的 Muse 以及 Fo 等助手，12月2日開放給 ChatGPT Plus 訂閱使用者，歐洲經濟區、英國與瑞士的使用者也在名單內[¹](http://www.geekpark.net/news/374816)。Dots 擁有獨立的虛擬電腦，能藉此取得資訊並執行任務，並會呼叫使用者先前與 ChatGPT 的互動[¹](http://www.geekpark.net/news/374816)。執行環境與歷史紀錄被收進同一個訂閱關係，計價單位因此從單次呼叫變成訂閱層級裡的一項功能。

第三種場域由裝置本身提供。一名在商船上工作的開發者遇上船上網路過慢，做了一批在瀏覽器內執行的工具，涵蓋去背、影片字幕、語音轉文字、影片壓縮與格式轉換，共五十個；檔案不上傳，模型下載一次之後離線可用，跑在 GPU 或 CPU 上，不需要帳號，並支援各作業系統與手機[³](https://offlaneai.com/)。

場域縮小之後，約束換了位置。一篇論文指出，特徵快取靠跨時間步重用擴散轉換器的中間特徵來加速，但儲存模組層特徵與其歷史狀態帶來可觀的快取記憶體負擔；LiteCa 觀察到 AdaLN 調變參數具有低秩結構，據此建立可調整秩的緊湊快取表示以配合不同記憶體預算，另以測試期修正維持生成品質，整套方法免訓練且可即插即用[⁴](https://arxiv.org/abs/2612.06318v1)。若代理人要在裝置上長期待命，快取放不放得進有限記憶體，可能比峰值算力更早決定它能不能用。

### 貨架上誰被擺在前面，由握有消費資料的人決定

通路那一端的經驗可以借來對照。韓國美妝龍頭 Olive Young 曾被大品牌集體斷貨、連續虧損十年，如今營收是寶雅五倍，路徑是扶植中小品牌，同時掌握貨架與消費資料，成為韓妝流行的推手[⁵](https://www.bnext.com.tw/article/93366/olive-young-k-beauty-retail-strategy)。

值得注意的不是它扶植了誰，而是它同時握有貨架分配權與需求訊號。品牌決定生產什麼，通路決定什麼被擺在前面、被看見。代理人這一層的結構相似，模型決定能力上限，帳號與虛擬電腦決定代理人能對誰做事、能讀到哪些紀錄[²](http://www.geekpark.net/news/374930)[¹](http://www.geekpark.net/news/374816)。**價值可能因此往握有場域與紀錄的一方集中**，而依附場域的模型與工具，位置接近被扶植的中小品牌。

把視角拉遠，代理人競賽的計價單位正在從模型能力移到完成工作的場域。模型被壓成可替換的零件，帳號、虛擬電腦與裝置各自收取使用自己場域的代價，一邊換來授權與紀錄，一邊換來離線與不外流的資料。這一層的競爭，比的是誰能讓更多工作在自己的邊界內完成。

---

## 今日其他值得一讀

- [Inside Ode with Anthropics $1.5B AI Services Bet | Eddie Siegel & Hugh Wimberly](https://latent.space/p/inside-ode-with-anthropic-s-1-5b-ai-services-bet-eddie-siegel-hugh-wimberly/) · Latent Space (AI產品落地)
  Anthropic 押注 15 億美元的 AI 服務公司 Ode 談挑案邏輯、小團隊與工作如何計價，補上代理人接案之後收費的一環。
- [谷歌開源 MedGemma 2 面向健康 AI 開發者提供兩種尺寸規格](https://www.pingwest.com/w/320242) · 品玩
  谷歌開源 MedGemma 2，以 Gemma 4 為基礎加入原生醫療工具呼叫與循證引用，並提供伺服器與終端兩種規格。
- [Talk Python: Hello Python 3.15, now we can use 3.11](https://simonwillison.net/2026/Dec/4/talk-python/) · Simon Willison (AI實戰筆記)
  Simon Willison 在 Talk Python 談 Datasette Lite 與 Datasette Agent，是瀏覽器內執行代理人的另一個實作參照。

---

1. [蘋果摺疊屏手機問題持續，維修零件短缺；DeepSeek 開源昇騰生產級推理程式碼；「手搓」入選年度流行語｜極客早知道](http://www.geekpark.net/news/374816) · 極客公園

2. [傳特斯拉 FSD 在華開推，售價 6.4 萬元；特朗普再次力挺黃仁勳；抖音開放平臺上線 CLI 能力，個人賬號可接入 AI 智慧體｜極客早知道](http://www.geekpark.net/news/374930) · 極客公園

3. [Show HN: AI tools that run in browser via WebGPU with no uploads](https://offlaneai.com/) · Hacker News (Show HN)

4. [✨ LiteCa: Memory-Efficient Feature Caching for Diffusion Acceleration](https://arxiv.org/abs/2612.06318v1) · arXiv (跨界前沿論文)

5. [✨ 曾被大品牌集體斷貨，如今年營收抵5個寶雅。Olive Young如何逆襲成韓妝造星工廠？](https://www.bnext.com.tw/article/93366/olive-young-k-beauty-retail-strategy) · 數位時代

---