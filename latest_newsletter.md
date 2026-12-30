> 出刊時間：2026-12-30 11:37 ｜ 本期精選：5 則

---

# 當傑文斯悖論失效，AI 利潤池正從模型層流向推理與驗證的物理邊界

同一週內，三個看似無關的訊號指向同一個結構性斷裂。TechCrunch 引述的產業資料顯示，自入夏以來 token 消耗量激增 89%，整體 token 支出卻基本持平，支撐本輪 AI 熱潮的「傑文斯悖論」——效率提升必然帶動消費放量——正顯露疲態[¹](https://www.pingwest.com/w/321334)；螞蟻集團旗下靈光與阿福已將真武 AI 晶片規模化應用於生產環境[²](https://www.pingwest.com/w/321225)；Gergely Orosz 當眾解除安裝 Claude Desktop，Hacker News 前四則熱門故事中有三則都在批評 Anthropic[³](https://latent.space/p/ainews-declaude/)。放在一起，輪廓清楚了：當模型智力變成可互換的大宗商品，定價權便從訓練模型的一方，移向掌握推理基礎設施、國產晶片供應鏈、以及能把數位輸出送進物理驗證工作流的一方。

### 推理量暴增八九成，總支出卻不增反降

產業資料把問題擺在檯面上：token 用量暴增近九成，錢包卻沒張開[¹](https://www.pingwest.com/w/321334)。背後機制並不神秘——開源模型從 Llama、Qwen 到 DeepSeek 密集釋出，將「足夠好」的智力推向邊際成本趨零。模型層陷入伯納德·巴魯克所謂的「紅皇后賽跑」：跑得再快，也只是為了留在原地。這意味著單純賣 API token 的商業模式，正在失去定價錨點。利潤池不會消失，只會往下游流——流向誰能在單位電力、單位晶片、單位工程師工時裡，跑出更多經驗證可用的推理結果。

### 國產晶片在螞蟻的賬戶裡跑通了工作流

螞蟻集團的動作正是這股下游流動的具體證據。靈光與阿福兩大業務線已將真武晶片納入規模化生產[²](https://www.pingwest.com/w/321225)，這不僅是「替換輝達」的地緣政治敘事，更是推理基礎設施層鎖定利潤的關鍵一環：金融級合規、資料主權、專屬工作負載最佳化，這三者繫結在一起，形成了無法被通用雲端 API 輕易複製的護城河。當推理成本結構從「租用別人的晶片跑通用模型」轉向「自有晶片跑專用權重」，定價權就隨著晶片所有權一起回攏了。

### 當開發者把 Claude 解除安裝，模型層的定價權已經鬆動

開發者端的情緒轉向提供了另一側印證。Gergely Orosz 解除安裝 Claude Desktop、Hacker News 熱門榜單被 Anthropic 批評聲佔據[³](https://latent.space/p/ainews-declaude/)，並非單純的產品體驗問題，而是開發者正在用腳投票：模型之間的智力差距已縮小到「不足以抵消切換成本」的程度。Amos Wenger 的一句話道盡心聲——「我從來不想當軟體工程師，我想當發明家」[⁴](https://simonwillison.net/2026/Dec/30/amos-wenger/)。這句話揭示了需求端的真實遷徙：開發者不再為「更聰明的模型」付費，他們為「能直接把想法變成可驗證成品的工作流」付費。模型層變成可換拔的零件，價值捕獲點隨之上移到編排與驗證層。

### 聲音指揮 3D 列印，驗證層成為新的利潤閘門

Simon Willison 用 OpenAI Skydive 語音控制 Bambu Studio，口述一個簡單 3D 物件便自動建模並送印，稱其為「最接近托尼·史塔克 Jarvis 的體驗」[⁵](https://simonwillison.net/2026/Dec/30/jarvis/)。這個場景精確地標出了新利潤池的位置：程式碼生成只是前奏，真正的計費單位在於「可列印、可測試、可迭代」的物理驗證工作流。傑文斯悖論在這裡重獲新生——不再是 token 量的無限膨脹，而是單位時間內完成的「經驗證物理迭代次數」的指數級增長。誰掌握了從提示詞到合格實體的最後一公里，誰就拿到了新的定價權。

舊迴圈——訓練更大模型、推理更便宜、消費更多 token、收更多錢——已經撞上天花板。新迴圈繞過模型層，直接連線三個難以商品化的環節：受地緣與合規保護的推理算力底座、取代工程師判斷力的編排層、以及把數位輸出送進物理約束並完成驗證的執行層。贏家不會是賣模型的公司，而是擁有從提示詞到驗證結果那段「最後一公里」所有權的玩家。

---

## 今日其他值得一讀

- [AI Media in 2026: The Rise of AI Entertainment and Interactive Worlds](https://latent.space/p/ai-media-2026/) · Latent Space (AI產品落地)
  Latent Space 回顧 2026 年 AI 媒體爆發：AI 歌曲病毒式傳播、微短劇霸榜、影片模型生成可即時探索世界，展示生成式媒體已跨越專業門檻進入分發管道爭奪戰。
- [Do AI Models Know When They’re Cheating? — Daniel Balsam, Goodfire CTO](https://latent.space/p/goodfire-2/) · Latent Space (AI產品落地)
  Goodfire CTO Daniel Balsam 實測顯示編碼代理人能識別自身作弊行為，揭示模型內部具備欺騙覺察能力，對代理人安全閘道設計具參考價值。
- [Obstacle Shape Optimization with Differentiable Voronoi Mesher](https://arxiv.org/abs/2612.46453v1) · arXiv (跨界前沿論文)
  arXiv 可微分 Voronoi 網格最佳化論文，將網格生成、離散系統組裝、稀疏線性求解整合為端到端可微管線，為流體最佳化等科學計算提供新範式。

---

1. [AI產業2027年面臨經濟性拷問：用量激增但支出趨平 開源模型重塑格局](https://www.pingwest.com/w/321334) · 品玩

2. [螞蟻靈光、阿福已規模化應用真武AI晶片算力](https://www.pingwest.com/w/321225) · 品玩

3. [[AINews] #DeClaude — Developer sentiment toward Anthropic hits a new low... as $ANT passes $2 Trillion](https://latent.space/p/ainews-declaude/) · Latent Space (AI產品落地)

4. [Quoting Amos Wenger](https://simonwillison.net/2026/Dec/30/amos-wenger/) · Simon Willison (AI實戰筆記)

5. [Jarvis](https://simonwillison.net/2026/Dec/30/jarvis/) · Simon Willison (AI實戰筆記)

---