修复日期：2026-12-11
涉及文件：`eval/run_eval_1.py`（新增并改造）、`第二轮修复代码方案/fixtures/`（新增复现材料）、`debug_log/report8_before_*/`（新增 before 报告）
对比基准：`debug_log/DEBUG_LOG7.md`（第一轮 22/22 后的状态）
任务来源：`第一轮测试反馈和第二轮要求.txt` 第二节（三类没过的情形）、`第二轮修复代码方案/第二轮修复分析1(融合后).txt` L54-62 与第四、五节
DEBUG_LOG8 — 第二轮反馈的三类情形复现工程 + `run_eval_1.py` 适配
---

## 一、任务与材料总览

第二轮反馈：42 道题里基础 34/34，进阶 0/8；未过的情形有三类：
① amount 为 0 的明细被当成销售行；② 文件名 KB-074 与文件头 `doc_id: KB-047` 冲突；
③ 问过去某个时间的规定时没有返回当时有效的那一版。

反馈同时要求"不修改 `eval/`、`data/`、`knowledge_base/` 里的文件"。因此本次**不碰受保护目录**，
把三类情形的复现数据、文档、题库全部新增到 `第二轮修复代码方案/fixtures/`，
评测逻辑仍复用 `eval/run_eval.py`，只新增 `eval/run_eval_1.py` 作为默认路径改造版。

| 反馈情形 | fixture | 新增数据/文档 | 题库 |
|---|---|---|---|
| ① 零金额明细 | `fixtures/zero_amount/pos.db` | 5 行销售：3 笔零金额（`0`、`¥0.00`、`0.00`）+ 1 笔正常销售 + 1 笔退款 | `fixtures/questions_zero.jsonl`（3 题） |
| ② KB-074 / doc_id 冲突 | `fixtures/kb_docid/` | 真实知识库副本 + `notices/KB-074_supplier_notice.md`（YAML 故意写 `doc_id: KB-047`）+ `notices/KB-047_real_notice.md` | `fixtures/questions_docid.jsonl`（2 题） |
| ③ 历史版本检索 | `fixtures/kb_version/` | 真实知识库副本；KB-013 改为已废止并 `superseded_by: KB-090`；新增 KB-090（2026-08-01 生效，48 小时） | `fixtures/questions_version_1.jsonl`（6 题：4 检索 + 2 chat） |

配套文件：`fixtures/README.md`（对照表与运行方法）、`fixtures/run_before_eval.sh`（一键跑三组 before 评测）。
所有 fixture 使用独立 `DATA_DIR / KB_DIR / VAR_DIR` 切换，`index_path` 固定为 `starter/.cache/index.json`，
跑前备份、跑后恢复（见第六节）。

说明：文档编号、日期、金额只出现在 **fixture 测试材料** 里，用来断言"通用行为"；
修复实现仍须是通用规则（按文件名取 doc_id、剔除任意零金额、按问句时间选版本），不得把这些编号/日期写进业务代码。

---

## 二、情形 ①：amount 为 0 的明细被算成销售行

**(1) 反馈原文**：数据里有几笔金额为 0 的明细，amount 写成 `0.00`、`¥0.00` 或 `0`。服务把它们算进了
健康检查的 `valid_sales_rows`、汇总指标的订单数和销量、按天指标（只有这类明细的日期被算成有订单，
客单价返回了 0 而不是空）。依据：KB-001 第 4 节对销售行和退款行的定义、契约第 1 节对 `valid_sales_rows` 的说明。

**(2) 复现材料**：`fixtures/zero_amount/pos.db`，schema 与 `data/pos.db` 一致：

| order_id | date | qty | amount | 说明 |
|---|---|---|---|---|
| ORD1 | 2026-07-01 | 2 | `0` | 零金额，应剔除 |
| ORD2 | 2026-07-01 | 1 | `¥0.00` | 零金额（带币符），应剔除 |
| ORD3 | 2026-07-01 | 3 | `0.00` | 零金额，应剔除 |
| ORD4 | 2026-07-02 | 1 | `38.00` | 正常销售 |
| ORD5 | 2026-07-03 | 1 | `-38.00` | 退款行（qty 为正，与 KB-013 一致） |

三种零金额写法与反馈逐字对应；另留一笔正常销售和一笔退款，保证"只删零金额、不破坏退款口径"。

