修复日期：2026-12-11
涉及文件：`starter/kbqa/loader.py`（B-1 修改）、`debug_log/report10_before_kb_docid/`（新增复测报告）、`第二轮修复代码方案/fixtures/.run_logs/`（一次性运行脚本与日志）
方案来源：`第二轮修复代码方案/第二轮代码修复方案一(融合后).txt` 的 B-1（必做）
对比基准：`debug_log/report8_before_kb_docid/report.md`（0.00/2.00 红基线）
DEBUG_LOG10 — B-1 文件名编号优先修复 + rebuild + docid 题库复测
---

## 一、任务与结论

本轮只落地方案一（融合后）的 B-1，并按 B-1 的验收要求做了三件事：

1. `loader.py` 改为 **文件名编号优先、YAML doc_id 兜底**，两者冲突时以文件名为准并留告警；
2. 真实环境与 `fixtures/kb_docid/` 各做一次 `rebuild`；
3. 用 `fixtures/questions_docid.jsonl` 复测（mock 模式、端口 8016），报告写入
   `debug_log/report10_before_kb_docid/`。

结论：

- docid 题库 **2/2 全绿**（修复前 `report8_before_kb_docid` 为 0/2）；
- 服务端 `kb_docs=37`、`kb_chunks=190`，R2-DOCID 的 top5 以 KB-074 开头；
- `/api/health` 的 `kb_warnings` 出现
  “文件名编号 KB-074 与 YAML doc_id KB-047 不一致，以文件名为准”；
- 真实知识库 rebuild 后仍为 35 篇 / 186 片段 / 缓存键 `b2a54dd17a20`，公开 22 题 **22/22** 无回归；
- A-1 已在上一轮落地（本轮未改 `cleaning.py`）；C / D 仍未做。

命名说明：报告目录按任务要求叫 `report10_before_kb_docid`，它是 **B-1 修复后的复测结果**；
`report8_before_kb_docid` 才是修复前的红色基线。

---

## 二、代码修改（B-1）

文件：`starter/kbqa/loader.py`，`load_document()`，共 +10 / -1 行。

**修改前**（约 L239-L242）：

```python
    match = _DOC_ID.match(path.name)
    doc_id = str(meta.get("doc_id") or (match.group(1) if match else "")).strip()
    if not doc_id:
        return None
```

**修改后**：

```python
    match = _DOC_ID.match(path.name)
    # 契约：doc_id 是知识库文件名开头的编号，与文件格式无关。
    # YAML 头只在文件名没有编号时兜底；两者冲突时以文件名为准并留告警。
    file_id = match.group(1) if match else ""
    header_id = str(meta.get("doc_id") or "").strip()
    doc_id = file_id or header_id
    if not doc_id:
        return None
    if file_id and header_id and file_id != header_id:
        warnings.append(
            "文件名编号 %s 与 YAML doc_id %s 不一致，以文件名为准"
            % (file_id, header_id)
        )
```

要点：

- 文件名匹配成功（`file_id` 非空）就以文件名为准；只有文件名没有 KB 编号时才退回 YAML 头
  （兼容旧文件）；两者都没有才返回 `None`（与原逻辑一致）；
- `warnings` 是 `load_document()` 开头（约 L222）已定义的列表，会被 `load_knowledge_base()`
  汇总到 `index.warnings`，最终出现在 `/api/health` 的 `kb_warnings`；
- 不改 `index.py` / `retriever.py`：`docs_meta`、`chunks`、`Hit.doc_id` 都来自
  `Document.doc_id`，源头修正后自动正确；
- `load_knowledge_base()` 的 `seen` 去重使用修正后的 doc_id，错头文档不再和真 KB-047
  互相顶掉（修复前 KB-074 文件被整篇丢弃，正是这一点导致 `kb_docs=36`）。

---

## 三、rebuild 记录

**真实环境**（仓库内 `cd starter && make rebuild`）：

- 索引：35 篇文档 / 186 个片段 / 缓存键 `b2a54dd17a20`；
- 告警只有“跳过没有 KB 编号的文件：README.md”；
- 清洗数字不变：`raw_rows=18506`、`kept_rows=18168`（销售 18086 / 退款 82）、`7_zero_amount=0`。

说明：真实知识库里所有带 YAML `doc_id` 的文件都与文件名一致（或没有该字段），
所以 B-1 不改变真实文档的 doc_id，索引缓存键与检索结果都不变。

**fixture 重建**（`DATA_DIR=data`、`KB_DIR=fixtures/kb_docid`、
`VAR_DIR=fixtures/kb_docid/var`）：

- 索引：**37 篇文档 / 190 个片段 / 缓存键 `df9f807af105`**；
- 告警：
  - 跳过没有 KB 编号的文件：README.md
  - **文件名编号 KB-074 与 YAML doc_id KB-047 不一致，以文件名为准**
- 片段数从 188 增至 190：修复前 KB-074 被去重丢掉，现在被保留并贡献 2 个片段。

---

## 四、docid 题库复测

**服务**：`DATA_DIR=data`、`KB_DIR=fixtures/kb_docid`、`VAR_DIR=fixtures/kb_docid/var`，
端口 8016，mock 模式。`/api/health` 关键字段：

