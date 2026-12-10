修复日期：2026-12-11
涉及文件：`starter/kbqa/cleaning.py`（A-1 修改）、`debug_log/report9_before_zero_amount/`（新增复测报告）、`第二轮修复代码方案/fixtures/.run_logs/`（一次性运行脚本与日志）
方案来源：`第二轮修复代码方案/第二轮代码修复方案一(融合后).txt` 的 A-1（必做主修复）
对比基准：`debug_log/report8_before_zero_amount/report.md`（0.00/3.00 红基线）、真实环境 `valid_sales_rows=18168`
DEBUG_LOG9 — A-1 零金额明细修复 + rebuild + 零金额题库复测
---

## 一、任务与结论

本轮只落地方案一（融合后）的 A-1，并按 A-1 的验收要求做了三件事：

1. `cleaning.py` 新增 `7_zero_amount`，把 `amount == 0` 的明细按 KB-001 §4 剔除；
2. 真实环境 `make rebuild`（clean.db 与索引一起重建）；
3. 用 `fixtures/questions_zero.jsonl` 复测（mock 模式、端口 8014），报告写入
   `debug_log/report9_before_zero_amount/`。

结论：

- 零金额题库 **3/3 全绿**（修复前 `report8_before_zero_amount` 为 0/3）；
- `valid_sales_rows=2`；07-01 的 orders/qty=0、aov=null；07-02 / 07-03 与修复前一致；
- 真实数据 rebuild 后六类剔除数字不变、`7_zero_amount=0`、`kept_rows=18168`，
  公开 22 题 **22/22** 无回归；
- B / C / D 本轮未动。

命名说明：按任务要求，报告目录叫 `report9_before_zero_amount`；它是 **A-1 修复后的复测结果**，
`report8_before_zero_amount` 才是修复前的红色基线，两者不要混淆。

---

## 二、代码修改（A-1）

文件：`starter/kbqa/cleaning.py`，共 +7 / -1 行。

**位置 1：`REMOVAL_REASONS`（约 L22-L30）**

修改前：

```python
REMOVAL_REASONS = (
    "1_unparseable_date",
    "2_empty_amount",
    "3_qty_le_zero",
    "4_store_not_in_stores",
    "5_product_not_in_products",
    "6_duplicate_row",
)
```

修改后：

```python
REMOVAL_REASONS = (
    "1_unparseable_date",
    "2_empty_amount",
    "3_qty_le_zero",
    "4_store_not_in_stores",
    "5_product_not_in_products",
    "6_duplicate_row",
    "7_zero_amount",
)
```

新键必须先入元组：`CleaningReport.removed` 以 `REMOVAL_REASONS` 初始化，否则
`report.removed["7_zero_amount"] += 1` 会 `KeyError`。

**位置 2：`clean_rows()`（约 L137-L145），插在商品外键校验之后、去重之前**

修改前：

```python
        product_id = normalise_id(row["product_id"])
        if product_id not in product_ids:
            report.removed["5_product_not_in_products"] += 1
            continue
        order_id = (row["order_id"] or "").strip()
```

修改后：

```python
        product_id = normalise_id(row["product_id"])
        if product_id not in product_ids:
            report.removed["5_product_not_in_products"] += 1
            continue
        # KB-001 §4：销售行 amount>0、退款行 amount<0；amount==0 两者都不是。
        # parse_amount 的 "0"/"0.00"/"¥0.00" -> (0, "ok") 是合法解析结果，不能记进 2_empty_amount。
        if cents == 0:
            report.removed["7_zero_amount"] += 1
            continue
        order_id = (row["order_id"] or "").strip()
```

**位置 3：`clean_rows()` docstring（可选文案，已一并更新）**

```python
# 修改前
"""KB-001 §3：按顺序剔除，最后按七个规范化字段去重。"""
# 修改后
"""KB-001 §3/§4：按顺序剔除，最后按七个规范化字段去重；amount==0 不计销售/退款行。"""
```

顺序与语义（与方案 A-1 的要点一致）：

- 放在外键校验之后：一行既 `qty<=0` 又金额为 0 时，仍记 `3_qty_le_zero`，既有台账数字不变；
- 放在去重之前：零金额行不会被 `seen` 吞掉，也不会先被记成 `6_duplicate_row`；
- `kept.append(key + (1 if cents < 0 else 0,))` 不用改：留下的行要么 `cents>0`（销售）、
  要么 `cents<0`（退款）；
- `parse_amount` 的 `ok/empty/bad` 三态未改：0 是合法金额，不能算 `2_empty_amount`；
- 未做 A-2（方案默认不做）：clean.db 已 rebuild，不存在历史零金额残留，
  不需要在 `tools.py` 的各查询上加 `amount_cents <> 0` 防御。

---

## 三、rebuild 记录

命令（仓库内）：

```bash
cd starter && make rebuild
```

真实环境输出摘要：

- 数据目录 `data/`，知识库目录 `knowledge_base/`；
- `raw_rows=18506`；`removed` 前六类 = `8 / 150 / 30 / 10 / 40 / 100`；`7_zero_amount=0`；`note_unparseable_amount=0`；
- `kept_rows=18168`（销售 18086 / 退款 82）；
- 索引：35 篇文档 / 186 个片段 / 缓存键 `b2a54dd17a20`。

说明：