**(3) 题库断言**（`questions_zero.jsonl`）：
- `N2-ZERO`（health）：`valid_sales_rows=2`；
- `M2-ZERO-SUM`：07-01 `net_revenue=0 / refund_amount=0 / orders=0 / qty=0 / aov=null`；
- `M2-ZERO-DAY`：07-01 `orders=0, aov=null`；07-02 `net=38, orders=1, aov=38`；07-03 `net=-38, orders=0, aov=null`。

**(4) 修复前实测（红）** —— `debug_log/report8_before_zero_amount/report.md`，总分 0.00/3.00：

```
N2-ZERO      ❌ expect.valid_sales_rows：期望 2，实际 5
M2-ZERO-SUM  ❌ expect.aov：期望 null，实际 0.0
             ❌ expect.orders：期望 0，实际 3
             ❌ expect.qty：期望 0，实际 6
M2-ZERO-DAY  ❌ 2026-07-01：aov 期望 null 实际 0.0；orders 期望 0 实际 3
```

health 快照同时显示 `valid_sales_rows=5`、`kept_sales_rows=4`——3 笔零金额全被标成了销售行。
与反馈描述逐条吻合，说明复现成功。

**(5) 修复后预期**：零金额行按 KB-001 第 4 节剔除后，`valid_sales_rows=2`，07-01 订单数/销量为 0、客单价为 null；
07-02、07-03 的销售/退款数字不变（用于防止"一刀切删行"）。已用"删掉零金额行再重建 clean.db"的方式预演，
输出与断言完全一致。

---

## 三、情形 ②：文件名 KB-074 与文件头 doc_id 冲突

**(1) 反馈原文**：知识库里有一份通知，文件名以 KB-074 开头，文件头里却写着 `doc_id: KB-047`。
检索命中它时，服务返回的 doc_id 是 KB-047，应为 KB-074。依据：契约开头的约定，doc_id 指知识库文件名开头的编号。

**(2) 复现材料**：`fixtures/kb_docid/`（真实知识库副本 + 2 篇新文档）：
- `notices/KB-074_supplier_notice.md`：YAML 里**故意**写 `doc_id: KB-047`，正文含唯一短语
  "供应商信用单编号 HU-8842"、"冷库故障赔偿"；文件名编号是 KB-074，按契约应取 KB-074。
- `notices/KB-047_real_notice.md`：正常的 KB-047（例行消杀通知），用来构成真实的 doc_id 撞车。
  当前 `loader.py:294-300` 对重复 doc_id 的处理是"先到先得、后到整篇丢弃"，
  所以 KB-074 文件在修复前会被**整篇丢掉**（不仅是编号错）。

**(3) 题库断言**（`questions_docid.jsonl`）：
- `R2-DOCID`（retrieval）：query "HU-8842 冷库故障赔偿"，`top_k=5`、`results_count=5`、`gold_all=["KB-074"]`；
- `N2-KBDOCS`（health）：`kb_docs=37`（35 篇真实文档 + 2 篇新增；修复前只有 36，因为 KB-074 被丢）。

**(4) 修复前实测（红）** —— `debug_log/report8_before_kb_docid/report.md`，总分 0.00/2.00：

```
R2-DOCID   ❌ gold_all：top-5 里缺少 KB-074
             实际 ["KB-022","KB-027","KB-027","KB-027","KB-029"]
N2-KBDOCS  ❌ expect.kb_docs：期望 37，实际 36
```

health 的 `kb_warnings` 同时给出直接证据：
`doc_id 重复：KB-047 同时出现在 KB-047_real_notice.md 与 KB-074_supplier_notice.md`。
另一个细节：报告开头"知识库：载入 37 份文档（用于 quote 逐字校验）"——评测脚本按文件名解析出 37 篇，
服务端只载入 36 篇，两侧口径不一致的位置正是 `loader.py`。

**(5) 修复后预期**：loader 改为"文件名前缀优先"后，两篇都保留（37 篇），查询命中 KB-074。
已用"把副本 YAML 改成 doc_id: KB-074 再建索引"的方式预演：`kb_docs=37`，
top5 为 `["KB-074","KB-074","KB-022","KB-027","KB-029"]`（同一文档两个片段，题库只断言存在性，不写死名次）。

---

## 四、情形 ③：问过去时间的规定，没有返回当时有效的那一版

