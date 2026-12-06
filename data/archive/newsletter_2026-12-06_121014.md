> 出刊時間：2026-12-06 12:10 ｜ 本期精選：5 則

---

# 模型的產出已經多過產業檢驗的產能

12月5日，Anthropic 與 OpenAI 聯合宣告，兩家在測試未發布的模型時各自發現網際網路加密演演演演算法的弱點，弱點位於底層數學且一直存在，不影響 NIST 後量子標準，也非公眾的直接威脅，相關發現已通報美國政府，揭露時機由政府公告定調[¹](http://www.geekpark.net/news/374941)[²](https://simonwillison.net/2026/Dec/5/joint-statement-from-openai-and-anthropic/)。同一週，《華爾街日報》引述知情人士報導 OpenAI 年化收入約 500 億美元，與兩個月前大致持平[¹](http://www.geekpark.net/news/374941)。一邊是模型找出既有演演演演算法的弱點，一邊是新旗艦模型上線後收入未見明顯增加，兩件事共同指向同一個變化：模型的產出已經不是瓶頸，能不能被檢驗、由誰決定何時揭露，才是現在的稀缺資源。

### 存在數十年的弱點，出現在未發布模型的測試裡

這份宣告的語氣相當剋制。兩家公司說，弱點存在於保護網際網路安全的加密演演演演算法的底層數學，一直存在；這些發現不影響 NIST 提出的後量子計算標準，不會對公眾造成直接威脅，也與 Anthropic 近期關於格密碼學的研究無關[¹](http://www.geekpark.net/news/374941)[²](https://simonwillison.net/2026/Dec/5/joint-statement-from-openai-and-anthropic/)。值得注意的是發現發生的位置：不是在對既有演演演演算法的長期學術分析裡，而是在兩家公司測試尚未發布的模型時，由研究人員各自找到[¹](http://www.geekpark.net/news/374941)。

找到之後的流程也不是發表論文。兩家公司立即把問題報告給美國政府，此後與政府密切合作，就哪些資訊需要公開、何時公開進行深入討論，並強調必須謹慎且迅速地行動，美國政府在12月2日的公告中提到這些發現[¹](http://www.geekpark.net/news/374941)[²](https://simonwillison.net/2026/Dec/5/joint-statement-from-openai-and-anthropic/)。宣告最後表達強烈支援政府加快轉向後量子密碼學的呼籲，理由是新規範建立在不同的數學原理上，不會有相同的弱點[²](https://simonwillison.net/2026/Dec/5/joint-statement-from-openai-and-anthropic/)。

把這套流程放回產業結構裡看，意義才清楚。模型的測試環境已經成為一個會發現既有基礎設施弱點的場所，而這些弱點的處置許可權不在模型公司手上。這意味著這類發現的價值不會體現在模型本身，而會體現在後量子遷移的時間表由誰界定、由誰執行。對依賴這些演演演演算法的系統而言，要付的成本是替換底層數學，不是修補一個版本。

### 收入停在 500 億美元的那個季度

同一週的數字指向另一個方向。《華爾街日報》引述知情人士報導，截至11月底 OpenAI 的年化收入約 500 億美元，與兩個月前大致持平，意味著本季度的收入增長可能沒有達到內部預期，TechCrunch 向 OpenAI 求證時，公司尚未立即回應[¹](http://www.geekpark.net/news/374941)。報導把這件事與產品節奏放在一起讀：OpenAI 在11月17日推出旗艦模型的新版本，上線後收入並未立即出現明顯增長，這可能代表市場採用速度沒有達到公司期望的水準[¹](http://www.geekpark.net/news/374941)。

這也說明了公開財務資訊為何排在後面。除非重啟上市程式並披露財務資料，外界仍無法直接評估 OpenAI 的財務狀況；而預計的披露內容會顯示與資料中心相關的大量債務與財務承諾，因此它可能會等到有足夠說服力的增長故事時，才推進上市[¹](http://www.geekpark.net/news/374941)。

版本更新與收入之間的對應正在鬆動，這件事的產業意義大於單一公司的季度表現。**當新旗艦模型上線不再自動換成收入，採購的依據就從能力宣稱，移向能不能拿出可驗證的結果。**對把年度預期建立在模型迭代上的公司，承壓的是預期管理；受益的則是能提出量測結果與合規材料的一方。

### 量尺被重新打造，方法的極限也被寫了出來

量尺這一層在同一時間被改寫。OpenAI 在官網發布《我們如何衡量對齊度》，系統介紹三類對齊評估方法，並說明各自能揭示什麼問題與固有的侷限[³](https://www.pingwest.com/w/320236)。Latent Space 的節目則談 Artificial Analysis v5 的重建，共同創辦人回顧這個排行榜如何從雪梨的一個 side project，變成工程師每次有新模型發布時都會去查的榜[⁴](https://latent.space/p/inside_artificial_analysis_v5_how_the_ai_leaderboard_got_rebuilt/)。

讓這條路走得通的還包括成本。一篇 arXiv 論文指出，現有影片擴散模型的訓練成本通常高到讓開源研究只能做微調或推論期的方法，其提出的 WDDQ 配方以不到 50 GPU 小時從零訓練出 Minecraft 世界模型，表現優於現有開源模型[⁵](https://arxiv.org/abs/2612.06312v1)。這意味著獨立重現與外部檢驗的門檻正在下降，評測可能從實驗室的禮貌，變成部署前的必要程式。

這條變化把價值推向能持續產出可比較、可重現結果的一方。對模型公司而言，能力邊界被第三方量出來，會直接影響採購說服力；對買方而言，公開的方法與被重建的排行榜降低了辨識成本。

把三件事放在一起，產業的瓶頸已經換了位置。生成能力仍在增加，甚至能找出存在數十年的數學弱點，但弱點要由政府公告，遷移要換掉底層數學，收入不再跟著版本走。**真正稀缺的是可被獨立檢驗的證據，以及決定何時揭露的許可權。**

---

## 今日其他值得一讀

- [劉靖康對話 Tim：AI 時代，重新理解影像、記錄與創造｜IF27](http://www.geekpark.net/news/374938) · 極客公園
  劉靖康與 Tim 對談指出，空間影像正成為 AI 理解物理世界的上下文，硬體公司靠自動拍攝、智慧剪輯與雲端儲存延長相機價值鏈。
- [高通25.74億元收購見臻科技，這家眼動追蹤新創靠什麼被看上？](https://www.bnext.com.tw/article/93370/qualcomm-acquires-ganzin-eye-tracking-taiwan) · 數位時代
  投審會12月4日核准高通以約新臺幣25.74億元收購臺灣眼動追蹤新創見臻科技全數股份，見臻10月才加入高通合作夥伴計畫。
- [WorkBuddy一站式搞定1688選品下單採購](https://www.woshipm.com/share/6506061.html) · 人人都是產品經理
  1688 上線官方 Skill Hub 與八個官方採購技能，作者提醒裝太多 Skill 會耗 token，並拖慢 Agent 執行速度。

---

1. [AI 巨頭聯合宣告：找到加密演演演演演算法漏洞；華為何剛：鴻蒙裝置破億是全新起點；賈斯汀·比伯推有線耳機，25 美元](http://www.geekpark.net/news/374941) · 極客公園

2. [Quoting Joint statement from OpenAI and Anthropic](https://simonwillison.net/2026/Dec/5/joint-statement-from-openai-and-anthropic/) · Simon Willison (AI實戰筆記)

3. [OpenAI 披露 AI 模型對齊度評估方法 明確三類度量的能力邊界](https://www.pingwest.com/w/320236) · 品玩

4. [Inside Artificial Analysis v5: How the AI Leaderboard Got Rebuilt](https://latent.space/p/inside_artificial_analysis_v5_how_the_ai_leaderboard_got_rebuilt/) · Latent Space (AI產品落地)

5. [✨ Training Expressive Video Diffusion World Models from Scratch in Under 50 GPU Hours](https://arxiv.org/abs/2612.06312v1) · arXiv (跨界前沿論文)

---