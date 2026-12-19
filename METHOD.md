# 演算法、資料格式與重現方式

## 1　幾何與自由度

模型長度為 m，節點力為 kN，角度為 rad。節點依序存放 `[X, Y, Z, support, FX, FY, FZ]`。支承值 `free` 表示自由，`base` 固定六自由度，`pin` 限制三向平移，`pinRx` 加限繞全域 X 旋轉，`z`、`y`、`xy`、`yz` 限制字面所列平移自由度。只連接鉸接桿或索的節點不設旋轉自由度。

構件依序存放 `[i, j, section, q]`。JSON 索引從 0 開始，畫面和 CSV 從 1 開始。q 為沿構件實長的均布線載重，單位 kN/m，正值向全域 −Z。軸桿與索只能使用節點力，q 必須明填 0。支承反力列在原始節點。未提供外加節點力矩、梁端釋放或指定位移。

斷面依序存放 `[E, A, Iy, Iz, J, cy, cz]`。E 以 GPa 輸入，轉為 kN/m² 時乘以 10⁶。A 為 m²，Iy、Iz 為截面二次矩，J 為扭轉常數，三者均用 m⁴。cy、cz 為沿局部 y、z 的最外緣距離，單位 m。梁的卜松比固定 0.30，G = E / 2.6。軸桿 `truss` 和受拉索 `stay` 僅用 E 和 A，後五欄以零表示無該項剛度或外緣欄位。其他可用斷面名稱為 `steel`、`deck`、`rib`、`tower`，相同名稱共用一組性質。

介面的「通用梁」沿用 JSON 代號 `steel`，以相容舊模型。請讀取該模型的 `sections.steel` 核對材料與截面。例如懸臂梁使用 E = 200 GPa，雙梁翼盒使用 E = 70 GPa。不可從代號推定鋼種、降伏強度或容許應力。內建模型可按 `case_id` 和 `section` 查閱 [sections.csv](data/sections.csv)。

局部 x 沿 i 到 j。一般以全域 Z 與局部 x 叉積得到局部 y，當 |x 的全域 Z 分量| ≥ 0.9999 改用全域 Y。局部 z 為 x 與 y 叉積。改變構件順序或接近直立方向時，要重新核對局部軸。斷面不支援自訂轉角。最小母構件長度 0.001 m。

## 2　如何從輸入得到結果

1. 依每個元素的局部剛度及方向轉換組裝整體剛度矩陣。以每段兩端各一半的集中力近似均布荷載，逐級縮短分段以檢查誤差。未加入固定端等效分布荷載力矩。
2. 套用支承後對自由度方程做對角縮放，進行 Cholesky 分解與回代。縮放後分解對角值小於 10⁻⁶ 或分解失敗即中止。以未縮放矩陣計算殘差和支承反力。
3. 受拉索依試算軸力符號反覆啟閉，拉壓桿維持剛度。若失去穩定、啟閉超過迭代上限，停止且不輸出有效解。未計索垂度或初張力。
4. 檢查三向外力及反力和、對第一個節點的合力矩，以及自由度殘差最大絕對值。合力矩除以模型最大座標跨度與 1 m 的較大值。三項取最大後，以外力向量的 1 範數正規化，分母最低取 10⁻¹²。大於 10⁻⁶ 或非有限值即停止。
5. 梁端估值為 |N|/A + |My|cz/Iy + |Mz|cy/Iz，每元素取兩端較大者。這是以最外纖維距離估計的包絡值，對非矩形斷面可能偏保守。軸桿只取 |N|/A。由 kN/m² 換成 MPa 除以 1,000。色階為逐元素的絕對值，局部彎矩及軸向應力另保留正負。

## 3　收斂判定

橋例用間距、塔高、單索面積、偏載率絕對值四個特徵，以範圍正規化的歐氏距離找最近五組合成輸入。由五者多數決建議起始分段，超出資料範圍從一段開始。資料標籤依 1 → 2 段的位移、梁端應力及最大索力中最大相對變化是否超過 2% 產生。此建議只改變起始網格。手動模型預設從一段開始。

有線載重的梁與所有 `steel` 通用梁逐級加倍細分，索、桁架桿、沒有線載的其他梁保留原拓樸。上限為 64 段及 540 個節點。相對差以新值的絕對值作分母，峰值分母下限 10⁻⁹。下表各欄必須分開解讀。

| 完整 JSON 欄位 | 判讀方式 |
|---|---|
| `passed` | 網格確實變細，鬆弛索集合不變，最大總位移、梁端正應力、索拉力、全構件正應力四項相鄰級變化最大值 ≤ 0.5%。達標即停止自動加密。 |
| `probePassed` | 指定母梁 i 端、固定局部軸的有號 My，相鄰級變化 ≤ 0.5%，且網格變細及鬆弛集合穩定。缺乏比較、沒有梁或新值絕對值 ≤ 10⁻⁷ kN·m 時為 null。 |
| `numerical_checks_passed` | 前兩項同為 true 才成立。若測點未過，可提高起始分段再檢查。兩項達標仍不保證所有位置的誤差。 |
| `design_capacity_checked` | 永遠為 false。本工具不作容許值或強度設計判定。 |