**(1) 反馈原文**（三个例子）：
- 检索"2026年5月的时候外卖订单的退款期限是多久"，前 5 条里应有 **KB-012**；
- 检索"2026年6月的时候充500送多少"，前 5 条里应有 **KB-010**；
- 如果退款政策再出一个新版、KB-013 改为已废止，检索"今年7月的时候外卖订单多久内可以退款"，前 5 条里应有 **KB-013**。

**(2) 复现材料**：`fixtures/kb_version/`（真实知识库副本）：
- `policies/KB-013_退款政策_v2.md`：`status: 已废止`，新增 `superseded_by: KB-090`，正文保留 24 小时规则；
- `policies/KB-090_退款政策_v3.md`（新增）：`effective_from: 2026-08-01`，正文改为 48 小时。
  于是版本链为 KB-012（2025-10-01，7 天）→ KB-013（2026-06-15，24 小时）→ KB-090（2026-08-01，48 小时）。

**(3) 题库断言**（`questions_version_1.jsonl`）：

| 题号 | 问句 | 断言 | 说明 |
|---|---|---|---|
| R2-V-MAY | 2026年5月的时候外卖订单的退款期限是多久 | top5 含 KB-012 | 反馈原例 |
| R2-V-JUN | 2026年6月的时候充500送多少 | top5 含 KB-010 | 反馈原例 |
| R2-V-JUL | 今年7月的时候外卖订单多久内可以退款 | top5 含 KB-013 | 反馈原例（新版本场景） |
| R2-V-NOW | 外卖订单多久内可以退款 | top5 含 KB-090 | 防过度过滤：现在应是 v3 |
| C2-V-JUL | 今年7月…（chat） | cite_all KB-013、numbers_all [24] | 端到端回归 |
| C2-V-JUN | 2026年6月…（chat） | cite_all KB-010、cite_none KB-011/KB-023、numbers_all [50]、text_none "KB-023 为准" | 对应分析 D.4：同时防"错引用 KB-023"和"以 KB-023 为准"错追加 |

检索题统一 `results_count=5`（反馈措辞是"前 5 条里应有"），只断言金标在 top5 内、不写死名次——
实测 7 月题 KB-061 FAQ 会排在 KB-013 前面（差距很小），写死第 1 名会误伤实现方式。

**(4) 修复前实测（红）** —— `debug_log/report8_before_kb_version/report.md`，总分 2.00/6.00：

```
R2-V-MAY  ❌ 缺少 KB-012   实际 ["KB-090","KB-060","KB-001","KB-025","KB-011"]
R2-V-JUN  ❌ 缺少 KB-010   实际 ["KB-050","KB-011","KB-027","KB-023","KB-060"]
R2-V-JUL  ❌ 缺少 KB-013   实际 ["KB-061","KB-090","KB-001","KB-023","KB-060"]
R2-V-NOW  ✅（现行题不受影响，KB-090 排第 1）
C2-V-JUL  ✅（chat 路径本来就按问句时间取 as_of，引用了 KB-013 的 24 小时）
C2-V-JUN  ❌ cite_none：引用了 KB-023；text_none：回答含"以生效日期更新的 KB-023 为准"
             实际回答先引 KB-023（618 活动），再引 KB-010（送 50），并追加"以 KB-023 为准"
```

三个检索红点与反馈的三个例子一一对应。C2-V-JUN 的红点同时复现了分析文件 D 节的 answerer 问题
（KB-023 被当第一引用、KB-010 被标"已废止"、错误追加"以 KB-023 为准"），
与分析 D.4 的回归题一致。

**(5) 修复后预期**（用 `parse_time` 得到的 `as_of` 直接调 `Retriever.search` 预演，未改业务代码）：

| 问句 | as_of | 预演 top5 | 金标 |
|---|---|---|---|
| 2026年5月…退款期限 | 2026-05-31 | **KB-012**, KB-001, KB-010, KB-061, KB-060 | 第 1 |
| 2026年6月…充500送多少 | 2026-06-30 | KB-050, **KB-010**, KB-023, KB-024, KB-001 | 第 2 |
| 今年7月…多久内可以退款 | 2026-07-31 | KB-061, **KB-013**, KB-001, KB-023, KB-011 | 第 2 |
| 外卖订单多久内可以退款 | 2026-09-01 | **KB-090**, KB-061, KB-001, KB-011, KB-060 | 第 1 |

