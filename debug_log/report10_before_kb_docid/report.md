# 评测报告

- 服务地址：`http://127.0.0.1:8016`
- 题库：`/home/rosnoetic/moneki_test/version 1/第二轮修复代码方案/fixtures/questions_docid.jsonl`
- 生成时间：2026-12-11 01:49:00
- 知识库：载入 37 份文档（用于 quote 逐字校验）

## 总分

**2.00 / 2.00（100.0%）**，2 题全绿 / 共 2 题。

每题耗时：中位数 0.01 秒，最大 0.01 秒，合计 0.0 秒。

## 分类别

| 类别 | 得分 | 满分 | 比例 | 全绿题数 |
|---|---|---|---|---|
| 检索质量（`retrieval`） | 1.00 | 1.00 | 100.0% | 1 / 1 |
| 健康检查（`health`） | 1.00 | 1.00 | 100.0% | 1 / 1 |

## `/api/health` 快照

```json
{
  "status": "ok",
  "llm_mode": "mock",
  "kb_docs": 37,
  "kb_chunks": 190,
  "valid_sales_rows": 18168,
  "today": "2026-09-01",
  "data_period": {
    "start": "2026-05-01",
    "end": "2026-08-31"
  },
  "cleaning_report": {
    "raw_rows": 18506,
    "removed": {
      "1_unparseable_date": 8,
      "2_empty_amount": 150,
      "3_qty_le_zero": 30,
      "4_store_not_in_stores": 10,
      "5_product_not_in_products": 40,
      "6_duplicate_row": 100,
      "7_zero_amount": 0,
      "note_unparseable_amount": 0
    },
    "kept_rows": 18168,
    "kept_sales_rows": 18086,
    "kept_refund_rows": 82
  },
  "index_key": "df9f807af105",
  "kb_warnings": [
    "跳过没有 KB 编号的文件：README.md",
    "文件名编号 KB-074 与 YAML doc_id KB-047 不一致，以文件名为准"
  ]
}
```

## 没通过的题（0 道）

没有。

## 全部题目

| 题号 | 类别 | 得分 | 满分 | 耗时（秒） |
|---|---|---|---|---|
| R2-DOCID | retrieval | 1.00 | 1.00 | 0.01 |
| N2-KBDOCS | health | 1.00 | 1.00 | 0.01 |
