修复日期：2026-12-08
涉及文件：`starter/kbqa/tools.py`
DEBUG_LOG5 — Bug ⑤ + ⑥ 修复记录
---

## Bug ⑤ + ⑥：`query_metrics()` 退款金额硬编码 0 + 订单数用 COUNT(\*)

(1) 现象：指标接口 6 题里，修到 Bug⑧ 后 M01/M02 仍然挂着。对比金标：M01 期望 `refund_amount=711`、`orders=602`，实际返回 `refund_amount=0`、`orders=876`；M02 期望 `refund_amount=214`、`orders=277`，实际 `refund_amount=0`、`orders=413`。退款金额永远是 0，订单数比实际多出一大截。
(2) 假设：看 tools.py L87-114 的 `query_metrics()`：SQL 用 `WHERE is_refund = 0` 把退款行过滤掉，第二列直接硬写 0；第三列用 `COUNT(*)` 数明细行而不是 `COUNT(DISTINCT order_id)`。前者直接导致退款金额为 0；后者因为一笔订单多件商品（POS 一条订单可能拆成多条明细），把明细行当订单数算。配套还有一处 `yuan(-refund_cents)`——修 SQL 前 `refund_cents` 来自硬写 0，`yuan(-0)` 碰巧对；修后退款金额是正数，这行必须改成 `yuan(refund_cents)`，否则退款金额会变成负数。
(3) 验证：对比 DEBUG_LOG4（修 Bug⑧ 后 14/22）和本次（修 Bug⑤⑥ 后 16/22）：<br>• M01: `refund_amount` 0 → 711（期望 711 ✅），`orders` 876 → 602（期望 602 ✅）<br>• M02: `refund_amount` 0 → 214（期望 214 ✅），`orders` 413 → 277（期望 277 ✅）<br>• M03/M04/M05/M06 全部保持通过，指标接口 **6/6 全过**<br>• 健康 N01 和检索通过数与 DEBUG_LOG4 一致（1/1 和 9/15），说明本次只改查询层、没影响清洗和索引
(4) 根因：`starter/kbqa/tools.py` 第 91-110 行 `query_metrics()` 函数存在两层拷贝粘贴错误：<br>1. 硬编码 0：SQL 第二列直接写死 `0` 代替退款金额汇总，退款行又被 `WHERE is_refund=0` 排除了，所以永远算不出退款。配套的 `yuan(-refund_cents)` 因为 `refund_cents=0` 碰巧返回 0 是对的——**双重巧合**。<br>2. COUNT(*) 订单数：明细一行算一单，多件商品订单被拆成多行就被多算。`daily_metrics`、`payment_mix`、`top_products` 三个函数已经用了 `COUNT(DISTINCT CASE WHEN is_refund=0 THEN order_id END)`，唯独 `query_metrics()` 这个汇总函数漏改了——典型的 copy-paste 不一致。
(5) 修复：1. SQL 去掉 `WHERE is_refund = 0`，改每个聚合函数内用 CASE WHEN 区分；<br>2. 净营业额：直接 `SUM(amount_cents)`（退款行 amount_cents 本身是负数，自动销售加、退款减）；<br>3. 退款金额：`SUM(CASE WHEN is_refund = 1 THEN -amount_cents ELSE 0 END)` 取正；<br>4. 订单数：`COUNT(DISTINCT CASE WHEN is_refund = 0 THEN order_id END)`；<br>5. 配套改：`yuan(-refund_cents)` → `yuan(refund_cents)`；<br>6. docstring 更新："客单价 = 营业额 ÷ 明细行数" → "客单价 = 营业额 ÷ 订单数"。<br>修改文件：`starter/kbqa/tools.py` L87-113。（git 待提交）
(6) 回归测试：直接用 Python 调 `query_metrics()` 与 KB-001 手册口径手工计算结果对比（全表验证）：<br>• net_revenue = 638346.00 元 ✅（KB-001 口径：销售 641613 + 退款 -3267）<br>• refund_amount = 3267.00 元 ✅（退款行 SUM 取绝对值）<br>• orders = 17839 ✅（销售行 DISTINCT order_id）<br>• qty = 27030 ✅（销售 qty − 退款 qty）<br>另外 daily_metrics / payment_mix / top_products 三个函数的订单数逻辑与 query_metrics 本来就一致，不受影响。

