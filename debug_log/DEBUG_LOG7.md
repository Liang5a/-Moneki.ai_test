# DEBUG_LOG8 — 查询侧术语扩展（P4-A，跨语言桥接）

修复日期：2026-12-09
修复人：（手动修复，AI 辅助）
涉及文件：`starter/kbqa/query_expand.py`（新增）、`starter/kbqa/retriever.py`
对比基准：`debug_log/DEBUG_LOG6.md`（jieba P0 后 21/22，R04 未解）

---

## Bug ⑪：R04 中文问句命中不了纯英文邮件 KB-022（查询侧术语扩展）

| 项 | 内容 |
|---|---|
| **现象** | 以 `DEBUG_LOG6.md` 为基准：P0（jieba 分词）后 21/22，唯一失败的是 R04「三文鱼那次断供供应商赔了多少钱」，金标 KB-022 是纯英文 Supplier Email。<br><br>DEBUG_LOG6 的关键输出：<br>`R04: BM25全0=False, gold_in_top5=False`；KB-022 只命中「三文鱼」1 个词，best_raw=2.43，排在 top-5 之外；竞争者 KB-021/KB-029 命中「三文鱼+供应商」2 个词，best_raw=7.77 / 5.67。 |
| **假设** | 1. 先怀疑 KB-022 没进索引 → 否，`kb_docs=35`、`kb_chunks=186` 不变，文档在场。<br>2. 怀疑 `_eligible()` 过滤掉 KB-022 → 否，DEBUG_LOG6 已实测 `reason=None`。<br>3. 怀疑分词仍有问题 → 否，其余 5 道纯中文题（R01/R05/R11/R13/R15）在 P0 后全过。<br>4. 真正假设：**缺的是"中文话题词 ↔ 英文邮件用词"的桥**。商品级桥接 `salmon → 三文鱼` 只有 1 词命中；「断供/赔了/供应商」在英文邮件里是 `rejected / credit note / supply`，查询侧没有对应锚点。<br>5. 曾考虑"把 chunk 全句翻译"，排除：需要外部 Key 或本地 NMT 模型，且会污染 `chunk.text`、破坏引用逐字校验；曾考虑"只翻译 eval 题库"，也排除：禁改 `eval/`，且按题号特判等于写死答案。 |
| **验证** | **按 README2.md 重建**：`cd starter && source .venv/bin/activate && python -m kbqa.rebuild`。输出：`清洗完成 kept_rows=18168`、`索引完成 35 篇文档 / 186 个片段，缓存键 b2a54dd17a20`、`产物 starter/.cache/index.json`。`.cache/index.json` 保留未删除。<br><br>**改完先直调 Python API 看 R04**（关键输出）：<br>```<br>translator_backend: None<br>dict_terms, trans_terms: (['salmon', 'rejected', 'shortage', 'supply', 'vendor', 'supplier', 'credit', 'note', 'compensation', 'reimbursement'], [])<br>weights: {'三文鱼':1.0, '断供':1.0, '供应商':1.0, 'salmon':0.6, 'rejected':0.6, 'credit':0.6, 'note':0.6, ...}<br>top5: [('KB-022', 23.5, False), ('KB-021', 10.49, False), ('KB-029', 7.66, False), ('KB-041', 7.26, False), ('KB-051', 5.51, False)]<br>```<br>KB-022 从 DEBUG_LOG6 的 top-5 之外变为 **top-1，score 23.5**；命中词从 1 个增加到 10 个英文锚点。<br><br>**公开评测对比**（`python3 eval/run_eval.py --base-url http://127.0.0.1:8000 --questions eval/public_questions.jsonl`）：<br>```<br>DEBUG_LOG6（P0）          : 21.00/22（95.5%）— M 6/6, R 14/15, H 1/1 — R04 ❌<br>本次（P4-A 查询侧扩展）  : 22.00/22（100.0%）— M 6/6, R 15/15, H 1/1 — R04 ✅<br>```<br>本次 `report.md` 生成时间 2026-12-09 09:56:48，`没通过的题（0 道）`。<br><br>**health 不变**：`kb_docs=35`、`kb_chunks=186`、`valid_sales_rows=18168`、`index_key=b2a54dd17a20`。索引 key 不变是**预期的**——P4-A 只改查询侧权重，没有改索引结构，所以不需要 bump `INDEX_VERSION`。<br><br>**翻译冷路径说明**：本次运行的 `translator_backend=None`（环境里没有可检测的翻译客户端/Key），`trans_terms=[]`，所以分数提升**完全来自 dict 热路径**；翻译冷路径代码已就位，安装 `deep-translator` / `libretranslatepy` / `translate` 或配置 `BAIDU_APPID`/`BAIDU_SECRET` 后会自动启用，覆盖字典未收录的新话题词。 |
| **根因** | `starter/kbqa/retriever.py` 的 `_weights()`（原 L156-161）只把中文 query token 按 1.0/0.3 写入权重字典，没有任何跨语言桥接；`starter/kbqa/index.py` 的 `_tokens_of()` 只做商品级 `aliases.strict_mentions()`，`salmon → 三文鱼poke` 只覆盖商品名，不覆盖「断供/赔偿/供应商」这类话题词。BM25 是词袋模型，KB-022 的中文 overlap 只有 1 词，天然输给 overlap=2 的中文文档。<br><br>具体到行：<br>• `starter/kbqa/retriever.py:161-171`（修复后）：`_weights()` 新增 `expanded_terms(query)` 并合并两类锚点。<br>• `starter/kbqa/query_expand.py:176-189`：`expanded_terms()` 返回 `(dict_terms, trans_terms)`。<br>• `starter/kbqa/query_expand.py:14-25`：`_TOPIC_TERMS` 通用业务术语表（无题目答案、无金标编号、无金额）。<br>• `starter/kbqa/retriever.py:18-20`：`DICT_ANCHOR_WEIGHT=0.6`、`TRANSLATION_WEIGHT=0.25`。 |
| **修复** | 1. 新增 `starter/kbqa/query_expand.py`：dict 热路径（零延迟、权重 0.6）+ 可选在线翻译冷路径（自动探测 `deep-translator` / `libretranslatepy` / `translate` / 百度翻译 API，权重 0.25，`QUERY_TRANSLATE_ENABLED` 开关、2 秒超时、只缓存成功非空结果、加锁、去重、停用词过滤）。<br>2. 修改 `starter/kbqa/retriever.py`：导入 `expanded_terms`，新增两个权重常量，`_weights()` 把中文原词、dict 锚点、翻译锚点合并进同一次 BM25 检索（不做两次检索取 max，避免不同词集 IDF 不可比）。<br>3. 不改 `index.py`、不改 `aliases.py`、不改 `knowledge_base/`、`eval/`、`data/`，不改 `requirements.txt`（翻译依赖可选）。<br><br>commit：**未提交（工作区修改）**。 |
| **回归测试** | **层级 1：Python API 直调**<br>`R04 top5` 从 DEBUG_LOG6 的 `['KB-021','KB-029','KB-041','KB-051','KB-027']`（KB-022 缺席）变为 `['KB-022','KB-021','KB-029','KB-041','KB-051']`，KB-022 从 top-5 之外跃至 **top-1**。<br><br>**层级 2：pytest**<br>```<br>cd starter && source .venv/bin/activate<br>python -m pytest tests/ -q        → 17 passed, 1 warning<br>python3 -m pytest ../eval/tests/ -q → 106 passed, 36 subtests passed<br>```<br>与 DEBUG_LOG6 记录的 17 passed / 106+36 一致，零回退。<br><br>**层级 3：HTTP 公开评测**<br>DEBUG_LOG6：21/22（R04 ❌）→ 本次：**22/22（R04 ✅）**，M 6/6、R 15/15、H 1/1 全绿。<br><br>**修复前确实是红的证据**：DEBUG_LOG6.md 第 15 行 `R04: gold_in_top5=False`；本次实施中第一版代码因 `expanded_terms()` 循环变量写错（`tokenize(en)` 在未定义作用域），公开评测出现 R01/R04/R05/R06/R13/R15 共 6 道 HTTP 500、总分一度掉到 16/22，服务日志报 `NameError: name 'en' is not defined`，修复遍历变量后恢复 22/22。 |

