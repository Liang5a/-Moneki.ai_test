# 评测报告

- 服务地址：`http://127.0.0.1:8012`
- 题库：`/home/rosnoetic/moneki_test/version 1/第二轮修复代码方案/fixtures/questions_docid.jsonl`
- 生成时间：2026-12-11 00:21:40
- 知识库：载入 37 份文档（用于 quote 逐字校验）

## 总分

**0.00 / 2.00（0.0%）**，0 题全绿 / 共 2 题。

每题耗时：中位数 0.01 秒，最大 0.01 秒，合计 0.0 秒。

## 分类别

| 类别 | 得分 | 满分 | 比例 | 全绿题数 |
|---|---|---|---|---|
| 检索质量（`retrieval`） | 0.00 | 1.00 | 0.0% | 0 / 1 |
| 健康检查（`health`） | 0.00 | 1.00 | 0.0% | 0 / 1 |

## `/api/health` 快照

```json
{
  "status": "ok",
  "llm_mode": "mock",
  "kb_docs": 36,
  "kb_chunks": 188,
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
      "note_unparseable_amount": 0
    },
    "kept_rows": 18168,
    "kept_sales_rows": 18086,
    "kept_refund_rows": 82
  },
  "index_key": "377ce9901885",
  "kb_warnings": [
    "跳过没有 KB 编号的文件：README.md",
    "doc_id 重复：KB-047 同时出现在 KB-047_real_notice.md 与 KB-074_supplier_notice.md"
  ]
}
```

## 没通过的题（2 道）

### R2-DOCID（retrieval，0.00 / 1.00 分）

- 第 1 轮（未通过）：HU-8842 冷库故障赔偿
  - 回答：["KB-022", "KB-027", "KB-027", "KB-027", "KB-029"]
  - ❌ `gold_all`：top-5 里缺少 KB-074
    - 期望：["KB-074"]
    - 实际：["KB-022", "KB-027", "KB-027", "KB-027", "KB-029"]

### N2-KBDOCS（health，0.00 / 1.00 分）

- 第 1 轮（未通过）：GET /api/health
  - 回答：{"status": "ok", "llm_mode": "mock", "kb_docs": 36, "kb_chunks": 188, "valid_sales_rows": 18168, "today": "2026-09-01", "data_period": {"start": "2026-05-01", "end": "2026-08-31"}, "cleaning_report": {"raw_rows": 18506, "removed": {"1_unparseable_date": 8, "2_empty_amount": 150, "3_qty_le_zero": 30,…
  - ❌ `expect.kb_docs`：kb_docs 差了 -1.00（容差 0.0）
    - 期望：37
    - 实际：36

## 全部题目

| 题号 | 类别 | 得分 | 满分 | 耗时（秒） |
|---|---|---|---|---|
| R2-DOCID | retrieval | 0.00 | 1.00 | 0.01 |
| N2-KBDOCS | health | 0.00 | 1.00 | 0.00 |
