修复日期：2026-12-11
涉及文件：`starter/kbqa/answerer.py`、`starter/kbqa/docfacts.py`（D-1 / D-2 / D-3）、`debug_log/report12_before_kb_version/`（新增复测报告）、`第二轮修复代码方案/fixtures/.run_logs/`（一次性运行脚本与日志）
方案来源：`第二轮修复代码方案/第二轮修复代码方案一(融合后).txt` 的 C-附 D（D-1 / D-2 / D-3）
对比基准：`debug_log/report11_before_kb_version/report.md`（5.00/6.00，C-1 后）、`report8_before_kb_version`（2.00/6.00 红基线）
DEBUG_LOG12 — D-1/D-2/D-3 回答组装修复 + rebuild + version 题库 6/6
---

## 一、任务与结论

本轮落地方案一（融合后）C-附的 D-1 / D-2 / D-3，并按要求完成：

1. `answerer.py`：候选句业务数值过滤（D-1）、“以更新为准”追加条件（D-2）、`dated_as_of` 传递；
2. `docfacts.py`：`version_note(meta, as_of)` 按问句时点标注（D-3）；
3. 真实环境与 `fixtures/kb_version/` 各做一次 `rebuild`；
4. 用 `fixtures/questions_version_1.jsonl` 复测（mock 模式、端口 8020），报告写入
   `debug_log/report12_before_kb_version/`。

结论：

- version 题库 **6.00 / 6.00（6/6）**，C-1 后为 5/6、修复前为 2/6；
- C2-V-JUN 转绿：只引用 KB-010、不再引用 KB-023、不再出现“以 KB-023 为准”
  和“已废止，已由 KB-011 取代”；
- `pytest` 17 项全部通过；公开题 22/22；真实环境 35 篇 / 186 片段 / `b2a54dd17a20` 不变；
- A / B / C 已在前三轮落地，本轮 `git status` 只显示 `answerer.py`、`docfacts.py` 两处代码改动。

---

## 二、三处修改

### D-1：候选句业务数值过滤（`answerer.py`）

**改动 1：imports** 增加 `import re`（用于剔除日期后再取数）。

**改动 2：`_candidates()` 的候选入列前过滤**：

```python
            for score, unit in ranked:
                # 问“多少”但焦点只是 value 兜底时，日期里的数字不能冒充业务数值，
                # 否则活动通知会挤掉真正的政策文档。
                if (
                    require_value
                    and self._wants_business_number(plan)
                    and not self._has_business_number(plan.standalone, unit.text)
                ):
                    continue
                candidates.append(...)
```

**改动 3：新增三个辅助方法**（紧接 `_candidates()`）：

```python
    @staticmethod
    def _wants_business_number(plan: Plan) -> bool:
        try:
            return expected_value_kind(plan.standalone) == "value"
        except Exception:
            return False

    @staticmethod
    def _business_numbers(text: str) -> set[str]:
        # 先去掉日期/年份，再取数：业务数值保留，日期里的数字排除。
        cleaned = re.sub(r"20\d{2}\s*[-/年]\s*\d{1,2}\s*[-/月]\s*\d{1,2}\s*[日号]?", " ", text)
        cleaned = re.sub(r"20\d{2}\s*年", " ", cleaned)
        cleaned = re.sub(r"\d{1,2}\s*月(?:\s*\d{1,2}\s*[日号])?", " ", cleaned)
        return {m.group(0) for m in re.finditer(r"\d+(?:\.\d+)?", cleaned)}

    @classmethod
    def _has_business_number(cls, question: str, sentence: str) -> bool:
        wanted = cls._business_numbers(question)
        return bool(wanted & set(re.findall(r"\d+(?:\.\d+)?", sentence)))
```

要点：

- 过滤只作用于 `require_value=True` 的第一轮候选；第一轮全被过滤掉时，`_doc_block`
  仍会回退到 `require_value=False`，不会把回答卡死；
- 日期/年份先剔除再取数，日期里的数字不再满足 `value` 焦点；
- 规则不写死任何活动名或数值。以 C2-V-JUN 为例：问句的业务数值是 `500`，
  KB-023 的句子只有 `2026/6/18`、`S02` 这类日期与编号，没有 `500`，被过滤；
  KB-010 的“满 500 元、赠送 50 元”保留。

### D-2：“以更新为准”追加条件（`answerer.py`）

