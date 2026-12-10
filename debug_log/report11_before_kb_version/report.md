# 评测报告

- 服务地址：`http://127.0.0.1:8018`
- 题库：`/home/rosnoetic/moneki_test/version 1/第二轮修复代码方案/fixtures/questions_version_1.jsonl`
- 生成时间：2026-12-11 02:00:20
- 知识库：载入 36 份文档（用于 quote 逐字校验）

## 总分

**5.00 / 6.00（83.3%）**，5 题全绿 / 共 6 题。

每题耗时：中位数 0.02 秒，最大 0.04 秒，合计 0.1 秒。

## 分类别

| 类别 | 得分 | 满分 | 比例 | 全绿题数 |
|---|---|---|---|---|
| 检索质量（`retrieval`） | 4.00 | 4.00 | 100.0% | 4 / 4 |
| 版本与时效（`version`） | 1.00 | 2.00 | 50.0% | 1 / 2 |

## `/api/health` 快照

```json
{
  "status": "ok",
  "llm_mode": "mock",
  "kb_docs": 36,
  "kb_chunks": 192,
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
  "index_key": "0a76d2b3a925",
  "kb_warnings": [
    "跳过没有 KB 编号的文件：README.md"
  ]
}
```

## 没通过的题（1 道）

### C2-V-JUN（version，0.00 / 1.00 分）

- 第 1 轮（未通过）：2026年6月的时候充500送多少
  - 回答：KB-023《2026 年 618 活动方案》（2026-06-18 起生效）：**2026 年 6 月 18 日当天，仅限 Makai Poke（S02，上海·静安）一家门店**，营业时间内有效，不延长、不顺延，其余四家门店照常营业、不参与。 KB-010《会员储值政策 v1》（2026-01-01 起生效，已废止，已由 KB-011 取代）：1. 单笔充值满 500 元，赠送 50 元。 两份文档口径不一致时，以生效日期更新的 KB-023 为准。
  - ❌ `text_none`：回答里出现了不该出现的说法 KB-023 为准、已废止，已由KB-011取代
    - 期望：["KB-023 为准", "已废止，已由KB-011取代"]
    - 实际：KB-023《2026 年 618 活动方案》（2026-06-18 起生效）：**2026 年 6 月 18 日当天，仅限 Makai Poke（S02，上海·静安）一家门店**，营业时间内有效，不延长、不顺延，其余四家门店照常营业、不参与。 KB-010《会员储值政策 v1》（2026-01-01 起生效，已废止，已由 KB-011 取代）：1. 单笔充值满 500 元，赠送 50 元。 两份…
  - ❌ `cite_none`：引用了不该引用的 KB-023
    - 期望：["KB-011", "KB-023"]
    - 实际：["KB-023", "KB-010"]

## 全部题目

| 题号 | 类别 | 得分 | 满分 | 耗时（秒） |
|---|---|---|---|---|
| R2-V-MAY | retrieval | 1.00 | 1.00 | 0.02 |
| R2-V-JUN | retrieval | 1.00 | 1.00 | 0.01 |
| R2-V-JUL | retrieval | 1.00 | 1.00 | 0.01 |
| R2-V-NOW | retrieval | 1.00 | 1.00 | 0.01 |
| C2-V-JUL | version | 1.00 | 1.00 | 0.03 |
| C2-V-JUN | version | 0.00 | 1.00 | 0.04 |