- `clean.db` 是缓存产物，A-1 改的是导入逻辑，不 rebuild 不会生效；
- 本轮开始时 `starter/.cache/index.json` 不存在（工作区状态有变化），rebuild 重新生成；
  真实索引 md5 为 `b556366a3a570e047291ede0a9806b37`；
- 真实数据里没有 `amount==0` 的行，所以 `7_zero_amount=0` 是预期结果，不代表分支没生效——
  fixture 的 rebuild 输出（下一节）证明该分支确实被触发。

---

## 四、零金额题库复测

**fixture 重建**（`DATA_DIR=fixtures/zero_amount`、`VAR_DIR=fixtures/zero_amount/var`、
`KB_DIR=knowledge_base`）：

```
raw_rows=5；removed.7_zero_amount=3；kept_rows=2（销售 1 / 退款 1）
```

**服务**：端口 8014，mock 模式。`/api/health` 关键字段：

| 字段 | 值 |
|---|---|
| `valid_sales_rows` | 2 |
| `data_period` | 2026-07-02 ~ 2026-07-03 |
| `cleaning_report.removed.7_zero_amount` | 3 |
| `kept_rows / kept_sales_rows / kept_refund_rows` | 2 / 1 / 1 |

**逐题结果**（总分 3.00 / 3.00）：

| 题号 | 类别 | 得分 | 实际返回 |
|---|---|---|---|
| N2-ZERO | health | 1.00 | `valid_sales_rows=2` |
| M2-ZERO-SUM | metrics | 1.00 | 07-01：`net=0 / refund=0 / orders=0 / qty=0 / aov=null` |
| M2-ZERO-DAY | metrics | 1.00 | 07-01 `0/0/null`；07-02 `38/1/38`；07-03 `-38/0/null` |

**报告与脚本**：

- `debug_log/report9_before_zero_amount/report.json`、`report.md`，另存 `health.json` 快照；
- 运行脚本：`第二轮修复代码方案/fixtures/.run_logs/run_zero_log9.sh`。
  它与 `run_before_eval.sh` 的 zero_amount 分支等价，只把报告目录改为 `report9`；
  **没有修改** `run_before_eval.sh`，避免覆盖 `report8_before_*` 红色基线。

---

## 五、与 before 基线逐项对照

| 检查点 | report8_before（修复前） | report9（A-1 修复后） |
|---|---|---|
| `health.valid_sales_rows` | 5 | **2** |
| `health.data_period` | 2026-07-01 ~ 07-03 | **2026-07-02 ~ 07-03** |
| `cleaning_report.removed` | 无 `7_zero_amount` 键 | **`7_zero_amount=3`** |
| `kept_rows`（销售/退款） | 5（4/1） | **2（1/1）** |
| 07-01 summary | `orders=3, qty=6, aov=0.0` | **`orders=0, qty=0, aov=null`** |
| 07-01 daily | `orders=3, aov=0.0` | **`orders=0, aov=null`** |
| 07-02 daily | `38 / 1 / 38` | `38 / 1 / 38`（不变） |
| 07-03 daily | `-38 / 0 / null` | `-38 / 0 / null`（不变） |
| 总分 | 0.00 / 3.00 | **3.00 / 3.00** |

07-02、07-03 两天的销售/退款数字完全不变，说明只剔除了零金额行，
没有误删正常销售与退款行。

---

## 六、真实数据不回归核对

- 六类剔除数字与修复前完全一致（`8 / 150 / 30 / 10 / 40 / 100`），`kept_rows=18168`；
- `7_zero_amount=0`：`data/pos.db` 没有 `amount==0` 的行，A-1 分支不触发，指标口径不变；
- 公开题回归：`eval/run_eval.py --questions eval/public_questions.jsonl` **22/22**，
  日志在 `第二轮修复代码方案/fixtures/.run_logs/public_after_log9/`；
  其 health 快照为 `valid_sales_rows=18168`、`data_period=2026-05-01 ~ 2026-08-31`、
  `index_key=b2a54dd17a20`；
- 索引缓存：fixture 跑前备份、跑后恢复；恢复后 md5 与真实 rebuild 产物一致
  （`b556366a3a570e047291ede0a9806b37`），真实知识库的索引未被 fixture 污染。

---

## 七、改动清单与未动目录

- 修改：`starter/kbqa/cleaning.py`（仅 A-1，+7 / -1）；
- 新增：`debug_log/report9_before_zero_amount/`（`report.json`、`report.md`、`health.json`）、
  `第二轮修复代码方案/fixtures/.run_logs/run_zero_log9.sh` 与 `public_after_log9.sh` 及其日志；
- 未修改：`eval/`、`data/`、`knowledge_base/`；`kbqa` 其余模块
  （`loader.py`、`service.py`、`answerer.py`、`docfacts.py`、`tools.py`）均未动，B/C/D 留待后续；
- 清理：`fixtures/zero_amount/var/` 已删除（可由 rebuild 重新生成）；`starter/` 下无 `jieba.cache` 残留。

---

## 八、AI 用法

**用到的工具/手段**：
CodeBuddy、Qoder CN

**关键**：
1. 审核AI生成的修改方案，审核无误后允许AI修改；
2. 开始时 `.cache/index.json` 不存在，先跑真实 rebuild 生成并备份，再跑 fixture；
   运行脚本用 `trap` 在退出时恢复索引；

每一步完成后都需要 `make rebuild` 再复跑对应题库；复跑前把输出目录从 `report8_before_*`
改成新的 after 目录（或另存脚本），避免覆盖红色基线。