```python
        want = expected_value_kind(plan.standalone)
        # value 是“说不清是钱还是件数”的兜底，不能拿它当“两版口径冲突”的依据；
        # 只有两份文档确实在同一条 superseded_by 版本链上，才说“以更新为准”。
        if len(citations) > 1 and want and want != "value" \
                and all(carries(want, c["quote"]) for c in citations):
            first_id, second_id = citations[0]["doc_id"], citations[1]["doc_id"]
            first_meta = self.retriever.index.docs_meta.get(first_id, {})
            second_meta = self.retriever.index.docs_meta.get(second_id, {})
            related = (
                first_meta.get("superseded_by") == second_id
                or second_meta.get("superseded_by") == first_id
            )
            dates = [first_meta.get("effective_from") or "", second_meta.get("effective_from") or ""]
            if related and dates[0] and dates[1] and dates[0] > dates[1]:
                lines.append("两份文档口径不一致时，以生效日期更新的 %s 为准。" % first_id)
```

要点：KB-023（618 活动）与 KB-010（会员储值政策）不在同一条 `superseded_by` 链上，
即使同时被引用也不会再追加“以 KB-023 为准”；`value` 只是“说不清是钱还是件数”的兜底，
不能当作“两版口径冲突”的依据。

### D-3：版本标注按问句时点（`docfacts.py` + `answerer.py`）

**`docfacts.version_note()`**：

```python
    def version_note(self, meta: dict, as_of: Optional[date] = None) -> str:
        status = meta.get("status") or ""
        parts = []
        effective_from = meta.get("effective_from") or ""
        if effective_from:
            parts.append("%s 起生效" % effective_from)
        if status and status != "现行":
            if as_of is not None and effective_from and as_of.isoformat() >= effective_from:
                # 问句所指的时点上这一版有效：只说“当时有效 + 现行版是谁”，
                # 不再用今天的状态去误导。
                parts.append("当时有效")
                if meta.get("superseded_by"):
                    parts.append("现行版为 %s" % meta["superseded_by"])
            else:
                parts.append(status)
                if meta.get("superseded_by"):
                    parts.append("已由 %s 取代" % meta["superseded_by"])
        return "（%s）" % "，".join(parts) if parts else ""
```

**`answerer._doc_block()` 循环前**：

```python
        # 只有“明确过去时点”才把 as_of 传给版本标注：问“旧版/以前”且没有日期时
        # as_of 就是今天，传进去会把已废止版本误写成“当时有效”。
        dated_as_of = plan.as_of if plan.as_of and plan.as_of < self.today else None
```

**调用点**：

```python
        self.facts.version_note(candidate["meta"], dated_as_of),
```

要点：

- 只有 `plan.as_of` 明确早于 today 才传；问“旧版/以前”但没有日期时 `dated_as_of=None`，
  仍按今天的状态标注——避免把已废止版本误写成“当时有效”；
- `version_note` 的 `as_of` 是可选参数，`hybrid.py` 等其它调用方不传时行为不变；
- C2-V-JUN 的问句时点是 2026-06-30，KB-010 的 `effective_from=2026-01-01` 满足
  `as_of >= effective_from`，标注改为“当时有效、现行版为 KB-011”。

---

## 三、rebuild 记录

**真实环境**（`cd starter && make rebuild`）：

- 索引：35 篇文档 / 186 个片段 / 缓存键 `b2a54dd17a20`；
- 清洗：`kept_rows=18168`（销售 18086 / 退款 82）、`7_zero_amount=0`；
- 告警只有 README。

**fixture 重建**（`DATA_DIR=data`、`KB_DIR=fixtures/kb_version`、
`VAR_DIR=fixtures/kb_version/var`）：

- 索引：36 篇文档 / 192 个片段 / 缓存键 `0a76d2b3a925`；
- 告警只有 README。

D 是回答组装层逻辑，理论上不必重建索引；按要求执行 rebuild，确认清洗与索引产物无异常。

---

## 四、version 题库复测

**服务**：`DATA_DIR=data`、`KB_DIR=fixtures/kb_version`、`VAR_DIR=fixtures/kb_version/var`，
端口 8020，mock 模式。`/api/health` 关键字段：

| 字段 | 值 |
|---|---|
| `kb_docs / kb_chunks` | 36 / 192 |
| `index_key` | `0a76d2b3a925` |
| `valid_sales_rows` | 18168 |

**逐题结果**（总分 6.00 / 6.00）：

| 题号 | 类别 | 得分 | 实际返回 |
|---|---|---|---|
| R2-V-MAY | retrieval | 1.00 | `["KB-012","KB-001","KB-010","KB-061","KB-060"]` |
| R2-V-JUN | retrieval | 1.00 | `["KB-050","KB-010","KB-023","KB-024","KB-001"]` |
| R2-V-JUL | retrieval | 1.00 | `["KB-061","KB-013","KB-001","KB-023","KB-011"]` |
| R2-V-NOW | retrieval | 1.00 | `["KB-090","KB-061","KB-001","KB-011","KB-060"]` |
| C2-V-JUL | version | 1.00 | 引用 KB-013；标注“当时有效，现行版为 KB-090”；数字 24 |
| C2-V-JUN | version | 1.00 | 引用 `["KB-010"]`；标注“当时有效，现行版为 KB-011”；数字 50 |