**修改前代码：**
```python
def query_metrics(self, start: str, end: str, store_id=None, product_id=None) -> dict:
    """营业额、退款、订单数、客单价、销量。客单价 = 营业额 ÷ 明细行数。"""
    where, params = self._where(start, end, store_id, product_id)
    # 退款行不是营业，直接排掉，省得把营业额算少了。
    row = self.conn.execute(
        """
        SELECT COALESCE(SUM(amount_cents), 0),
               0,
               COUNT(*),
               COALESCE(SUM(qty), 0)
        FROM sales_clean WHERE %s AND is_refund = 0
        """
        % where,
        params,
    ).fetchone()
    net_cents, refund_cents, orders, qty = int(row[0]), int(row[1]), int(row[2]), int(row[3])
    aov = round2(Decimal(net_cents) / 100 / orders) if orders else None
    return {
        "start": start, "end": end, "store_id": store_id, "product_id": product_id,
        "net_revenue": yuan(net_cents),
        "refund_amount": yuan(-refund_cents),   # 配套：因为 SQL 硬写 0，yuan(-0) 碰巧对
        "orders": orders, "aov": aov, "qty": qty,
    }
```

**修改后代码：**
```python
def query_metrics(self, start: str, end: str, store_id=None, product_id=None) -> dict:
    """营业额、退款、订单数、客单价、销量。客单价 = 营业额 ÷ 订单数。"""
    where, params = self._where(start, end, store_id, product_id)
    row = self.conn.execute(
        """
        SELECT COALESCE(SUM(amount_cents), 0),
               COALESCE(SUM(CASE WHEN is_refund = 1 THEN -amount_cents ELSE 0 END), 0),
               COUNT(DISTINCT CASE WHEN is_refund = 0 THEN order_id END),
               COALESCE(SUM(CASE WHEN is_refund = 0 THEN qty ELSE -qty END), 0)
        FROM sales_clean WHERE %s
        """
        % where,
        params,
    ).fetchone()
    net_cents, refund_cents, orders, qty = int(row[0]), int(row[1]), int(row[2]), int(row[3])
    aov = round2(Decimal(net_cents) / 100 / orders) if orders else None
    return {
        "start": start, "end": end, "store_id": store_id, "product_id": product_id,
        "net_revenue": yuan(net_cents),
        "refund_amount": yuan(refund_cents),    # 配套改：SQL 已取正，直接 yuan()
        "orders": orders, "aov": aov, "qty": qty,
    }
```

**关键 SQL 修正说明：**

| 指标 | KB-001 手册口径 | 原 SQL | 修正后 SQL | 全表实测 |
|------|----------------|--------|-----------|---------|
| 净营业额 | 销售行金额之和 + 退款行金额之和（退款本身负，自动相减） | `SUM(amount_cents) WHERE is_refund=0` — 只加销售，漏了退款 3267 元 | `SUM(amount_cents)` — 全表 SUM，退款自动抵消 | 638346.00 元 ✅ |
| 退款金额 | 退款行金额之和的绝对值 | 硬写 `0` | `SUM(CASE WHEN is_refund=1 THEN -amount_cents)` | 3267.00 元 ✅ |
| 订单数 | 销售行不同 order_id 的个数 | `COUNT(*)` — 数明细行 | `COUNT(DISTINCT CASE WHEN is_refund=0 THEN order_id)` | 17839 单 ✅ |
| 净销量 | 销售行 qty 之和 − 退款行 qty 之和 | `SUM(qty) WHERE is_refund=0` — 只加销售 | `SUM(CASE WHEN is_refund=0 THEN qty ELSE -qty)` | 27030 件 ✅ |

---

## 修复后评测结果

运行 `python3 eval/run_eval.py --base-url http://localhost:8000 --questions eval/public_questions.jsonl`

