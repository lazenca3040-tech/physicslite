# PhysicsLite Structural 算例資料庫

這組資料讓你從圖表中的一個數字，回查它的母模型、截面、荷載、支承、網格與有號測點。收錄 4 個基礎題、4 組各 2 個變體及 1 個橋例，共 13 組靜力輸入。另有 81 筆合成網格樣本。**淡江大橋｜簡化梁／索模型，非實橋驗算**。

## 快速使用

- [cases.csv](cases.csv) 每題一列。依 `case_id` 找到 A 題及同名加 `_b` 的 B 題，先看 `metric`、`value`、`unit`，再看檢查狀態。以雙梁翼盒為例，載重作用線改變後，翼尖後減前的有號高差從 −4.751 變為 +4.564 mm。
- [sections.csv](sections.csv) 以 `case_id + section` 找到該模型使用或保留的截面。兩份 CSV 均為 UTF-8、逗號分隔、小數點為句點。試算表若有亂碼，請以 UTF-8 匯入。
- [cases.json](cases.json) 可取得完整輸入和每級收斂紀錄。取 `cases[i].model` 即為該題獨立模型。橋例若要重現自動網格與 M3 測點，請使用原始 `bridge` 參數。整份目錄 JSON 不可當成單題匯入。
- [structural.sqlite3](structural.sqlite3) 可用 SQLite 唯讀查詢。以下指令在已安裝相依套件的專案根目錄執行。

```console
python -B catalog.py
python -B catalog.py --output catalog-rebuild
python -B -m unittest test_catalog -v
python -B audit_mesh.py
```

第一行重算 13 題，唯讀核對 JSON、兩份 CSV、SQLite 內容與關聯，並核對 81 筆資料是否與原始樣本一致。第二行在新目錄或空目錄寫入四個資料檔並核對，遇到非空目錄即停止。第三行包含符號、關聯、變造與覆寫保護測試。第四行額外對 81 組橋例各解兩次，重算起始網格建議。

## 三個可直接執行的查詢

先從 A/B 的有號量看改變方向。只有相同定義及單位才可相減。

```sql
SELECT a.title, a.metric, a.unit, a.value AS A, b.value AS B,
       b.value - a.value AS delta
FROM cases a JOIN cases b ON b.case_id = a.case_id || '_b'
WHERE a.variant = 'A' AND b.variant = 'B'
  AND a.metric = b.metric AND a.unit = b.unit
ORDER BY a.case_id;
```

再查橋例同一母梁 M3 的 i 端有號彎矩及 Z 向力平衡。最後一級約 +58,020.31 kN·m。節點與構件在資料庫採零起算，畫面編號須加一。

```sql
SELECT c.warning, p.member + 1 AS M, p.node + 1 AS N, h.n, h.my_kNm,
       h.my_change_pct, b.load_kN, b.reaction_kN, b.imbalance_kN
FROM history h JOIN probes p USING(case_id)
JOIN cases c USING(case_id) JOIN balance b USING(case_id,n)
WHERE h.case_id='bridge' AND b.axis='Z' ORDER BY h.n;
```

查出屋緣上掀後，最後一級裡不承受拉力的索。

```sql
SELECT s.case_id, s.n, s.member + 1 AS M
FROM slack s JOIN summary USING(case_id,n)
WHERE s.case_id='stadium_b' ORDER BY s.member;
```

## 欄位字典

| 表或檢視 | 定義與單位 |
|---|---|
| `metadata` | 求解器版本、目錄格式、適用範圍、梁卜松比、網格樣本來源與固定線載重。JSON 頂層另有 `units`。 |
| `cases` | 主鍵 `case_id`。題名、A/B、條件、來源、問題與指標。基礎題和橋例採最大總位移，A/B 採各模組的 `metric(model,result)`。模型指紋為 `showcase.fingerprint` 的排序緊湊 JSON SHA-256，僅涵蓋模型。 |
| `summary` | cases.csv 同欄。各題最後一級網格、峰值、彎矩與數值狀態，含程式版本。 |
| `bridge_inputs` | q 總線載重 kN/m、w 梁距 m、h 塔高 m、a 單索面積 m²、e 偏載率 %。 |
| `nodes` | 原節點座標 X/Y/Z（m）、支承代碼、三向集中外力（kN）。支承代碼見[方法](../METHOD.md)。 |
| `bars` | 母構件、原節點 i、j、截面代碼、沿實長均布的 q（kN/m），正值向全域 −Z。 |
| `sections` | 合成彈性模數 E（GPa）、面積 A（m²）、二次矩 Iy、Iz 與扭轉常數 J（m⁴）、外緣距離 cy、cz（m）。梁的 ν 固定 0.30，G = E/2.6。桁架桿 truss 與索 stay 僅用 E、A。代碼 steel 仍須查個別模型假設。 |
| `probes` | 母梁 member 的 i 端 node，座標查 nodes。yx、yy、yz 為局部 +y 的全域方向餘弦。節點作用於構件的端矩依右手定則取正。純桁架無此列。 |
| `responses` | 最後一級原節點三向位移（mm）、支承反力（kN）與反力矩（kN·m）。全域反力矩 my 與局部測點 My 定義不同。 |
| `history` | 每題、每級 n 的實際節點數與元素數，最大總位移 mm、全模型與梁端及桁架軸桿正應力絕對值峰值 MPa、最大索力 kN、正規化殘差、峰值相鄰級最大差 %、有號 My 與增量 kN·m、My 變化 %、是否確實加密。JSON 的 changes 順序為位移、梁應力、索力、全構件應力。 |
| `balance`、`slack` | 依 case_id、n 查各全域軸的外力、反力、力差 kN 與對原節點 0 的合力矩 kN·m。slack 每列是一支鬆弛母索。 |
| `mesh_samples` | [原始表](../bridge_knn.json) 的每列為 w、h、a、偏載率絕對值、差異比及起始段數。q = 40 kN/m。由 1 到 2 段的位移、梁應力、索力相對差最大值超過 0.02 即標 2，否則標 1。僅供五近鄰起始段數建議。 |

## 如何解讀空值與誤差

- SQLite 的 1、0 對應真、假。NULL 或 CSV 空欄表示不適用、無比較基準或無註記。只有實際加密且鬆弛集合不變，才比較 0.5% 門檻。`passed` 看四峰值，`probe_passed` 另看同點 My。無梁、初始級或 |My| ≤ 10⁻⁷ kN·m 時無測點相對差判定。兩項均成立才會標記 `numerical_checks_passed`。
- 例如導管架是純桁架，僅有一級。仍可檢查軸力與整體平衡，無從以這筆資料判斷網格收斂。所有題目的 `design_capacity_checked` 都是 0。小位移靜力結果不涵蓋局部應力集中、材料強度、疲勞、挫屈或實際結構驗證。
- 求解器允許的正規化平衡殘差上限是 10⁻⁶。跨機重算時浮點數可能有尾差。目錄檢查的相對及絕對容差各 10⁻⁷，合力矩絕對容差 10⁻⁴ kN·m。原始模型、離散狀態與樣本逐項核對。發行檔位元完整性另依套件雜湊清單檢查。

輸入源自 [examples](../examples)、[showcase](../showcase) 與 [frame.py](../frame.py) 的合成模型，求解經 [bridge_api.py](../bridge_api.py) 的自動模式。資料來源、引用與授權詳見 [NOTICE.md](../NOTICE.md) 及 [LICENSE](../LICENSE)。
