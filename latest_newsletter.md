> 出刊時間：2026-12-04 19:38 ｜ 本期精選：5 則

---

# 當模型開始跑好幾個小時，瓶頸從晶片算力移到記憶體頻寬

特斯拉取消原定支援全自駕的 AI4.5 車載晶片，卡在記憶體頻寬，轉而評估 AI5 與 AI6[¹](https://www.pingwest.com/w/320187)。同一週，MiniMax 發表總參數 2.74 兆、單一 token 只啟用 660 億的 M4，支援百萬 token 上下文，並適配華為 950DT 與平頭哥真武 M890 等國產晶片[²](http://www.geekpark.net/news/374873)。兩則訊息看似無關，指向同一件事：能力擴張的方式改了，成本壓力也換了位置。當運算從訓練期的一次性支出，變成每個任務都要重付的測試期支出，稀缺資源就從晶片算力移往記憶體頻寬，價值往能把長任務跑完的那一層集中。

### 一顆被記憶體頻寬擋下的車載晶片

據 The Information 報導，特斯拉取消了原定支援全自動駕駛功能的 AI4.5 車載晶片專案，執行長馬斯克在開發過程中遇到記憶體頻寬問題後決定放棄，公司轉而評估 AI5 與 AI6 的適配方案[¹](https://www.pingwest.com/w/320187)。一款車載晶片的成敗，因此取決於資料能否在指定期間內送進運算單元，而不是運算單元本身有多少算力。

同一個約束在模型端換了形式出現。MiniMax 12 月 3 日發表的旗艦模型 M4 總參數達 2.74 兆，單一 token 只啟用 660 億參數，上下文長度做到百萬 token，官方稱它能在大型程式碼庫中連續數小時穩定推進複雜的工程任務，並已適配華為 950DT 與平頭哥真武 M890 等國產晶片[²](http://www.geekpark.net/news/374873)。稀疏啟用壓低了每個 token 的運算量，長上下文與長任務卻要求系統在整段工作期間保留越來越多的中間狀態。這意味著成本重心從算得快，偏向記得住與搬得動。

兩件事擺在一起，記憶體頻寬就不再是零元件規格表上的一行，而是決定產品能不能交付的條件。特斯拉即使自己設計晶片，也繞不過資料搬運的物理限制[¹](https://www.pingwest.com/w/320187)。模型往長上下文與長任務延伸，則把同樣的壓力複製到每一次推論上[²](http://www.geekpark.net/news/374873)。晶片與模型這兩端看似各自為戰，實際上被同一個物理量牽住。

### 被壓小 5.2 倍的那份快取

壓力最先被具體化的地方是開源社群。Hacker News 上一個名為 Mallard 1.0 的專案，把 Qwen 3.8 重做成 KV 快取小 5.2 倍、效能相近的版本[³](https://huggingface.co/obitresearch/Obit-Mallard-1.0-27B)。它動到的不是模型的知識或推理能力，而是長上下文裡最佔空間的那部分狀態。如果快取能壓到約五分之一而表現大致不變，同樣的記憶體就能支撐更長的上下文或更多並行任務。**長任務的成本曲線是可以被工程手段改寫的，而改寫的槓桿握在懂推論服務的一方手裡。**

資本已經開始為這種能力定價。Latent Space 12 月 3 日的報導列出 Cognition 估值 780 億美元、Baseten 300 億美元，Devin 背後的公司與其一家推理服務商合計募得逾 60 億美元[⁴](https://latent.space/p/ainews-bots-drive-cognition-to-78b-baseten-at-30b-bots-are-hot/)。這些估值對應的不是模型權重的買賣，而是把模型跑成可交付服務的那一層。如果長任務的單位成本取決於快取與頻寬，那麼能把這兩項壓下來的服務商，就有把省下的成本留成利潤的空間。

### 流程本身成為搜尋的物件

跨領域的研究從另一個方向印證了這個轉向。arXiv 論文 Agentic Geometric Perception 指出，既有的三維重建方法無論是前饋、最佳化還是其組合，都遵循事先設計好的推論程式，遇到意外輸入時難以修正錯誤。作者改讓 agent 在測試期以運算搜尋推論流程本身，並以現成的 coding agent 實作，從野外拍攝的影像與影片復原三維結構與運動[⁵](https://arxiv.org/abs/2612.06322v1)。

這條路的能力來自反覆嘗試與中途檢查，而不是一次前向計算。當聰明要靠測試期的運算堆出來，成本就從一次性支出變成每個任務重付一次的支出，模型之間的差距也更難用單一分數概括。按結果計價的商業模式因此承壓，因為同一個結果背後的運算量可能相差數倍；能把快取壓小、把晶片適配做扎實的一方則受益。

分工也跟著往兩端靠。一端是工程效率，Mallard 把快取縮到五分之一[³](https://huggingface.co/obitresearch/Obit-Mallard-1.0-27B)，M4 把百萬上下文接到國產晶片上[²](http://www.geekpark.net/news/374873)。另一端是承接長任務的服務層，Cognition 與 Baseten 的估值反映的是市場對這一段的期待[⁴](https://latent.space/p/ainews-bots-drive-cognition-to-78b-baseten-at-30b-bots-are-hot/)。只交付權重、不參與執行與成本控制的角色，位置變得模糊。

記憶體頻寬原本只是物料清單上的一行，現在成了決定長任務能否被交付的條件。特斯拉為它放棄一款晶片[¹](https://www.pingwest.com/w/320187)，開源社群為它重做一份權重[³](https://huggingface.co/obitresearch/Obit-Mallard-1.0-27B)，資本則把估值押在能把長任務跑完的服務層[⁴](https://latent.space/p/ainews-bots-drive-cognition-to-78b-baseten-at-30b-bots-are-hot/)。當運算的單位從一次請求變成一整段工作，稀缺的資源也從算得更快，換成記得更久、搬得更順。

---

## 今日其他值得一讀

- [全家、小七掀起超商「工作大重組」。AI訂貨還不夠，為何連門市動線都要改？](https://www.bnext.com.tw/article/93367/familymart-7-eleven-ai-self-service-store-labor-restructuring) · 數位時代
  全家與小七以自助結帳與門市動線重組因應缺工，兩家各估一年省下約百萬小時工時，是流程重寫成本的例項。
- [谷歌推出 AI 遊戲創作實驗平臺 Pillowfort](https://www.pingwest.com/w/320244) · 品玩
  谷歌實驗平臺 Pillowfort 基於 Gemini 4，由平臺承接重複性設定、程式與素材生成，創作者專注玩法與美術。
- [寫給產品經理：如何用 AI 來做團隊的專案管理](https://www.woshipm.com/ai/6504981.html) · 人人都是產品經理
  一篇實戰文指出，企業花七十餘萬建的知識庫問答，第三個月日提問量從三百來次掉到十幾次。

---

1. [特斯拉取消 AI4.5 車載晶片專案 轉向評估 AI5 與 AI6 適配方案](https://www.pingwest.com/w/320187) · 品玩

2. [MiniMax M4 旗艦模型釋出；DeepSeek 釋出開源 AI 風險管控檔案； ChatGPT 周活使用者超 12 億｜極客早知道](http://www.geekpark.net/news/374873) · 極客公園

3. [Show HN: Mallard 1.0 – Qwen 3.8 with 5.2x smaller KV cache, similar performance](https://huggingface.co/obitresearch/Obit-Mallard-1.0-27B) · Hacker News (Show HN)

4. [[AINews] Bots drive Cognition to $78B, Baseten at $30B — Bots are Hot。](https://latent.space/p/ainews-bots-drive-cognition-to-78b-baseten-at-30b-bots-are-hot/) · Latent Space (AI產品落地)

5. [✨ Agentic Geometric Perception](https://arxiv.org/abs/2612.06322v1) · arXiv (跨界前沿論文)

---