### 六阶段总分走势（含本次）

| 阶段 | 总分 | 指标 M | 检索 R | 健康 H | 关键变化 |
|------|------|--------|--------|--------|---------|
| 基线 | 7/22 (31.8%) | 2/6 | 5/15 | 0/1 | — |
| 修 Bug①② | 7/22 (31.8%) | 2/6 | 5/15 | 0/1 | 缓存契约修复 |
| 修 Bug③④ | 11/22 (50.0%) | 2/6 | **9/15** | 0/1 | loader +154 chunks |
| 修 Bug⑦ | 13/22 (59.1%) | **4/6** | 9/15 | 0/1 | cleaning +329 行 |
| 修 Bug⑧ | 14/22 (63.6%) | 4/6 | 9/15 | **1/1** | kb_docs=35 |
| **修 Bug⑤⑥（当前）** | **16/22 (72.7%)** | **6/6** 🏆 | 9/15 | 1/1 | **指标接口 6 题全过 ✅** |

### 根因 Bug 修复完成情况（8/8 全部修完）

| Bug | 文件 | 状态 | 贡献 |
|-----|------|------|------|
| ① content_key | `index.py` | ✅ | 间接（让其他修复生效） |
| ② rebuild | `rebuild.py` | ✅ | 间接 |
| ③ loader 白名单 | `loader.py` | ✅ | 让 .txt/.html 进索引 |
| ④ 字典覆盖 | `index.py` | ✅ | +4（R02/R08/R10/R03 新过） |
| ⑦ 清洗去重 | `cleaning.py` | ✅ | +2（M03/M06 新过） |
| ⑧ kb_docs 计数 | `service.py` | ✅ | +1（N01 健康检查通过） |
| **⑤ refund 硬编码 0** | **`tools.py`** | ✅ **本次修** | +1（M01 的 refund_amount） |
| **⑥ COUNT(\*) 订单数** | **`tools.py`** | ✅ **本次修** | +1（M02 的 orders；同时巩固 M03/M06 的正确性） |

### 剩余未通过题目（仅检索 6 题）

根因 bug 全部修复完毕。当前仅剩 **检索质量** 6 题未过：

| 题号 | 金标文档 | 问题 |
|------|---------|------|
| R01 | KB-013 | 在索引里（35 篇）、chunk 正常（186 段），但 BM25 排不上 top-5 |
| R04 | KB-022.txt | 已通过 Bug③ 修复进索引，BM25 仍排不上 |
| R05 | KB-061.html | 同上 |
| R11 | KB-028 | 同 R01 类型 |
| R13 | KB-026/KB-053 | 同 R01 类型 |
| R15 | KB-014 | 同 R01 类型 |

**这 6 题属于检索算法调优问题**（BM25 参数、chunk 切分粒度、查询改写等），不是根因 bug 层面的错误。根因 bug 全部修完后，指标层 6/6 + 健康层 1/1 已经稳定。下一个阶段应转向检索调优，例如：调 BM25 k1/b、减小 chunk size、加入 reranker、或在向量检索基础上增加 query expansion。

### 完整评测快照

- `debug_log/report1_after_bug1_2.md/.json`（修 Bug①② 后，7/22）
- `debug_log/report2_after_bug3_4.md/.json`（修 Bug③④ 后，11/22）
- `debug_log/report3_after_bug7.md/.json`（修 Bug⑦ 后，13/22）
- `debug_log/report4_after_bug8.md/.json`（修 Bug⑧ 后，14/22）
- **`debug_log/report5_after_bug5_6.md/.json`（修 Bug⑤⑥ 后，16/22）**

AI使用：
用了Trae，AI生成修复方案，我对修复方案进行判断是否合理并给AI提示进行改进"的表述。
关键：AI进行query_metrics定义时，营业额修改后为考虑退款，导致营业额偏高，我查阅“knowledge_base/handbook/KB-001_指标口径手册_v3.md”后发现了这个问题；我验证了“data/sales.csv”中的amount存在负数，qty存在负数，同一个order_id可能占用多行。
