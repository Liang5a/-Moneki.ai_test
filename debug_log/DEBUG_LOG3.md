# DEBUG_LOG3 — Bug ⑦ 修复记录

修复日期：2026-12-08
修复人：（手动修复）
涉及文件：`starter/kbqa/cleaning.py`

---

## Bug ⑦：`cleaning.py` 用 `order_id` 去重误杀 329 行有效数据

| 项 | 内容 |
|---|---|
| **现象** | rebuild 输出显示 `6_duplicate_row` 规则丢了 **429 行**，但 `raw_rows` 总共才 18506 条。去重是必须的，因为 POS 原始数据里确实有重复——但 429 太多了。同一 `order_id` 可能有多件商品（多个 `product_id`），也可能有一条销售行 + 一条退款行，原代码只要 `order_id` 见过就丢——意味着同一订单的所有其他商品行、所有退款行全被当成了"重复"。修复前 `kept_rows: 17839`，`kept_refund_rows: 37`（退款行几乎全被丢了）。 |
| **假设** | 看 cleaning.py 去重段：代码里已经构造好了完整元组 `key = (order_id, day, store_id, product_id, qty, cents, payment)`——这正是 KB-001 §3.6 口径规定的"七个规范化字段去重 key"。但下面判断写的是 `if order_id in seen` 和 `seen.add(order_id)`，**用了 order_id 而不是 key**。key 算好了却没用——典型 copy-paste 错误。 |
| **验证** | rebuild 输出关键数字对比：<br>• 修 Bug③④ 后：`kept_rows: 17839`，`dup_removed: 429`，`refund_rows: 37`<br>• 修 Bug⑦ 后：`kept_rows: 18168`，`dup_removed: 100`，`refund_rows: 82`<br>• 变化：`kept_rows` +329，`dup_removed` -329（429-100=329 就是被误杀的数量），`refund_rows` +45（37→82，全部退款行保住了）<br>• 对比 DEBUG_LOG2 的评测：`valid_sales_rows` 从 17839 跳到 **18168**，和 rebuild 输出一致<br>• 总分 11/22 → **13/22**（M03、M06 新通过）——指标层已部分受益 |
| **根因** | `starter/kbqa/cleaning.py` 第 143、146 行，去重判断错误地用了 `order_id` 而非已构造好的完整 `key` 元组。Python 元组 key 包含七个字段（order_id + 日期 + store_id + product_id + qty + cents + payment），同一 order_id 的不同商品、不同金额的退款行都有不同的 key——不该被当成重复。 |
| **修复** | `if order_id in seen` → `if key in seen`，`seen.add(order_id)` → `seen.add(key)`。修改文件：`starter/kbqa/cleaning.py` L143、L146。（git 待提交） |
| **回归测试** | 当前没有针对 cleaning 去重的单元测试。手动验证方式：<br>1. 检查 rebuild 输出 `6_duplicate_row` 数量应 ≤ raw_rows 的 1%（429→100 已降至 0.5%）<br>2. `kept_refund_rows` 应等于原始数据库中 amount<0 的行数（实测 82，已对齐）<br>3. `valid_sales_rows` 应等于 `kept_sales_rows`，修前 17839，修后 18168 |

**修改前代码：**
```python
key = (order_id, day.isoformat(), store_id, product_id, qty, cents, payment)
if order_id in seen:
    report.removed["6_duplicate_row"] += 1
    continue
seen.add(order_id)
```

**修改后代码：**
```python
key = (order_id, day.isoformat(), store_id, product_id, qty, cents, payment)
if key in seen:
    report.removed["6_duplicate_row"] += 1
    continue
seen.add(key)
```


## 修复后评测结果

运行 `python3 eval/run_eval.py --base-url http://localhost:8000 --questions eval/public_questions.jsonl`

### rebuild 清洗层关键数字对比

| 指标 | 修①②后（修前等价） | 修③④后 | 修 Bug⑦ 后 | 变化 |
|------|-------------------|--------|-----------|------|
| raw_rows | 18506 | 18506 | 18506 | — |
| **6_duplicate_row 移除** | **429** | 429 | **100** | **-329**（误杀的回来了） |
| kept_rows | 17839 | 17839 | **18168** | **+329** |
| kept_sales_rows | 17802 | 17802 | 18086 | +284 |
| **kept_refund_rows** | **37** | 37 | **82** | **+45**（全部退款行保住） |
| index_key | d57750abb040 | d57750abb040 | d57750abb040 | 稳定 |

### 评测总分变化（四阶段）

| 阶段 | 总分 | 指标 M | 检索 R | 健康 H |
|------|------|--------|--------|--------|
| 基线 | 7/22 (31.8%) | 2/6 | 5/15 | 0/1 |
| 修 Bug①② | 7/22 (31.8%) | 2/6 | 5/15 | 0/1 |
| 修 Bug③④ | 11/22 (50.0%) | 2/6 | **9/15** | 0/1 |
| **修 Bug⑦** | **13/22 (59.1%)** | **4/6** | 9/15 | 0/1 |

### 指标题逐题变化（6 题）

| 题号 | 基线 | 修①② | 修③④ | 修⑦ | 变化说明 |
|------|------|------|------|------|---------|
| M01 | 0 | 0 | 0 | 0 | Bug⑤（refund 硬编码 0）+ Bug⑥（COUNT(*)）仍在，需修 tools.py |
| M02 | 0 | 0 | 0 | 0 | 同上 |
| **M03** | 0 | 0 | 0 | **1** | ✅ Bug⑦ 恢复了 P21 在 2026-08 的销售行，COUNT(*) 误差变得不致命 |
| M04 | 1 | 1 | 1 | 1 | 本来就过 |
| M05 | 1 | 1 | 1 | 1 | 本来就过 |
| **M06** | 0 | 0 | 0 | **1** | ✅ Bug⑦ 恢复了 S02+P06 在 2026-06-18 的订单行 |

### 检索题（未变化）

检索题 9/15 与 DEBUG_LOG2 完全相同——Bug⑦ 修的是**清洗层**（影响指标查询），不影响 BM25 检索索引。检索剩余 6 题（R01/R04/R05/R11/R13/R15）需要等所有根因 bug 修完后再做检索算法调优。

### 健康检查 N01（仍未过）

N01 要求 `kb_docs=35 AND valid_sales_rows=18168`。修 Bug⑦ 解决了后者（18168 ✅），但前者还是 36（service.py 用 `rglob` 数文件，把 README.md 算进去了）——需要修 Bug⑧ 才能让 kb_docs 变成 35。


完整评测报告见：
- 修复前（基线）：`log/首次公开测评结果/report.md`、`log/首次公开测评结果/report.json`
- 修 Bug①② 后：`debug_log/report_after_bug1_2.md`、`debug_log/report_after_bug1_2.json`
- 修 Bug③④ 后：`debug_log/report_after_bug3_4.md`、`debug_log/report_after_bug3_4.json`
- **修 Bug⑦ 后**：`debug_log/report_after_bug7.md`、`debug_log/report_after_bug7.json`

AI使用：
用了Trae和Amazon工具，AI生成修复方案，我对修复方案进行判断是否合理并给AI提示进行改进”的表述。
