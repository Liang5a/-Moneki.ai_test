修复日期：2026-12-11
涉及文件：`starter/kbqa/service.py`（C-1 修改）、`debug_log/report11_before_kb_version/`（新增复测报告）、`第二轮修复代码方案/fixtures/.run_logs/`（一次性运行脚本与日志）
方案来源：`第二轮修复代码方案/第二轮修复代码方案一(融合后).txt` 的 C-1（必做主修复）
对比基准：`debug_log/report8_before_kb_version/report.md`（2.00/6.00 红基线）
DEBUG_LOG11 — C-1 问句时间解析修复 + rebuild + version 题库复测
---

## 一、任务与结论

本轮只落地方案一（融合后）的 C-1，并按要求完成：

1. `service.retrieve()` 解析问句里的时间，把 `as_of / historical` 传给检索器；
2. 真实环境与 `fixtures/kb_version/` 各做一次 `rebuild`；
3. 用 `fixtures/questions_version_1.jsonl` 复测（mock 模式、端口 8018），报告写入
   `debug_log/report11_before_kb_version/`。

结论：

- version 题库 **5.00 / 6.00（5/6）**，修复前为 2.00 / 6.00；
- 四个检索题 R2-V-MAY / JUN / JUL / NOW **全部转绿**，C2-V-JUL 保持绿；
- **C2-V-JUN 仍然红**——这是方案 C 节明确预告的结果：它属于回答组装问题，
  需要 C-附的 D-1 / D-2 / D-3，C-1 只负责检索时点；
- 真实环境仍为 35 篇 / 186 片段 / `b2a54dd17a20`，公开 22 题 **22/22** 无回归；
- A / B 已在前两轮落地，D 尚未开始。

---

## 二、C-1 在做什么（代码流程说明）

`/api/retrieve` 不经过 `Planner`（规划器只服务 `/api/chat`），所以问句里的时间必须在
`service.retrieve()` 里自己解析。流程分四步：

**第 1 步：解析时间。** `parse_time(text, today)` 返回 `TimeSpec`：

- `windows`：问句里识别出的年月窗口，例如“2026年5月” → `2026-05-01 ~ 2026-05-31`；
- `as_of`：窗口末日与 today 取较早者（`timeparse._as_of()`），即“问这句话时，哪个时点算数”；
- 没有时间词时 `as_of=None`。

**第 2 步：判断“明确过去时点”还是“只有旧版措辞”。**

```python
dated = bool(spec.windows) and spec.as_of is not None and spec.as_of < today
historical = wants_historical(text) and not dated
```

| 问句形态 | dated | historical | 检索行为 |
|---|---|---|---|
| “2026年5月…” | True | False | 按 `as_of=2026-05-31` 选当时有效版本 |
| “以前/旧版…”（无日期） | False | True | 放开“已废止”过滤，旧版可以进结果 |
| “以前 2026 年 5 月…” | True | False | **dated 优先**，仍按 5 月末选版 |
| “现在/目前…” | False | False | `as_of=today`，现行版胜出 |

**第 3 步：把两个参数显式传给检索器。**

```python
result = self.retriever.search(
    text, top_k=wanted,
    as_of=spec.as_of or self.settings.today,
    historical=historical,  # 必须显式传
)
```

- `as_of` 交给 `retriever._eligible()`：版本区间 `ends <= as_of` 的旧版保留，
  `effective_from > as_of` 且在同一版本链上的新版排除；
- `historical` 必须显式传：如果传 `None`，`retriever` 会自己按 `wants_historical(query)`
  兜底，“以前 2026 年 5 月”会被误判成“放开所有版本”，区间过滤就失效了。

**第 4 步：自动惠及 live 模式。** `run_tool("search_kb")` 调用的也是
`service.retrieve()`，所以 live 模式下的检索工具同样带上时间语义。

一句话：**C-1 不改变“怎么检索”，只决定“在哪个时间点检索”**；BM25 权重、
tokenizer、索引结构都没有动。

---

## 三、代码修改（C-1）

文件：`starter/kbqa/service.py`，共 +20 / -2 行。

**位置 1：imports**

```python
# 修改前
from .entities import Catalog
...
from .sessions import SessionStore
from .toolspec import TOOL_NAMES, TOOLS
# 修改后
from .entities import Catalog, wants_historical
...
from .sessions import SessionStore
from .timeparse import parse_time
from .toolspec import TOOL_NAMES, TOOLS
```