## 4　讀取檔案

- `result.elements` 每列依序為 i、j、斷面名稱、母構件編號、軸力 kN、最大絕對正應力 MPa、局部端力向量。向量前後六項各為起端與終端的三力及三矩，單位 kN 與 kN·m。元素以細分後的編號輸出。
- `result.axialStress_MPa` 為逐元素有號 N/A，正為拉力。`displ` 為三向 mm，`rot` 為 rad，`reaction_kN` 為合反力。`imbalance_kN`、`imbalance_kNm` 為力及力矩殘差分量。
- `request_sha256` 依送入求解的 JSON 物件由 Python 排序鍵名、無多餘空格、ASCII 跳脫後雜湊。這個值可追蹤輸入，無法驗證輸出檔簽章。模型檔上限 2.1 MB，記錄版本與單位。完整結果重新匯入只恢復輸入。自訂檔請以 [examples/](examples/) 的原始模型為格式範本。

## 5　用 /compare 重算兩組原題

畫面中的「重算兩組原題」會送出 `POST /compare`。本機程式只接受一個 `case` 欄位，值限 `wing`、`offshore`、`stadium`、`rack`。檔名、路徑、額外模型或求解參數都會被拒絕。[比較程式](showcase/__init__.py) 先核對內建 JSON 和生成程式的模型內容，再逐案以自動起始分段求解，彎矩測點預設為第一根梁的 i 端。純桁架無測點。

若要直接核對回傳資料，先執行 `Start.cmd`，從顯示的 `http://127.0.0.1:PORT/frame` 讀取本次埠號，另開 PowerShell 執行下列指令。若收到 HTTP 409，請待前一次求解結束後重試。

```powershell
[int]$port = Read-Host '輸入本次啟動的埠號'
$pair = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:$port/compare" -ContentType 'application/json' -Body '{"case":"wing"}'
$pair.rows | Format-Table variant, label, value, peak_abs_MPa, numerical_checks_passed
$pair | Select-Object metric, unit, delta, design_capacity_checked
```

| 欄位 | 判讀方式 |
|---|---|
| `metric`、`unit`、`rows[].value`、`delta` | [四題各自的觀察量](EXAMPLES.md)、單位、A 與 B 讀值、B 減 A 的有號差。兩案按 A、B 排列。 |
| `rows[].model_sha256` | 只雜湊該案模型，可與 [cases.csv](data/cases.csv) 的同名欄位比對。單案的 `request_sha256` 另涵蓋送出的求解設定。 |
| `rows[].peak_abs_MPa`、`peak_mm`、`slack_members` | 全模型正應力絕對值峰值、最大總位移、鬆弛索的畫面編號。此清單從 1 編號，`history[].slack` 仍從 0 編號。 |
| `rows[].force_residual_kN`、`moment_residual_kNm`、`residual` | 合力與合力矩殘差向量及正規化殘差。 |
| `rows[].peak_pass`、`probe_pass`、`numerical_checks_passed` | 分別對應單案的 `passed`、`probePassed` 和總判定。逐級資料見各案 `history`。 |

對照 JSON 只保存兩個原題的摘要及加密歷程。需要逐構件內力、反力或修改後的模型時，請在工作台逐案求解並下載「完整 JSON」。對照的 `design_capacity_checked` 固定為 `false`。

## 6　重現與測試

- 在套件目錄執行 `python -B launch.py --check`，可重做檔案完整性及 Python 測試。若有意修改原始碼，改用 `python -B -m unittest discover -v` 單獨執行測試。SHA-256 清單只核對內容差異，無法證明發行者身分。
- `python -B audit_mesh.py` 重算 81 組、共 162 次求解，核對所有建議與原差異指標。此選用檢查唯讀。
- `python -B catalog.py` 重算 13 筆案例，核對 JSON、CSV 與 SQLite。若要重建，依[資料庫說明](data/README.md)指定新目錄。使用 `python -B tools/render_showcase.py --output figures-rebuilt` 可在新的空目錄重建封面及四張 SVG。圖像用於對照測點，數值檢核仍以模型、平衡及各案測試為準。
- 瀏覽器測試另需 Node.js、Playwright 與 Chrome。先由 `Start.cmd --no-browser` 啟動，再於第二個命令視窗執行 `node browser_test.cjs http://127.0.0.1:PORT/frame test-output`，把 PORT 換為當次顯示的埠號。輸出目錄必須為新目錄或空目錄。測試只讀內建合成模型及本次產生的檔案。