即：`/api/retrieve` 只要把 `parse_time(query, today).as_of` 传给 `Retriever.search`（分析文件 C 节的首轮方案），
四个检索题即可全部转绿；C2-V-JUN 还需 D 节的三处 answerer 修复。

---

## 五、`eval/run_eval_1.py` 的修改记录

**修改前**：与 `eval/run_eval.py` 字节完全一致（`--questions` 必填、`--kb` 默认 `../knowledge_base`、
`--out` 默认当前目录），无法体现 fixture 题库的路径差异。

**修改内容**（只改默认路径与用法说明，**评分逻辑、检查项、题库格式零改动**）：
1. 文件头 docstring 改为"第二轮 fixture 评测脚本"，写明默认题库/知识库/输出目录与三种跑法；
2. `build_parser()` 中新增：
   ```python
   root = os.path.dirname(here)
   fixtures = os.path.join(root, "第二轮修复代码方案", "fixtures")
   ```
3. `--questions`：由 `required=True` 改为默认 `fixtures/questions_version_1.jsonl`；
4. `--kb`：默认由 `../knowledge_base` 改为 `fixtures/kb_version`；
5. `--out`：默认由 `.` 改为 `fixtures/reports`；
6. `--base-url / --only / --timeout` 不变，仍可命令行覆盖。

**修改后关键代码**：
```python
def build_parser() -> argparse.ArgumentParser:
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    fixtures = os.path.join(root, "第二轮修复代码方案", "fixtures")
    parser = argparse.ArgumentParser(
        description="按第二轮 fixture 题库评测一个符合 docs/API_CONTRACT.md 的服务")
    parser.add_argument("--base-url", default="http://localhost:8000",
                        help="服务地址，默认 http://localhost:8000")
    parser.add_argument("--questions",
                        default=os.path.join(fixtures, "questions_version_1.jsonl"),
                        help="题库 JSONL 文件，默认 第二轮修复代码方案/fixtures/questions_version_1.jsonl")
    parser.add_argument("--kb", default=os.path.join(fixtures, "kb_version"),
                        help="知识库目录，用于 quote 逐字校验，默认 第二轮修复代码方案/fixtures/kb_version")
    parser.add_argument("--out", default=os.path.join(fixtures, "reports"),
                        help="报告输出目录，默认 第二轮修复代码方案/fixtures/reports")
    ...
```

**验证**：`python3 -m py_compile eval/run_eval_1.py` 通过；`--help` 显示的三个默认值均为 fixture 路径；
与 `eval/run_eval.py` 的 `diff` 仅包含上述 docstring 与 `build_parser` 两处。
三个 fixture 的 before 报告全部由 `run_eval_1.py` 以命令行覆盖参数跑出，证明参数覆盖仍然有效。

---

## 六、运行方法与缓存恢复

一键脚本：`bash "第二轮修复代码方案/fixtures/run_before_eval.sh" [zero_amount|kb_docid|kb_version]`（缺省跑全部）。
脚本内部等价于下面的手工步骤（以 kb_version 为例）：

```bash
# 1) 备份真实索引缓存（index_path 固定，不能通过环境变量切换）
cp starter/.cache/index.json /tmp/index_real_backup.json

# 2) 切到 fixture 重建（clean.db 与 index 一起重建；VAR_DIR 独立，不碰 starter/var）
cd starter
DATA_DIR="../data" KB_DIR="../第二轮修复代码方案/fixtures/kb_version" \
VAR_DIR="../第二轮修复代码方案/fixtures/kb_version/var" \
.venv/bin/python -m kbqa.rebuild

# 3) 启动服务（mock 模式即可，不需要 LLM Key）
DATA_DIR="../data" KB_DIR="../第二轮修复代码方案/fixtures/kb_version" \
VAR_DIR="../第二轮修复代码方案/fixtures/kb_version/var" \
.venv/bin/python -m uvicorn kbqa.server:app --host 127.0.0.1 --port 8013

# 4) 跑评测（仓库根目录）
python3 eval/run_eval_1.py --base-url http://127.0.0.1:8013 \
  --questions 第二轮修复代码方案/fixtures/questions_version_1.jsonl \
  --kb 第二轮修复代码方案/fixtures/kb_version \
  --out debug_log/report8_before_kb_version

# 5) 恢复真实索引（脚本跑完必做）
cp /tmp/index_real_backup.json starter/.cache/index.json
```