**位置 2：`retrieve()`**

```python
# 修改前
wanted = max(1, min(int(top_k or 5), len(self.index.chunks) or 1))
result = self.retriever.search(query or "", top_k=wanted)
return {"results": [hit.as_result() for hit in result.hits]}
```

```python
# 修改后
wanted = max(1, min(int(top_k or 5), len(self.index.chunks) or 1))
text = query or ""
spec = parse_time(text, self.settings.today)
dated = (
    bool(spec.windows)
    and spec.as_of is not None
    and spec.as_of < self.settings.today
)
historical = wants_historical(text) and not dated
result = self.retriever.search(
    text,
    top_k=wanted,
    as_of=spec.as_of or self.settings.today,
    historical=historical,  # 必须显式传，不能让 None 走 wants_historical 兜底
)
return {"results": [hit.as_result() for hit in result.hits]}
```

要点：

- 首轮只传 `as_of` 与 `historical`，不传 `window / year`——`WINDOW_BOOST` 会把“生效日落在
  查询窗内”的文档乘 1.8，会改变名次，没有必要；
- `as_of` 用 `timeparse._as_of()` 的语义（`min(窗口末日, today)`），不要再取 `max`；
- 不改 `tokenizer.py / index.py / retriever.py`：版本区间过滤已经在 `_eligible()` 里。

---

## 四、rebuild 记录

**真实环境**（`cd starter && make rebuild`）：

- 索引：35 篇文档 / 186 个片段 / 缓存键 `b2a54dd17a20`；
- 清洗：`kept_rows=18168`（销售 18086 / 退款 82）、`7_zero_amount=0`，与此前一致；
- 告警只有 README。

**fixture 重建**（`DATA_DIR=data`、`KB_DIR=fixtures/kb_version`、
`VAR_DIR=fixtures/kb_version/var`）：

- 索引：36 篇文档 / 192 个片段 / 缓存键 `0a76d2b3a925`；
- 告警只有 README；
- 缓存键包含文件 mtime（`index.content_key` 的组成），fixture 目录被重建过会变，
  不作为内容断言使用。

C-1 是服务层逻辑，理论上不必重建索引；按要求执行 rebuild，同时确认清洗与索引产物无异常。

---

## 五、version 题库复测

**服务**：`DATA_DIR=data`、`KB_DIR=fixtures/kb_version`、`VAR_DIR=fixtures/kb_version/var`，
端口 8018，mock 模式。`/api/health` 关键字段：

| 字段 | 值 |
|---|---|
| `kb_docs / kb_chunks` | 36 / 192 |
| `index_key` | `0a76d2b3a925` |
| `valid_sales_rows` | 18168 |

**逐题结果**（总分 5.00 / 6.00）：

| 题号 | 类别 | 得分 | 实际返回 |
|---|---|---|---|
| R2-V-MAY | retrieval | 1.00 | `["KB-012","KB-001","KB-010","KB-061","KB-060"]` |
| R2-V-JUN | retrieval | 1.00 | `["KB-050","KB-010","KB-023","KB-024","KB-001"]` |
| R2-V-JUL | retrieval | 1.00 | `["KB-061","KB-013","KB-001","KB-023","KB-011"]` |
| R2-V-NOW | retrieval | 1.00 | `["KB-090","KB-061","KB-001","KB-011","KB-060"]` |
| C2-V-JUL | version | 1.00 | 引用 KB-013，数字 24 |
| C2-V-JUN | version | 0.00 | 引用 `["KB-023","KB-010"]`，含“以……KB-023 为准”等 |

**报告与脚本**：

- `debug_log/report11_before_kb_version/report.json`、`report.md`，另存 `health.json`
  与真实索引快照 `index.json`；
- 运行脚本：`第二轮修复代码方案/fixtures/.run_logs/run_version_log11.sh`；
  未修改 `run_before_eval.sh`，避免覆盖 `report8_before_*` 基线。

---

## 六、与 before 基线逐项对照