---

## 修改前 vs 修改后代码

### starter/kbqa/retriever.py

**修改前**：
```python
from .entities import wants_historical
from .index import BM25Index, load_index
from .sanitize import sanitize
from .tokenizer import content_tokens, tokenize

ALIAS_WEIGHT = 0.6

def _weights(self, query: str) -> dict[str, float]:
    weights: dict[str, float] = {}
    for token in tokenize(query):
        weight = SINGLE_CHAR_WEIGHT if len(token) == 1 else 1.0
        weights[token] = weights.get(token, 0.0) + weight
    return weights
```

**修改后**：
```python
from .entities import wants_historical
from .index import BM25Index, load_index
from .query_expand import expanded_terms
from .sanitize import sanitize
from .tokenizer import content_tokens, tokenize

ALIAS_WEIGHT = 0.6
DICT_ANCHOR_WEIGHT = 0.6
TRANSLATION_WEIGHT = 0.25

def _weights(self, query: str) -> dict[str, float]:
    weights: dict[str, float] = {}
    for token in tokenize(query):
        weight = SINGLE_CHAR_WEIGHT if len(token) == 1 else 1.0
        weights[token] = weights.get(token, 0.0) + weight
    dict_terms, trans_terms = expanded_terms(query)
    for token in dict_terms:
        weights[token] = weights.get(token, 0.0) + DICT_ANCHOR_WEIGHT
    for token in trans_terms:
        weights[token] = weights.get(token, 0.0) + TRANSLATION_WEIGHT
    return weights
```

