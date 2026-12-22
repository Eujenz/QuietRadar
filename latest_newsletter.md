> 出刊時間：2026-12-22 12:03 ｜ 本期精選：7 則

---

# 當模型智力變成白菜價，模型商卻把梯子收走了

Anthropic 同一天釋出兩個訊號：Opus 5.6 以不到前任狀態一半的單位任務成本，拿下智力指數榜首[¹](https://simonwillison.net/2026/Dec/21/artificial-analysis/)；Y Combinator 合夥人則揭露，AI 原生創業團隊在批次期間就能衝上 200 萬美元年化經常性收入[²](https://latent.space/p/how-y-combinator-reinvented-itself-for-ai-jared-friedman-y-combinator/)。但同樣一天，Anthropic 聯合創始人宣佈：下一代 Opus 將封鎖大語言模型預訓練研究，理由是模型愈來愈擅長發現「算力乘數」[³](https://simonwillison.net/2026/Dec/21/claude-5-6/)。三則新聞指向同一個結構性轉折——**模型層的智力正在商品化，但掌握模型的平臺正收緊對下游開發者的管制權，利潤池加速流向編排、驗證與應用層。**

### 智力曲線彎得比預期更陡

Artificial Analysis 的基準測試把 Opus 5.6 的智力指數定在 65 分，比前冠軍 Fable 5.2 高 3 分、比 Opus 5.5 高 10 分；更關鍵的是，其「低強度」模式得分 59，已經超過上一代「最高強度」的 55[¹](https://simonwillison.net/2026/Dec/21/artificial-analysis/)。Latent Space 直指核心：這是「智力成本 10 倍下跌」的時刻[⁴](https://latent.space/p/ainews-claude-opus-sonnet-5-6/)。Sonnet 5.6 維持原價卻大幅升級[³](https://simonwillison.net/2026/Dec/21/claude-5-6/)，意味著開發者用同樣預算能買到顯著更強的推理能力。當單位智力價格跌破心理門檻，「模型夠不夠聰明」不再是瓶頸，瓶頸轉移到「模型願不願意讓你用」以及「你能不能把它串進生產流程」。

### 平臺收梯子：把算力乘數關在自家後院

Anthropic 給出的理由直白：模型愈來愈擅長發現「算力乘數」——用同樣算力訓練出更強模型的演演演演算法捷徑[³](https://simonwillison.net/2026/Dec/21/claude-5-6/)。若這類捷徑變得觸手可及，強大 AI 的風險會擴散得更快。邏輯自洽，但商業意涵尖銳：剛把智力賣給開發者的平臺，轉身封鎖開發者通往下一代智力的探索路徑。這不是安全對齊的技術細節，而是平臺權力的經典劇本——**商品化互補層（智力推理），壟斷增值層（架構搜尋與算力最佳化）**。開發者在 API 端獲得廉價智力，卻在訓練端被切斷向上突圍的可能。

### 價值外溢：YC 批次裡的 200 萬美元證據

Jared Friedman 在播客中說，下一個大市場是「為代理人而非人類建產品」[²](https://latent.space/p/how-y-combinator-reinvented-itself-for-ai-jared-friedman-y-combinator/)。YC 批次內衝上 200 萬美元 ARR 的團隊，不是在比拼誰的基座模型更強，而是在比拼誰能把廉價智力封裝成可驗證、可編排、可計費的原子能力。掘金社群裡，開發者用 AI 寫微信小遊戲上線[⁵](https://juejin.cn/post/7641048219231010862)、抱怨 AI 生成頁面「一眼假」[⁶](https://juejin.cn/post/7717589133097435190)、質疑軟體還能不能賣錢[⁷](https://juejin.cn/post/7718388156839968819)——這些看似零碎的聲音，共同勾勒出應用層的真實邊界：**模型給你 90 分的程式碼，剩下 10 分的工程化、合規、審美與分發，才是有人願意付費的地方。**

這輪平臺轉移剛剛完成。模型層把智力變成標準化輸入，卻把通往下一代智力的鑰匙握在手裡；應用層在廉價智力上疊加編排、驗證與場景知識，成為新的利潤池。贏家不再是擁有最強模型的人，而是控制「模型如何被允許進入生產流程」的編排層與分發管道。下一階段的競爭，將在許可權、審計軌跡與例外處理機制上展開——那才是平臺真正的護城河。

---

1. [Quoting Artificial Analysis](https://simonwillison.net/2026/Dec/21/artificial-analysis/) · Simon Willison (AI實戰筆記)

2. [How Y Combinator Reinvented Itself for AI | Jared Friedman, Y Combinator](https://latent.space/p/how-y-combinator-reinvented-itself-for-ai-jared-friedman-y-combinator/) · Latent Space (AI產品落地)

3. [Claude 5.6 Sonnet and Opus, provided Anthropic will let them work for you](https://simonwillison.net/2026/Dec/21/claude-5-6/) · Simon Willison (AI實戰筆記)

4. [[AINews] Claude Opus 5.6 and Sonnet 5.6 deliver SOTA LLM -and- 10x drop in cost of intelligence, amid #DeClaude controversy](https://latent.space/p/ainews-claude-opus-sonnet-5-6/) · Latent Space (AI產品落地)

5. [我用AI做了個微信小遊戲-上線了](https://juejin.cn/post/7641048219231010862) · 掘金熱門

6. [AI 做出來的頁面，為什麼一眼就能看出來](https://juejin.cn/post/7717589133097435190) · 掘金熱門

7. [AI 都快把軟體做成白菜價了，為什麼還有人願意花錢買軟體？](https://juejin.cn/post/7718388156839968819) · 掘金熱門

---