| 字段 | 值 |
|---|---|
| `kb_docs` | 37 |
| `kb_chunks` | 190 |
| `index_key` | `df9f807af105` |
| `valid_sales_rows` | 18168 |
| `kb_warnings` | README 告警 + “文件名编号 KB-074 与 YAML doc_id KB-047 不一致，以文件名为准” |

**逐题结果**（总分 2.00 / 2.00）：

| 题号 | 类别 | 得分 | 实际返回 |
|---|---|---|---|
| R2-DOCID | retrieval | 1.00 | `["KB-074", "KB-074", "KB-022", "KB-027", "KB-029"]` |
| N2-KBDOCS | health | 1.00 | `kb_docs=37` |

KB-074 的两个片段排在第 1、2 位；题库只断言 `gold_all` 存在性，不写死名次。

**报告与脚本**：

- `debug_log/report10_before_kb_docid/report.json`、`report.md`，另存 `health.json`
  与真实索引快照 `index.json`；
- 运行脚本：`第二轮修复代码方案/fixtures/.run_logs/run_docid_log10.sh`。
  它与 `run_before_eval.sh` 的 kb_docid 分支等价，只把报告目录改为 `report10`；
  **没有修改** `run_before_eval.sh`，避免覆盖 `report8_before_*` 红色基线。

---

## 五、与 before 基线逐项对照

| 检查点 | report8_before（修复前） | report10（B-1 修复后） |
|---|---|---|
| `health.kb_docs` | 36 | **37** |
| `health.kb_chunks` | 188 | **190** |
| `health.index_key` | `377ce9901885` | **`df9f807af105`** |
| `health.kb_warnings` | `doc_id 重复：KB-047 同时出现在 KB-047_real_notice.md 与 KB-074_supplier_notice.md` | **“文件名编号 KB-074 与 YAML doc_id KB-047 不一致，以文件名为准”** |
| R2-DOCID top5 | `["KB-022","KB-027","KB-027","KB-027","KB-029"]`（无 KB-074） | **`["KB-074","KB-074","KB-022","KB-027","KB-029"]`** |
| N2-KBDOCS | 期望 37、实际 36 | **37** |
| 总分 | 0.00 / 2.00 | **2.00 / 2.00** |

补充说明：

- report8 的 `cleaning_report` 里没有 `7_zero_amount` 键，那是 A-1 之前的版本；
  report10 有该键且 `valid_sales_rows` 仍为 18168，属于上一轮 A-1 的存量变化，不是 B-1 引起；
- 评测脚本按文件名解析出 37 篇文档用于 quote 逐字校验，修复前服务端只载入 36 篇，
  两侧口径不一致的位置正是 `loader.py`；修复后两侧都是 37 篇。

---

## 六、真实数据不回归核对

- 真实环境 rebuild 后 35 篇 / 186 片段 / 缓存键 `b2a54dd17a20`，与修复前一致；
- 真实库 `kb_warnings` 仍只有 README 告警，没有新增 doc_id 冲突；
- 公开题回归：`eval/run_eval.py --questions eval/public_questions.jsonl` **22/22**，
  日志在 `第二轮修复代码方案/fixtures/.run_logs/public_after_log10/`；
  其 health 快照为 `kb_docs=35`、`kb_chunks=186`、`index_key=b2a54dd17a20`、
  `valid_sales_rows=18168`；
- 索引缓存：fixture 跑前备份、跑后恢复；恢复后 md5 为
  `b556366a3a570e047291ede0a9806b37`，真实知识库的索引未被 fixture 污染。

---

## 七、改动清单与未动目录

- 修改：`starter/kbqa/loader.py`（仅 B-1，+10 / -1）；
- 新增：`debug_log/report10_before_kb_docid/`（`report.json`、`report.md`、`health.json`、
  `index.json`）、`第二轮修复代码方案/fixtures/.run_logs/run_docid_log10.sh` 与
  `public_after_log10.sh` 及其日志；
- 未修改：`eval/`、`data/`、`knowledge_base/`；`service.py`、`answerer.py`、`docfacts.py`、
  `tools.py` 均未动，C / D 留待后续；
- 说明：`cleaning.py` 的 A-1 修改已在上一轮 `DEBUG_LOG9` 落地，本轮 `git status` 只显示
  `loader.py` 一处代码改动；
- 清理：`fixtures/kb_docid/var/` 已删除（可由 rebuild 重新生成）；未遗留索引备份与 uvicorn 进程。

---

## 八、AI 用法

**用到的工具/手段**：
CodeBuddy、Qoder CN

**关键**：
1. 审核AI生成的修改方案，审核无误后允许AI修改；
2. 开始时 `.cache/index.json` 不存在，先跑真实 rebuild 生成并备份，再跑 fixture；
   运行脚本用 `trap` 在退出时恢复索引；


C-1 完成后仍需 `make rebuild` 再复跑 version 题库；复跑前把输出目录从
`report8_before_*` 改成新的 after 目录（或另存脚本），避免覆盖红色基线。
