# 授權與算例來源

本套件的程式碼、測試、文件與自建算例採用 [Mozilla Public License 2.0](LICENSE)。授權全文也可由 [Mozilla](https://www.mozilla.org/MPL/2.0/) 取得。

`SPDX-License-Identifier: MPL-2.0`

This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0. If a copy of the MPL was not distributed with this file, You can obtain one at https://mozilla.org/MPL/2.0/.

## 來源與範圍

- 求解器、模型編輯器及原有回歸測試沿用 PhysicsLite 0.6.0 的結構模組與後續 CPU 修訂，另增獨立啟動、拉壓桿、輸入驗證與測試。其餘產品不屬此套件。
- [四個基礎算例](EXAMPLES.md)採自建數值與解析式。另有四組 A／B 示範，分別為雙梁翼盒、海上能源導管架、看台索撐頂棚與雙聯伺服器機架。這些算例的幾何、斷面、材料參數與荷載均為合成輸入。
- 淡江大橋為「簡化梁／索模型，非實橋驗算」。原示範程式的公開跨徑及支承概念參考[公路局《臺灣公路工程》](https://ws.thb.gov.tw/001/Upload/OldFile/resource/html/doc/%E5%87%BA%E7%89%88%E5%93%81-%E5%8F%B0%E7%81%A3%E5%85%AC%E8%B7%AF%E5%B7%A5%E7%A8%8B/4711-12WEB.pdf#page=6)與 [e-mosty 04/2025](https://e-mosty.cz/wp-content/uploads/e-mosty-Dec25.pdf#page=32)。幾何、索線、材料和荷載由程式自行定義。上列文獻僅提供連結，未附其原文、圖面、影像、影片或設計檔案。前述文獻及商標的權利歸原權利人。
- `bridge_knn.json` 是由 81 組合成橋例數值計算產生的網格建議表，可用 `audit_mesh.py` 重算。表內未存放實測紀錄。

## 0.1.0-rc.2 的文件、圖與資料

上列 MPL-2.0 標示亦涵蓋下列專案自製內容。JSON、CSV 及 SQLite 檔案的授權資訊集中於本文件，另行取用時請一併保留本說明及 [LICENSE](LICENSE)。

| 內容 | 檔案與來源 |
|---|---|
| 使用說明及示範圖 | 操作說明、方法說明、`docs/` 的四篇算例說明、[繪圖程式](tools/render_showcase.py) 與 `docs/assets/` 的自製封面及四張算例 SVG |
| 模型與生成程式 | `examples/` 的 JSON、`showcase/` 的原創參數與模型生成程式、`frame.py` 的梁索模型及 `bridge_knn.json` 的合成資料 |
| 算例資料庫 | [catalog.py](catalog.py) 的資料結構與產生程式，以及 [data/](data/README.md) 下的 `cases.json`、`cases.csv`、`sections.csv` 和 `structural.sqlite3` |

授權標示限於本專案可授權的內容。對於通用公式、物理原理及單一數值，本專案不主張專屬權利。外部文獻、軟體及商標依其各自條款處理，詳見[第三方說明](THIRD_PARTY_NOTICES.md)。