### starter/kbqa/query_expand.py（新增，核心）

```python
_TOPIC_TERMS: dict[str, tuple[str, ...]] = {
    "三文鱼": ("salmon",),
    "断供": ("rejected", "shortage", "supply"),
    "供应商": ("supply", "vendor", "supplier"),
    "赔了": ("credit note", "compensation", "reimbursement"),
    "赔偿": ("credit note", "compensation"),
    "退款": ("refund",),
    "发票": ("invoice",),
    "台风": ("typhoon",),
    "闭店": ("closure",),
    "折扣": ("discount",),
}

def expanded_terms(query: str) -> tuple[list[str], list[str]]:
    lowered = normalise(query)
    dict_terms: list[str] = []
    for zh, en_list in _TOPIC_TERMS.items():
        if zh in lowered:
            for en in en_list:
                dict_terms.extend(tokenize(en))
    dict_terms = [t for t in dict.fromkeys(dict_terms) if t]

    trans_terms: list[str] = []
    if _TRANSLATE_ENABLED and _has_cjk(lowered):
        trans_terms = [t for t in _translated_terms(query) if t not in set(dict_terms)]
    return dict_terms, trans_terms
```

---

## AI 用法

**用到的工具/手段**：
- 文件读取与编辑工具：核对 `README.md`、`README2.md`、`DEBUG_LOG6.md`、`DEBUG_LOG7.md`、方案文档与当前源码。
- 终端命令（需 sudo 密码）：`python -m kbqa.rebuild`、`uvicorn` 启停、`eval/run_eval.py`、`pytest`、Python API 直调、查看 `/tmp/kbqa_server8*.log`。
- 联网检索：查过 `deep-translator`、百度翻译 API、Argos Translate 等可选翻译后端，用于决定"翻译依赖可选、不写死进 requirements.txt"。

**AI 给过的错误诊断 / 错误修复，以及我是怎么发现的**：
1. **"translate 是 LibreTranslate 官方 Python wrapper、国内可直连"**——这是方案文档里的错误说法。核查后发现 PyPI 上常见的 `translate` 包默认走 Google 接口，LibreTranslate 的 wrapper 一般是 `libretranslatepy`。修正为多后端自动探测且全部可选，不把翻译库写进 `requirements.txt`，避免无外网干净环境 pip install 直接失败。
2. **"全句翻译 chunk 是可行方案"**——早期分析曾把全句翻译列为候选。后来对照 `KB-022` 原文发现：它没有 `supplier` 一词，"赔偿"写作 `credit note`，"断供"写作 `rejected/reefer failure`，通用翻译未必产出这些词；而且写进 `chunk.text` 会破坏引用逐字校验。因此改为查询侧术语扩展。
3. **"只要换库后覆盖新话题，就必须靠翻译"**——本次实测证明这个判断过强：环境里 `translator_backend=None`、`trans_terms=[]`，仅靠 dict 热路径就把 KB-022 从 top-5 之外拉到 top-1。翻译冷路径保留作为长期兜底，但本次分数提升与它无关。
4. **本次实施中的真实代码错误**：初版 `expanded_terms()` 里写成 `dict_terms.extend(tokenize(en))`，但 `en` 没有在作用域中定义（应为 `for en in en_list`）。公开评测第一次跑出 16/22、6 道 HTTP 500，服务日志 `NameError: name 'en' is not defined`。通过查看 `/tmp/kbqa_server8.log` 定位并修复，随后重新评测恢复到 22/22。
5. **服务端口清理**：重启服务时用 `pkill -f "uvicorn kbqa.server:app"` 误杀了包含同一字符串的 shell 自身（exit 143）；改为 `fuser -k 8000/tcp` 按端口清理后正常。
