# 第二轮反馈复现材料（fixtures）

**将“第二轮修复代码方案/fixtures/run_eval_test.py”移动到“eval”目录中，该复现材料即可运行；或者显式传入“--questions/--kb/--out”**

本目录是**新增**的测试材料，用来复现《第一轮测试反馈和第二轮要求》里列出的三类未过情形。
`eval/`、`data/`、`knowledge_base/` 均未改动；评测逻辑仍复用 `eval/run_eval.py`，
只是用 `eval/run_eval_1.py` 把默认题库/知识库/输出目录指到这里。

## 一、三类情形与材料对照

| 反馈情形 | fixture | 新增数据/文档 | 题库 |
|---|---|---|---|
| 1. amount 为 0 的明细被当成销售行，污染 valid_sales_rows、订单数、销量、按天客单价 | `zero_amount/pos.db` | 5 行销售：3 笔零金额（`0`、`¥0.00`、`0.00`）+ 1 笔正常销售 + 1 笔退款 | `questions_zero.jsonl` |
| 2. 文件名 KB-074 开头、文件头 doc_id 写成 KB-047，检索返回 KB-047 | `kb_docid/` | `notices/KB-074_supplier_notice.md`（YAML 里故意写 `doc_id: KB-047`）+ `notices/KB-047_real_notice.md` | `questions_docid.jsonl` |
| 3. 问过去某个时间的规定，没有返回当时有效的那一版 | `kb_version/` | 复制真实知识库；`policies/KB-013_退款政策_v2.md` 改为已废止并 `superseded_by: KB-090`；新增 `policies/KB-090_退款政策_v3.md`（2026-08-01 生效，48 小时） | `questions_version_1.jsonl` |

## 二、预期（修复前 → 修复后）

- `zero_amount`：修复前 `valid_sales_rows=5`、07-01 订单数 3、销量 6、客单价 0.0；
  修复后零金额行按 KB-001 第 4 节剔除，`valid_sales_rows=2`、07-01 订单数 0、销量 0、客单价 null。
- `kb_docid`：修复前 KB-074 文件因 doc_id 撞车被整篇丢弃（`kb_docs=36`，检索不到 KB-074）；
  修复后按文件名取编号（`kb_docs=37`，检索命中 `KB-074`）。
- `kb_version`：修复前 `/api/retrieve` 不解析问句时间（按“今天”2026-09-01 判版本），
  5 月/6 月/7 月三题都取不到当时有效的版本；修复后按 `as_of` 过滤，
  三题分别命中 KB-012 / KB-010 / KB-013，现行题命中 KB-090。

## 三、运行方式

所有路径相对仓库根目录。切换 fixture 用环境变量（`starter/kbqa/config.py`）：

```bash
# 以 zero_amount 为例；docid / version 换对应的 DATA_DIR / KB_DIR / VAR_DIR 即可
cd starter
DATA_DIR="../第二轮修复代码方案/fixtures/zero_amount" \
KB_DIR="../knowledge_base" \
VAR_DIR="../第二轮修复代码方案/fixtures/zero_amount/var" \
.venv/bin/python -m kbqa.rebuild
```

```bash
# 启动服务（在 starter/ 下），另开一个终端跑评测
DATA_DIR=... KB_DIR=... VAR_DIR=... \
.venv/bin/python -m uvicorn kbqa.server:app --host 127.0.0.1 --port 8011
```

```bash
# 仓库根目录
python3 eval/run_eval_1.py --base-url http://127.0.0.1:8011 \
    --questions 第二轮修复代码方案/fixtures/questions_zero.jsonl \
    --kb knowledge_base \
    --out debug_log/report8_before_zero
```

## 四、注意

- `index_path` 固定为 `starter/.cache/index.json`，不能通过环境变量切换；
  切换 fixture 前先备份该文件，全部跑完后再恢复，并用真实知识库 `make rebuild` 一次。
- 每个 fixture 用独立的 `VAR_DIR`，避免覆盖真实的 `starter/var/clean.db`。
- 当前代码尚未修复上述三类问题，所以**修复前的报告是红色的，这是预期基线**，
  不是 fixture 写错；修复后用同一份题库复跑，应转绿。
