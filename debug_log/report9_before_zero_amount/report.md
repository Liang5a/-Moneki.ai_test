# 评测报告

- 服务地址：`http://127.0.0.1:8014`
- 题库：`/home/rosnoetic/moneki_test/version 1/第二轮修复代码方案/fixtures/questions_zero.jsonl`
- 生成时间：2026-12-11 01:26:53
- 知识库：载入 35 份文档（用于 quote 逐字校验）

## 总分

**3.00 / 3.00（100.0%）**，3 题全绿 / 共 3 题。

每题耗时：中位数 0.00 秒，最大 0.00 秒，合计 0.0 秒。

## 分类别

| 类别 | 得分 | 满分 | 比例 | 全绿题数 |
|---|---|---|---|---|
| 指标接口（`metrics`） | 2.00 | 2.00 | 100.0% | 2 / 2 |
| 健康检查（`health`） | 1.00 | 1.00 | 100.0% | 1 / 1 |

## `/api/health` 快照

```json
{
  "status": "ok",
  "llm_mode": "mock",
  "kb_docs": 35,
  "kb_chunks": 186,
  "valid_sales_rows": 2,
  "today": "2026-09-01",
  "data_period": {
    "start": "2026-07-02",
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
      "7_zero_amount": 3,
      "note_unparseable_amount": 0
    },
    "kept_rows": 2,
    "kept_sales_rows": 1,
    "kept_refund_rows": 1
  },
  "index_key": "b2a54dd17a20",
  "kb_warnings": [
    "跳过没有 KB 编号的文件：README.md"
  ]
}
```

## 没通过的题（0 道）

没有。

## 全部题目

| 题号 | 类别 | 得分 | 满分 | 耗时（秒） |
|---|---|---|---|---|
| N2-ZERO | health | 1.00 | 1.00 | 0.00 |
| M2-ZERO-SUM | metrics | 1.00 | 1.00 | 0.00 |
| M2-ZERO-DAY | metrics | 1.00 | 1.00 | 0.00 |
