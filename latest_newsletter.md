> 出刊時間：2026-11-29 11:54 ｜ 本期精選：4 則

---

# 當生成能力被開源權重攤平，定價權往可編輯的一端移動

11 月 25 日，Sand.ai 宣佈 480B 參數的 MAGI-2 音影片統一模型將儘快開源全量權重，1080P 的 API 刊例價每秒 0.5 元，不到 Seedance 2.5 同規格的十分之一[¹](http://www.geekpark.net/news/374532)。同一週，Simon Willison 記錄前沿語言模型已能直接寫出可用的 2D 設計稿，成品以程式碼定義，後續修改不必再靠與模型反覆來回[²](https://simonwillison.net/2026/Nov/28/code-driven-ai-illustrations/)。極客公園年末檢討 AI 創作，題目已從產能與成本轉向辨識度與商業模式[³](http://www.geekpark.net/news/374584)。三則訊息指向同一件事：生成能力正被攤平，定價權往掌握可編輯工作流與品控的一端移動。

### 基準線被寫進每一張成績頁之後

2026 年的影片模型圈有一個固定動作：不論哪家推出新模型，成績頁上都會留一行和 Seedance 2.5 的參考資料[¹](http://www.geekpark.net/news/374532)。快手可靈 Kling 3.0 上線，比的是鏡頭控制與生成時長；阿里 Wan 3.0 主打同畫質下的價效比；MiniMax 的 H3 系列也要在 AA 榜上標清與 Seedance 的 Elo 分差[¹](http://www.geekpark.net/news/374532)。排位刷了一輪又一輪，產業底色卻沒變：頂尖能力始終握在閉源廠商手裡，靠雲端 API 與創作平臺對外輸出[¹](http://www.geekpark.net/news/374532)。

11 月 25 日，Sand.ai 改寫了這個結構的定價基礎。公司宣佈旗下 480B 總參數的 MAGI-2 音影片統一模型計劃儘快開源全量權重，把 Seedance 2.5 級別的生成能力直接交到全球開發者手上；1080P 下官方 API 刊例價為每秒 0.5 元，不到 Seedance 2.5 同規格的十分之一，若改走本地私有化部署，綜合生成成本還能再降一步[¹](http://www.geekpark.net/news/374532)。**影片生成的計價基準，正從誰的能力最強，換成誰能把單位成本壓到最低。** 這條路文生圖走過一次：2022 年 7 月 Midjourney V3 把畫質拉到專業門檻，一個月後 Stable Diffusion 開源[¹](http://www.geekpark.net/news/374532)。

開源並不等於整條系統外放。即便是已開放基礎模型權重的 MiniMax H3，完整生成系統中仍有部分能力未開放[¹](http://www.geekpark.net/news/374532)。這意味著模型層的分化會更細，權重、雲端服務與生成結果的後段處理各自被定價。如果權重可以下載，模型公司的收入就得從授權呼叫，移向部署、調校，以及把生成結果送進既有生產管線的那一段。

### 一張圖變成一段程式碼之後

與價格同步變化的，是生成結果的形式。Simon Willison 觀察，2026 年下半年發布的前沿語言模型在視覺推理與創意設計上明顯強於前代，請這些只輸出文字的模型做一張 2D 圖，甚至一個 3D 模型，多半能得到有用結果，有些還相當耐看[²](https://simonwillison.net/2026/Nov/28/code-driven-ai-illustrations/)。他實際用 Gemini 4 Neon 做了一張推廣 Kakapo 保育計畫的 SVG 海報，指定 1970 年代的圖形設計風格，而 Gemini 4 Neon 的 2D 設計能力近期正引起討論[²](https://simonwillison.net/2026/Nov/28/code-driven-ai-illustrations/)。

他認為關鍵差別不在畫面，而在工具。因為影像以程式碼定義，使用者或模型都能繼續修改，不必承受以文字輸入、以影像輸出的模型在反覆迭代時出現的那種走樣[²](https://simonwillison.net/2026/Nov/28/code-driven-ai-illustrations/)。這給生成服務多加了一個競爭維度：除了第一次出圖的品質，還要看改到第五版、第十版是否仍然可控。成本結構也隨之改變，從按張計費變成按 token 計費，而消耗與迭代次數相關；社群裡有人為一幅以程式碼畫成的畫，花掉 715 美元的 Fable 5.2 token[⁴](https://elliotbonneville.com/a-715-painting/)。

如果可編輯性成為採購條件，模型層的差異化就會從畫面風格，轉向程式碼的正確性與可重跑性，而這正好是通用語言模型與程式碼代理的既有強項。專用影像模型失去的不是畫質，而是與工作流對接的那個介面。

### 產能拉平之後，剩下品控與敘事判斷

生產現場的變化已經看得見。2026 年以來，以即夢為代表的 AI 創作工具陸續落地 4K 畫質、分鐘級長鏡頭、人物一致性與區域性精修能力，基礎畫質與敘事流暢度都上了一個臺階[³](http://www.geekpark.net/news/374584)。極客公園聯合即夢在 IF 2027 創新大會準備的 AI 創作專場，把題目從產能與成本，改成怎麼做出有辨識度的好內容、怎麼跑通健康的商業模式，以及線性內容之外還有哪些新形態[³](http://www.geekpark.net/news/374584)。

三組與談者站在不同位置。OST 傳媒這類頭部 MCN 從真人內容全面轉向 AIGC，建構工業化生產管線並摸索 IP 化路徑；《持械入宋》這樣的小團隊作品零投流跑出百億播放；耀客傳媒這類成熟影視公司入局，帶進的是累積多年的編劇邏輯、鏡頭語言與品控體系[³](http://www.geekpark.net/news/374584)。當製作門檻被工具拉平，能拉開差距的變成品控與敘事判斷，而不是生成速度。

這意味著內容產業的利潤池會從純製作端，往握有 IP、品控體系與分發能力的一端移動。靠產能差價存在的中間層，同時被開源權重與工業化管線從兩側擠壓，而工具廠商的價值則要重新證明，在模型能力外移之後自己還掌握著什麼。

生成能力的商品化不是單一事件，而是每條 AIGC 領域重演過的劇本[¹](http://www.geekpark.net/news/374532)。當權重可以下載、價格可以砍到十分之一，模型層能換到的主要是分發；**真正被反覆定價的，是把生成結果變成可交付成品的那段工作流。** 影片生成走到這一步，只是把同一件事又做了一遍。

---

## 今日其他值得一讀

- [SHEIN開始像一家普通零售商了](https://www.woshipm.com/share/6502182.html) · 人人都是產品經理
  SHEIN 上市後首份財報與 FTC 一億美元和解同日出現，流量與政策紅利減弱後，履約、客服與合規成本回到自己身上。
- [谷歌改版，取消標誌性搜尋按鈕；馬斯克：特斯拉FSD 將推出「點到即走」；《GTA 6》首周收入 47億美元](http://www.geekpark.net/news/374627) · 極客公園
  特斯拉為 Optimus 擬收購德國機床廠 EMAG，把跳動小於 5 微米的齒輪量產精度放進自有供應鏈。
- [$μ$-Bench: Benchmarking Multi-User Task Completion in Shared Interaction Voice Agents](https://arxiv.org/abs/2611.34920v1) · arXiv (跨界前沿論文)
  μ-Bench 以 800 個案例檢驗共享空間語音代理能否同時滿足多人目標、隱私邊界與未授權工具呼叫的禁令。

---

1. [成本低九成、開源權重：MAGI-2 帶動影片模型進入大掀桌時代](http://www.geekpark.net/news/374532) · 極客公園

2. [Code-driven AI illustrations are more useful than images from dedicated image models](https://simonwillison.net/2026/Nov/28/code-driven-ai-illustrations/) · Simon Willison (AI實戰筆記)

3. [AI 創作，走過產能競速之後](http://www.geekpark.net/news/374584) · 極客公園

4. [Show HN: I spent $715 on Fable 5.2 tokens to make this painting from code](https://elliotbonneville.com/a-715-painting/) · Hacker News (Show HN)

---