> 出刊時間：2026-12-31 11:48 ｜ 本期精選：6 則

---

# 當模型開始設計晶片，利潤池已流向把鑰的人

OpenAI 最新推出的 GPT-Ada 能從零設計出吞吐量達參考核心五倍的 64 位元 RISC-V 處理器、並啟動 Linux，更能重寫底層 GPU 核心，將相當於一億美元的硬體開銷壓至兩千八百萬美元[¹](http://www.geekpark.net/news/376141)；幾乎同一時間，甲骨文透過向博通借款一百五十七億美元，採購 OpenAI 自研的推理晶片 Jalapeño，並以全資持有、出租給 OpenAI 使用的模式完成交易[²](https://www.pingwest.com/w/321357)。這兩則新聞放在一起，輪廓立現：模型公司為了在推理成本戰中存活，被迫下場設計專用晶片，卻又因資本支出過重，不得不把晶片所有權交給雲端與金融資本。定價權正從「擁有最強模型」轉移到「掌握實體算力與驗證閘口」的人手中。

### 模型寫晶片、晶片養模型的工作流與資本陷阱

GPT-Ada 的展示不只是基準分重新整理。它在晶片微架構、底層運算元、博弈論演演演演算法等「硬約束」工程領域，展現出在面積、功耗、延遲、吞吐量相互衝突的條件下，尋找超越人類經驗最優解的能力[¹](http://www.geekpark.net/news/376141)。這意味著模型層開始具備重塑算力層的技術槓桿：它能寫出更高效的晶片，也能寫出讓現有晶片跑得更快的核心。但技術槓桿不等於商業話語權。OpenAI 並不擁有晶圓廠，Jalapeño 的量產需要龐大資金，於是出現甲骨文向博通舉債、全資持有晶片再租回給 OpenAI 的安排[²](https://www.pingwest.com/w/321357)。這與輝達對 Vera Rubin 系統採「只租不賣」模式如出一轍：算力正在成為受許可的服務，而非可買斷的資產。模型公司雖握有設計最佳化的鑰匙，卻把大門的產權拱手讓給了資本方。

### 驗證閘口取代模型能力成為新定價錨點

當模型能力可被蒸餾、被竊取、被開源社群以授權條款封鎖[³](http://www.geekpark.net/news/376183)[⁴](https://www.pingwest.com/w/321407)，單純的「模型聰明度」失去稀缺性。真正的稀缺轉移到「能不能證明這個模型在特定流程裡合規、安全、可審計」。在醫療帳單場域，通用催化劑以 5.15 億美元收購醫院系統作為測試床，AI 代理人接管帳單流程，保險公司隨即部署自己的代理人對抗[⁵](https://latent.space/p/how-ai-agents-are-transforming-healthcare-dhruv-parthasarathy-commure/)——這不是模型比拚，而是驗證與裁決權的爭奪。模型權重被盜、蒸餾糾紛、MITNC 授權封殺 Anthropic，皆指向同一結構：產業正在把邊界畫在「誰有資格驗證輸出」上。連具身智慧的模擬環境生成，都開始要求可追溯的功能場景程式與明確驗證標準[⁶](https://arxiv.org/abs/2612.48312v1)。掌握驗證基礎設施者，才能在算力租賃鏈條中收取過路費。

OpenAI Voyager 計畫首批受邀名單——AMD、Epic Games、Shopify、Higgsfield、Diode Computers——不是為了測試模型聰不聰明，而是為了在晶片、遊戲引擎、電商流程、機器人、光子計算等各自的物理邊界上，建立只有雙方認可的驗證協議。利潤池已不在模型層，而在把鑰的人手中：擁有晶片產權的資本方、擁有合規裁決權的驗證層、擁有專用部署場域的產業巨頭。模型公司若無法同時佔據驗證閘口，終將淪為為基礎設施付租金的租戶。

---

1. [OpenAI 最強模型 GPT-Ada：能造晶片、重寫核心，不向公眾開放](http://www.geekpark.net/news/376141) · 極客公園

2. [甲骨文擬向博通借款157億美元採購OpenAI定製AI晶片](https://www.pingwest.com/w/321357) · 品玩

3. [傳 Grok「蒸餾」Claude，馬斯克炮轟媒體；MiniMax 披露內部 AI 攻防實踐，推網路安全解決方案；《變形金剛 8》2027 年開拍](http://www.geekpark.net/news/376183) · 極客公園

4. [全球開源社群發起“MITNC”授權行動 限制特定AI企業程式碼使用權](https://www.pingwest.com/w/321407) · 品玩

5. [How AI Agents are Transforming Healthcare | Dhruv Parthasarathy, Commure](https://latent.space/p/how-ai-agents-are-transforming-healthcare-dhruv-parthasarathy-commure/) · Latent Space (AI產品落地)

6. [✨ AVeG: Agentic Generation of Verifiable and Task-Aware Simulation Environments for Embodied AI](https://arxiv.org/abs/2612.48312v1) · arXiv (跨界前沿論文)

---