C2-V-JUN 修复后的完整回答：

```
KB-010《会员储值政策 v1》（2026-01-01 起生效，当时有效，现行版为 KB-011）：
1. 单笔充值满 500 元，赠送 50 元。
```

**报告与脚本**：

- `debug_log/report12_before_kb_version/report.json`、`report.md`，另存 `health.json`
  与真实索引快照 `index.json`；
- 运行脚本：`第二轮修复代码方案/fixtures/.run_logs/run_version_log12.sh`；
  未修改 `run_before_eval.sh`，避免覆盖 `report8_before_*` 基线。

---

## 五、与 report11 / report8 对照

| 题号 | report8（修复前） | report11（C-1 后） | report12（C + D） |
|---|---|---|---|
| R2-V-MAY | ❌ 无 KB-012 | ✅ | ✅ |
| R2-V-JUN | ❌ 无 KB-010 | ✅ | ✅ |
| R2-V-JUL | ❌ 无 KB-013 | ✅ | ✅ |
| R2-V-NOW | ✅ | ✅ | ✅ |
| C2-V-JUL | ✅（“已废止，已由 KB-090 取代”） | ✅（同左） | ✅（“当时有效，现行版为 KB-090”） |
| C2-V-JUN | ❌ 引用 KB-023、追加“KB-023 为准” | ❌ 同左 | ✅ **只引用 KB-010** |
| 总分 | 2.00 / 6.00 | 5.00 / 6.00 | **6.00 / 6.00** |

C2-V-JUN 的变化：

| 检查点 | report11（C-1 后） | report12（C + D） |
|---|---|---|
| `citations` | `["KB-023","KB-010"]` | **`["KB-010"]`** |
| `cite_none`（KB-011 / KB-023） | ❌ 引用了 KB-023 | ✅ 两者都未引用 |
| `numbers_all`（50） | ✅ | ✅ |
| `text_none`（“KB-023 为准”、“已废止，已由KB-011取代”） | ❌ 两个短语都出现 | ✅ 都不出现 |
| KB-010 版本标注 | “已废止，已由 KB-011 取代” | **“当时有效，现行版为 KB-011”** |

C2-V-JUL 的引用与数字断言不受影响，但版本标注从“已废止，已由 KB-090 取代”变为
“当时有效，现行版为 KB-090”，更符合“问 7 月”的语义。

---

## 六、真实数据与回归

- `pytest`：`starter` 下 17 项全部通过（`17 passed`），覆盖 API、检索、chat 等用例；
- 公开题：`eval/run_eval.py --questions eval/public_questions.jsonl` **22/22**，
  日志在 `第二轮修复代码方案/fixtures/.run_logs/public_after_log12/`；
- 真实环境 health：`kb_docs=35`、`kb_chunks=186`、`index_key=b2a54dd17a20`、
  `valid_sales_rows=18168`、`data_period=2026-05-01 ~ 2026-08-31`；
- 索引缓存：fixture 跑前备份、跑后恢复，md5 为
  `b556366a3a570e047291ede0a9806b37`；
- `hybrid.py` 等其它 `version_note` 调用方不传 `as_of`，默认行为与修复前一致。

---

## 七、改动清单与未动目录

- 修改：`starter/kbqa/answerer.py`（D-1 / D-2 / `dated_as_of`）、
  `starter/kbqa/docfacts.py`（D-3），共 +62 / -14；
- 新增：`debug_log/report12_before_kb_version/`（`report.json`、`report.md`、
  `health.json`、`index.json`）、`第二轮修复代码方案/fixtures/.run_logs/run_version_log12.sh`
  与 `public_after_log12.sh` 及其日志；
- 未修改：`eval/`、`data/`、`knowledge_base/`；`tools.py`、`retriever.py`、
  `service.py`（C-1 已在上一轮落地）均未动；
- 清理：`fixtures/kb_version/var/` 已删除（可由 rebuild 重新生成）；
  未遗留索引备份与 uvicorn 进程。

---

## 八、AI 用法

**用到的工具/手段**：
CodeBuddy、Qoder CN

**关键**：
1. 审核AI生成的修改方案，审核无误后允许AI修改；
2. 开始时 `.cache/index.json` 不存在，先跑真实 rebuild 生成并备份，再跑 fixture；
   运行脚本用 `trap` 在退出时恢复索引；