| 题号 | report8_before（修复前） | report11（C-1 后） |
|---|---|---|
| R2-V-MAY | ❌ 无 KB-012：`["KB-090","KB-060","KB-001","KB-025","KB-011"]` | ✅ KB-012 第 1 |
| R2-V-JUN | ❌ 无 KB-010：`["KB-050","KB-011","KB-027","KB-023","KB-060"]` | ✅ KB-010 第 2 |
| R2-V-JUL | ❌ 无 KB-013：`["KB-061","KB-090","KB-001","KB-023","KB-060"]` | ✅ KB-013 第 2 |
| R2-V-NOW | ✅ KB-090 第 1 | ✅ 不变 |
| C2-V-JUL | ✅ 引用 KB-013 / 24 | ✅ 不变 |
| C2-V-JUN | ❌ 引用 KB-023、追加“KB-023 为准” | ❌ **仍红**（回答与修复前基本一致） |
| 总分 | 2.00 / 6.00 | **5.00 / 6.00** |

C2-V-JUN 的回答没有变化，符合预期：它走 `/api/chat` 的规划器链路（规划器本来就会给
`as_of`），C-1 改的是 `/api/retrieve` 的入口，不负责回答组装。

---

## 七、C2-V-JUN 为什么还红（需要 D）

当前回答（节选）：

```
KB-023《2026 年 618 活动方案》… 
KB-010《会员储值政策 v1》（2026-01-01 起生效，已废止，已由 KB-011 取代）：1. 单笔充值满 500 元，赠送 50 元。
两份文档口径不一致时，以生效日期更新的 KB-023 为准。
```

三个问题分别对应方案的三处修复：

1. **D-1（候选句过滤）**：问“充 500 送多少”期望的是数值，KB-023 的候选句里没有业务数值
   （日期先被剔除），应当被过滤掉；现在它仍被当成第一引用；
2. **D-2（版本链追加条件）**：只有两份引用都存在 `superseded_by` 链时才追加“以更新为准”；
   现在把活动通知 KB-023 也加进来，结论就错了；
3. **D-3（当时有效标注）**：KB-010 当前状态确实是“已废止”，但对“2026 年 6 月”的问句，
   应标注“当时有效、现行版为 KB-011”，而不是直接写“已废止，已由 KB-011 取代”。

D 完成后，C2-V-JUN 的断言应满足：`cite_all=[KB-010]`、`cite_none=[KB-011, KB-023]`、
`numbers_all=[50]`、`text_none=["KB-023 为准","已废止，已由KB-011取代"]`。
本轮不提前改 answerer / docfacts，保持 C-1 单独可验收。

---

## 八、真实数据与公开题不回归

- 公开题：`eval/run_eval.py --questions eval/public_questions.jsonl` **22/22**，
  日志在 `第二轮修复代码方案/fixtures/.run_logs/public_after_log11/`；
  health 快照为 35 篇 / 186 片段 / `b2a54dd17a20`、`valid_sales_rows=18168`；
- R01~R15 与修复前一致，说明“无时间词”的问句仍按 today 检索，没有被 C-1 改变；
- 索引缓存：fixture 跑前备份、跑后恢复，恢复后 md5 为
  `b556366a3a570e047291ede0a9806b37`；
- live 模式的 `search_kb` 也调用同一个 `service.retrieve()`，时间语义一并生效。

---

## 九、改动清单与未动目录

- 修改：`starter/kbqa/service.py`（仅 C-1，+20 / -2）；
- 新增：`debug_log/report11_before_kb_version/`（`report.json`、`report.md`、`health.json`、
  `index.json`）、`第二轮修复代码方案/fixtures/.run_logs/run_version_log11.sh` 与
  `public_after_log11.sh` 及其日志；
- 未修改：`eval/`、`data/`、`knowledge_base/`；`answerer.py`、`docfacts.py`、`tools.py`
  均未动，D 留待后续；
- 说明：A-1（`cleaning.py`）与 B-1（`loader.py`）已在前两轮落地，本轮 `git status`
  只显示 `service.py` 一处代码改动；
- 清理：`fixtures/kb_version/var/` 已删除（可由 rebuild 重新生成）；未遗留索引备份与 uvicorn 进程。


## 八、AI 用法

**用到的工具/手段**：
CodeBuddy、Qoder CN

**关键**：
1. 审核AI生成的修改方案，审核无误后允许AI修改；
2. 开始时 `.cache/index.json` 不存在，先跑真实 rebuild 生成并备份，再跑 fixture；
   运行脚本用 `trap` 在退出时恢复索引；


D 完成后复跑 version 题库，目标 6/6；再跑公开 22/22 确认无回归。复跑前把输出目录从
`report8_before_*` 改成新的 after 目录（或另存脚本），避免覆盖红色基线。
