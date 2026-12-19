# PhysicsLite Structural v0.1.0-rc.2

在自己的電腦上建立三維梁、桁架和僅受拉索模型，從邊界條件一路查到單一構件的有號內力。工作台使用繁體中文，採 CPU 雙精度運算。附原始碼、測試及可重算的合成資料。

**第一題建議試海上導管架。** 少掉一根斜撐後，整架最大正應力絕對值只增加 2.48%，相鄰斜撐的拉力卻增加 140.72%。切換 A、B，打開構件 CSV 核對 N1 → N6。

其他三組可用同一個按鈕比較翼盒的高差反轉、看台頂棚拉索鬆弛及機架的前後側移。另附四個解析算例、淡江大橋「簡化梁／索模型，非實橋驗算」，以及 81 筆合成網格樣本。SQLite、CSV 和 JSON 可離線查詢。

### 開始使用

1. 完整解壓 `PhysicsLite_Structural_v0.1.0-rc.2.zip`。建議 Windows 64 位元 Python 3.12。依 README 安裝 requirements.txt 指定的 NumPy。
2. 執行 `Verify.cmd`，確認結束碼 0。再開 `Start.cmd`，瀏覽器會連到本機。
3. 從「算例」選一組，按「重算兩組原題」。切換 A 或 B，按「加密網格與分析」，再匯出逐項結果。

### 驗證範圍

Windows 的 Python 測試共 68 項。Chrome 操作測試有 21 次單案求解、4 組雙案比較及 60 個下載檔。未驗收 macOS、Linux、手機實機、其他瀏覽器或商用求解器比對。模型上限為原始節點 150、母構件 260、細分節點 540。

本版限小位移彈性骨架靜力研究。色階顯示元素最大正應力絕對值。未提供板殼、實體、接觸、疲勞、挫屈、動力或規範承載驗算。分析完成與網格檢查通過均不表示設計安全。

### English

A local, source-available release candidate under MPL-2.0 for static 3D frames, trusses and tension-only stays. Explore four paired load-path experiments, inspect reactions and signed moments, and reproduce the 13-model catalog. Start with README.en.md. The browser UI is in Traditional Chinese. For education and numerical investigation only.

### 授權

專案採 Mozilla Public License 2.0。完整條款、資料來源及第三方相依資訊見套件的 LICENSE、NOTICE.md 與 THIRD_PARTY_NOTICES.md。
