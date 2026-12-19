# 安全性與私下通報

Please keep sensitive details private. If private reporting is unavailable, request a confidential contact without revealing the issue.

## 通報途徑

1. 如存放庫已啟用私下漏洞通報，請在 GitHub 的 **Security and quality** 中選 **Report a vulnerability**。[GitHub 操作說明](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately)
2. 若沒有此選項，可透過已知的私人維護管道聯絡。若只看得到公開 Issues，請僅詢問「請提供本專案的安全問題私下通報管道」。等取得可信的私下管道後，再分享內容。
3. 如果連公開提問管道也不存在，請先保留報告，等維護者公布聯絡方式。勿將細節、重現檔或個資放進公開留言、PR、截圖或測試產物。

私下回報時，請提供受影響的版本、作業系統、觸發條件、預期與實際行為、影響及經過去識別的最小合成案例。請勿附上真實工程模型、帳號、密碼、金鑰或整份環境紀錄。

## 使用邊界

工作台設計供單機使用。僅使用本機啟動器顯示的回送位址，勿將服務公開到網路。請從可信來源取得封包，先比對對外公布的 SHA-256，再執行本機檢查。套件內的雜湊表可以檢查檔案變動，無法單獨驗證發行者身分。

若發現結果異常，請先暫停採用相關數值。一般數值或操作錯誤可依[問題排查](SUPPORT.md)回報。涉及資料外洩、未授權操作或不受信任輸入可能造成的風險時，請採用上方私下途徑。