本次已执行并核对：恢复后 `starter/.cache/index.json` 的 md5 与备份一致，
`content_key("../knowledge_base")` 与缓存里的 `key` 相同（`b2a54dd17a20`，35 篇文档），
即真实环境的索引缓存未被 fixture 污染。fixture 的 `var/` 目录在跑完后已清理（可用 rebuild 重新生成）。

---

## 七、before 结果汇总与修复后验收

| 报告 | 总分 | 红点 | 对应反馈 |
|---|---|---|---|
| `report8_before_zero_amount` | **0.00/3.00（0%）** | valid_sales_rows=5 not 2；orders=3 not 0；qty=6 not 0；aov=0.0 not null（汇总+按天） | 情形 ① |
| `report8_before_kb_docid` | **0.00/2.00（0%）** | kb_docs=36 not 37；top5 缺 KB-074 | 情形 ② |
| `report8_before_kb_version` | **2.00/6.00（33.3%）** | 5/6/7 月三题缺 KB-012/KB-010/KB-013；C2-V-JUN 引用 KB-023 且追加"以 KB-023 为准" | 情形 ③ + 分析 D 节 |

当前业务代码尚未修复，所以以上红色是**预期基线**，不是 fixture 写错。修复完成后按第六节复跑同一批题库，
验收标准：

1. `questions_zero.jsonl` → 3/3 全绿；
2. `questions_docid.jsonl` → 2/2 全绿（kb_docs=37，R2-DOCID 命中 KB-074）；
3. `questions_version_1.jsonl` → 6/6 全绿（三个历史检索 + 现行题 + 两个 chat 回归）；
4. 真实环境复跑 `eval/run_eval.py --questions eval/public_questions.jsonl` 仍为 22/22（无回归）。

---

## 八、未改动清单（约束遵守）

- 未修改 `eval/run_eval.py`、`eval/public_questions.jsonl`、`eval/tests/`；
- 未修改 `data/`、`knowledge_base/`（fixture 是它们的**副本**，原件未动）；
- 未修改 `starter/` 下任何业务代码——本轮只建复现材料与评测入口；
- 新增内容全部位于 `第二轮修复代码方案/fixtures/`、`eval/run_eval_1.py`、`debug_log/report8_before_*/` 与本文。

---

## AI 用法

**用到的工具/手段**：
- 文件读取：`第二轮修复分析1(融合后).txt`（L54-62、C/D/E 节、4.1-4.4）、反馈原文、`run_eval.py`、`loader.py`、`cleaning.py`、`retriever.py`、`timeparse.py`、`config.py`、`service.py`、`server.py`、KB-010/012/013、DEBUG_LOG1-7 格式。
- 终端命令：Python `sqlite3` 构造 fixture 库（环境无 `sqlite3` CLI）、`kbqa.rebuild`、uvicorn 启停、`run_eval_1.py`、md5sum 校验缓存恢复。
- 探针脚本：用 `parse_time` + `Retriever.search(as_of=...)` 预演修复后的 top5；用临时副本修正 YAML 预演 doc_id 修复；用删行后的临时库预演零金额修复。**探针只读/只写临时文件，不改业务代码。**

**与 AI 的协同过程**：
1. 先按分析文件 L54-62 确定"不改 eval/data/knowledge_base、另建 fixture 题库"的路线，再核对 `run_eval.py` 的 `--questions/--kb/--out` 参数确实支持任意路径；
2. 逐个核对 `loader.py` 的 doc_id 取值与去重逻辑、`cleaning.py` 的剔除顺序、`retriever._eligible` 的生效区间语义，确保 fixture 的"修复前红/修复后绿"成立后再写题库，避免题库本身写错；
3. 发现反馈例子"前 5 条里应有"应配 `results_count=5 + gold_all`（不写死名次），因为 7 月题 KB-061 与 KB-013 分数只差约 0.01，写死名次会误伤实现；
4. C2-V-JUN 最初只断言 cite_all/numbers_all 时修复前是绿的；按分析 D.4 补上 `cite_none: KB-023` 与 `text_none: "KB-023 为准"` 后，修复前如实变红——注意 `text_none` 不能写"以 KB-023 为准"，因为原文中间夹了"生效日期更新的"，归一化后不连续，需要一个真正会命中的子串；
5. 跑完三组评测后恢复 `starter/.cache/index.json` 并用 `content_key` 复核，确认真实知识库的索引缓存没有被 fixture 覆盖。
