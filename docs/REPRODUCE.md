# 從乾淨副本重做數值與圖

以下指令在解壓後的根目錄執行。先依 [安裝說明](../README.md) 準備 Python 與 NumPy。若使用專案虛擬環境，請以 `.\.venv\Scripts\python.exe` 取代 `python`，或先啟用虛擬環境。

```powershell
python -B launch.py --check
python -B audit_mesh.py
python -B catalog.py
python -B tools/render_showcase.py --output rebuilt-figures
```

第一行核對發行檔案雜湊並跑單元及 HTTP 測試。沒有清單的開發副本會說明未檢查完整性。第二行對橋例的 81 筆建議重算兩個分段。第三行驗證 13 組模型和資料庫。第四行另建五張 SVG，需要空目錄。浮點尾數與 SQLite 檔案排列可能因平台而不同，重算請比較欄位與容差。只有核對同一份發行檔時才比雜湊。

## 可重複的 Chrome 操作

測試機使用 Windows x64、Chrome 136、Node.js 24.22.1 和 Playwright 1.62.1。日常求解不需要 Node.js。開發者可在專案外另建測試目錄安裝 Playwright，Chrome 必須已安裝。

1. 在根目錄執行 `.\Start.cmd --no-browser`，保留該視窗，複製當次畫面列出的完整網址。
2. 在根目錄開第二個 PowerShell 視窗，執行下列指令。安裝開發套件需連線。每次測試各建一個目錄，避免混入舊結果。
   
```powershell
$qa = Join-Path $env:TEMP ("physicslite-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $qa | Out-Null
npm install --prefix $qa --no-save --ignore-scripts playwright@1.62.1
$env:NODE_PATH = Join-Path $qa "node_modules"
$url = Read-Host "Paste the local /frame URL"
node .\browser_test.cjs $url (Join-Path $qa "results")
```

3. 檢查最後一行、`results/summary.json` 和下載檔。回到原視窗按 Ctrl+C 關閉服務。測試包含建模、支承不足、故意留白、載入、加密、同點未過、反力及構件 CSV、JSON 重開、範例切換、比較鎖和輸出。截圖及測試輸出留在開發者本機。
4. 若 Node 22.8 在非英文路徑載入測試框架時失敗，請改用上述 Node 24 環境。一般啟動器不依賴 Node。

## 應可故意重現的不通過狀態

- 淡江大橋「簡化梁／索模型，非實橋驗算」保留預設值，把 M3 換為 M13。峰值比較可過，M13 同點差約 10.302%，應顯示未過。固定測點後才比較下一級。
- 導管架與空間桁架沒有可切分的梁。兩案都應顯示梁網格檢查不適用。請看反力及 [獨立力法](../test_offshore.py) 或解析解。
- 刪除唯一支承或清空必要欄位時，應停止求解或要求補正。任何已修改的模型均須重算。
- 所有案例的 `design_capacity_checked` 必須為 false。峰值與測點的數值檢查只反映相鄰網格的變化。
