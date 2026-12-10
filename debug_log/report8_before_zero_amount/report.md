# 评测报告

- 服务地址：`http://127.0.0.1:8011`
- 题库：`/home/rosnoetic/moneki_test/version 1/第二轮修复代码方案/fixtures/questions_zero.jsonl`
- 生成时间：2026-12-11 00:21:37
- 知识库：载入 35 份文档（用于 quote 逐字校验）

## 总分

**0.00 / 3.00（0.0%）**，0 题全绿 / 共 3 题。

每题耗时：中位数 0.00 秒，最大 0.00 秒，合计 0.0 秒。

## 分类别

| 类别 | 得分 | 满分 | 比例 | 全绿题数 |
|---|---|---|---|---|
| 指标接口（`metrics`） | 0.00 | 2.00 | 0.0% | 0 / 2 |
| 健康检查（`health`） | 0.00 | 1.00 | 0.0% | 0 / 1 |

## `/api/health` 快照

```json
{
  "status": "ok",
  "llm_mode": "mock",
  "kb_docs": 35,
  "kb_chunks": 186,
  "valid_sales_rows": 5,
  "today": "2026-09-01",
  "data_period": {
    "start": "2026-07-01",
    "end": "2026-07-03"
  },
  "cleaning_report": {
    "raw_rows": 5,
    "removed": {
      "1_unparseable_date": 0,
      "2_empty_amount": 0,
      "3_qty_le_zero": 0,
      "4_store_not_in_stores": 0,
      "5_product_not_in_products": 0,
      "6_duplicate_row": 0,
      "note_unparseable_amount": 0
    },
    "kept_rows": 5,
    "kept_sales_rows": 4,
    "kept_refund_rows": 1
  },
  "index_key": "b2a54dd17a20",
  "kb_warnings": [
    "跳过没有 KB 编号的文件：README.md"
  ]
}
```

## 没通过的题（3 道）

### N2-ZERO（health，0.00 / 1.00 分）

- 第 1 轮（未通过）：GET /api/health
  - 回答：{"status": "ok", "llm_mode": "mock", "kb_docs": 35, "kb_chunks": 186, "valid_sales_rows": 5, "today": "2026-09-01", "data_period": {"start": "2026-07-01", "end": "2026-07-03"}, "cleaning_report": {"raw_rows": 5, "removed": {"1_unparseable_date": 0, "2_empty_amount": 0, "3_qty_le_zero": 0, "4_store_n…
  - ❌ `expect.valid_sales_rows`：valid_sales_rows 差了 3.00（容差 0.0）
    - 期望：2
    - 实际：5

### M2-ZERO-SUM（metrics，0.00 / 1.00 分）

- 第 1 轮（未通过）：GET /api/metrics/summary
  - 回答：{"start": "2026-07-01", "end": "2026-07-01", "store_id": null, "product_id": null, "net_revenue": 0.0, "refund_amount": 0.0, "orders": 3, "aov": 0.0, "qty": 6}
  - ❌ `expect.aov`：aov 应为 null
    - 期望：null
    - 实际：0.0
  - ❌ `expect.orders`：orders 差了 3.00（容差 0.0）
    - 期望：0
    - 实际：3
  - ❌ `expect.qty`：qty 差了 6.00（容差 0.0）
    - 期望：0
    - 实际：6

### M2-ZERO-DAY（metrics，0.00 / 1.00 分）

- 第 1 轮（未通过）：GET /api/metrics/daily
  - 回答：{"days": [{"date": "2026-07-01", "net_revenue": 0.0, "orders": 3, "aov": 0.0}, {"date": "2026-07-02", "net_revenue": 38.0, "orders": 1, "aov": 38.0}, {"date": "2026-07-03", "net_revenue": -38.0, "orders": 0, "aov": null}]}
  - ❌ `expect_days`：2026-07-01：aov 应为 null（期望 None，实际 0.0）
    - 期望：3 天逐日核对
    - 实际：2026-07-01：aov 应为 null（期望 None，实际 0.0）；2026-07-01：orders 差了 3.00（容差 0.0）（期望 0，实际 3）

## 全部题目

| 题号 | 类别 | 得分 | 满分 | 耗时（秒） |
|---|---|---|---|---|
| N2-ZERO | health | 0.00 | 1.00 | 0.00 |
| M2-ZERO-SUM | metrics | 0.00 | 1.00 | 0.00 |
| M2-ZERO-DAY | metrics | 0.00 | 1.00 | 0.00 |
