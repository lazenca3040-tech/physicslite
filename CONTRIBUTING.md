# 參與 PhysicsLite Structural

This project accepts reproducible numerical checks, synthetic examples, documentation corrections and focused fixes. Use [private reporting](SECURITY.md) for sensitive issues.

歡迎提交可重現的數值差異、原創算例、文件修正與程式修補。請先讀[行為準則](CODE_OF_CONDUCT.md)及[方法與限制](METHOD.md)。

## 如何提出修改

1. 用一句話說明要解決的問題。若已有對應的 Issue，附上編號。每次 PR 聚焦一個可獨立驗收的修改。
2. 先以最小合成例重現問題。修正錯誤時，附一個修改前會失敗、修正後會通過的測試。保留原本的反例。
3. 說明受影響的數值、單位、介面或模型格式。提交前移除使用者名稱、磁碟路徑、下載檔、日誌與憑證。
4. 新增原始碼請保留專案的 `SPDX-License-Identifier: MPL-2.0` 標示。確認有權依本專案[授權](LICENSE)提供所有內容，涉及資料或外部來源請同步修訂[來源說明](NOTICE.md)。

## 新算例的最低資料

- 清楚描述工程問題、適用條件、簡化假設以及無法判讀的現象。使用自行建立、可以公開的合成模型。
- 提供可重建的輸入、材料、斷面、支承、荷載方向、單位及固定觀測位置。兩個情境比較時，說明唯一變因和應保持不變的條件。
- 建立獨立基準。可用靜力平衡、解析式或另一種計算方法，註明容許誤差和依據。接近零的量用有單位的絕對誤差。對照同一求解器前後版本只說明回歸狀態。
- 把預期失敗或不適用的情況寫進測試，例如刪除支承、同點彎矩不收斂、純軸桿沒有梁端彎矩。淡江大橋相關結果須保留「簡化梁／索模型，非實橋驗算」。

## 本機驗證

依 [README](README.md) 建立環境。於專案根目錄，使用已選定的 64 位元 Python 3.12 環境執行下列命令。

```sh
python -m pip install -r requirements.txt
python -B -m unittest discover -v
python -B audit_mesh.py
```

更動介面時，依 [METHOD.md](METHOD.md) 另跑瀏覽器測試，實際走過載入、求解、改動、下載和重開。記錄平台、軟體版本、通過與未測項目。

[自動檢查設定](.github/workflows/checks.yml) 指定 Windows 與 Ubuntu 各自重跑 Python 測試和網格資料重算。瀏覽器與發行封包另行驗收。自動檢查沒有發布步驟。

## 檔案一致性

請保留 [.gitattributes](.gitattributes) 的換行規則。一般文字採 LF，Windows 批次檔採 CRLF，`bridge_knn.json` 以原位元組保存。勿用格式化工具改寫這份已校驗的資料。

發行版的 `Verify.cmd` 會核對封包雜湊。修改原始碼後請使用上述開發命令。若變更會影響基準值、相依版本或網格資料，需交代原因和獨立驗證方式，避免只更新預期值。
