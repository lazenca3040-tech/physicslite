# 題目背景與資料來源

這裡把「為什麼選這個問題」和「數字從哪裡來」分開記錄。下列連結提供工程背景。各算例的幾何、材料、荷載、反力和測點由本專案自行定義及計算。沒有從下列文獻擷取圖像、表格、原始模型或實驗數據，也沒有用它們背書計算結果。

| 題目 | 延伸閱讀 | 本套件如何設計比較 |
|---|---|---|
| [雙梁翼盒](wing.md) | [NASA NTRS 19940028619 · Structural testing of the technology integration box beam](https://ntrs.nasa.gov/citations/19940028619) | 以梁桿骨架示意彎扭。把同量升力從前梁移往後梁，另用自由體和互等功核對。 |
| [海上導管架](offshore.md) | [OSTI 1067926 · Jacket structure 討論](https://www.osti.gov/servlets/purl/1067926#page=25) | 自訂四腿桁架，在相同外力下刪一桿。另組只含三向平移的桁架相容方程，核對每支桿件。 |
| [看台頂棚](stadium.md) | [Letchford & Killen · Equivalent static wind loads for cantilevered grandstand roofs](https://www.sciencedirect.com/science/article/pii/S0141029601000852) | 將指定的局部上掀折算成節點力，研究鬆弛集合。沒有推估風壓係數。 |
| [雙聯機架](rack.md) | [FEMA E-74 `6.5.3.2 · Computer and communication racks](https://femae74.atcouncil.org/docman/abbreviated/section-6-5/77-70-femae-74-chapter6-5-3-2/file) | 以指定的水平靜力展示前後側移差。未採用地震譜、錨栓設計值或設備認證試驗。 |

## 如何回查數字

1. 從 [cases.csv](../data/cases.csv) 找 `case_id`。讀 `source` 指向的模型，以 [cases.json](../data/cases.json) 追查荷載及逐級摘要。各題皆有獨立驗算步驟與限制。
2. A 檔不加尾碼，B 檔尾碼為 `_b`。四組的[生成器](../showcase)及 `test_題名.py` 可核對兩檔只變更題目指定的條件。若重新編號，以兩端節點和原始座標辨認同一構件。
3. 展示圖由 [render_showcase.py](../tools/render_showcase.py) 讀取實算結果後繪製。線寬只用來區分梁與桿索，顏色為元素的最大正應力絕對值，原點和方向按模型定義。斜視投影下會有遮蔽，請用工作台旋轉或直接查 CSV。
4. 基本梁桿題、淡江大橋「簡化梁／索模型，非實橋驗算」及 81 筆網格樣本來源見 [NOTICE](../NOTICE.md)。第三方出版物及商標不隨專案授權。

## 適用界線

四個題目各自有可核算的量，限於相應的靜力理想化。未建立風場、海況、氣動力、設備耐震需求或接頭局部幾何。沒有做實體試驗或商用軟體交叉驗證。量測點、載重及網格策略改變後，請自行重做核對。
