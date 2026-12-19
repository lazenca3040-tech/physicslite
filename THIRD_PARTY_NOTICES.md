# 第三方軟體與資料來源

PhysicsLite Structural 0.1.0-rc.2 的原始碼與算例包提供相依版本清單、操作說明和測試腳本。下列軟體由執行環境另行提供或下載。套件內沒有附帶其安裝程式、Python wheel、瀏覽器、字型或 GitHub Action 的原始碼。

| 使用情境 | 外部軟體與用途 | 上游說明 |
|---|---|---|
| 本機求解 | CPython 3.12 x64 為參考環境。NumPy 版本依 [requirements.txt](requirements.txt) 固定為 2.3.5。 | [Python 授權與歷史](https://docs.python.org/3.12/license.html) · [NumPy 2.3 授權](https://numpy.org/doc/2.3/license.html) |
| 重建、檢查資料表 | [catalog.py](catalog.py) 透過 Python 的 `sqlite3` 模組呼叫執行環境的 SQLite 引擎。 | [SQLite 版權說明](https://www.sqlite.org/copyright.html) |
| 瀏覽器自動化測試 | [browser_test.cjs](browser_test.cjs) 另需 Node.js、Playwright 和 Google Chrome。一般使用者可直接操作網頁，免裝測試工具。 | [Node.js 授權](https://github.com/nodejs/node/blob/main/LICENSE) · [Playwright 授權](https://github.com/microsoft/playwright/blob/main/LICENSE) · [Chrome 條款](https://www.google.com/chrome/terms/) |
| 選用的持續整合 | [checks.yml](.github/workflows/checks.yml) 引用兩個官方動作，實際版本由檔案中的完整提交雜湊指定。 | [actions/checkout](https://github.com/actions/checkout/tree/3d3c42e5aac5ba805825da76410c181273ba90b1) · [actions/setup-python](https://github.com/actions/setup-python/tree/6d4fd22b20465ccc0f7354476588e8df7c9ca0e0) |

若另行打包執行環境，請依實際散布的版本檢查各套件及其相依元件的授權和聲明。NumPy 安裝檔可能包含額外的數值函式庫，可查該安裝檔隨附的授權清單。上表只說明本專案使用這些工具的位置。

## 隨附資料與外部文獻

[structural.sqlite3](data/structural.sqlite3) 存放專案建立的表格、參數與計算結果。資料內容及配套 SVG、說明書、生成程式的授權列在 [NOTICE.md](NOTICE.md)，與 SQLite 引擎的條款分開。

淡江大橋為「簡化梁／索模型，非實橋驗算」。跨徑和支承概念的公開參考文獻列於 [NOTICE.md](NOTICE.md)。引用連結不授予重製原文獻、圖像或商標的權利。
