# DEBUG_LOG6 — jieba 中文分词修复（P0）

修复日期：2026-12-08
修复人：（手动修复）
涉及文件：`starter/requirements.txt`、`starter/kbqa/tokenizer.py`

---

## Bug ⑨：tokenizer.py 空白切分导致中文 BM25 全 0

| 项 | 内容 |
|---|---|
| **现象** | 6 道中文检索题（R01/R04/R05/R11/R13/R15）BM25 原始分全 0，padded 按加载序霸榜 top-5。具体表现：<br>• R01「外卖订单多久内可以申请退款」→ BM25 top-5 分数全部 0.0<br>• R05「发票怎么开」→ 同上<br>• R11/R13/R15 全部中文题，同模式<br>• 9 道通过题恰好是 7 道 ASCII 锚点（poke/Super Souper/618/S04/S03/S05/500）+ 1 道别名整词（味噌拉面）+ 1 道 padded 幸运（净营业额） |
| **假设** | 用假设-排除法逐步锁定：<br>1. 一开始怀疑 loader 白名单漏了文件 → 否，Bug③修后 35 篇文档全在索引里<br>2. 怀疑 KB-003 别名词典没生效 → 否，_eligible 过滤全返回 None<br>3. 怀疑 MAX_CHUNKS_PER_DOC=1 限制 → 否，BM25 连排都排不上<br>4. **根因假设**：tokenize() 用 normalise(text).split() 纯空白切分，中文句子没有空格，整个 query 变成 1 个超长 token「外卖订单多久内可以申请退款」，chunk 里也没有这个长串，BM25 自然全 0 |
| **验证** | 对比 DEBUG_LOG5（修 Bug⑤⑥ 后 16/22）和本次（修 jieba P0 后 21/22）：<br><br>**分词效果验证**（步骤 3，最细粒度）<br>```<br>修改前 tokenize('外卖订单多久内可以申请退款') → ['外卖订单多久内可以申请退款']  # 1 个超长 token<br>修改后 tokenize('外卖订单多久内可以申请退款') → ['外卖', '订单', '多久', '内', '可以', '申请', '退款']  # 7 个独立 token ✅<br>修改前 tokenize('三文鱼poke') → ['三文鱼poke']<br>修改后 tokenize('三文鱼poke') → ['三文鱼', 'poke']  # jieba 自动正确切分 ✅<br>修改前 tokenize('Salmon HU-8842') → ['salmon', 'hu-8842']<br>修改后 tokenize('Salmon HU-8842') → ['salmon', 'hu-8842']  # 完全一致 ✅<br>```<br><br>**6 道失败题验收**（步骤 6，直接调 Python API）<br>```<br>✅ R01: BM25全0=False, gold_in_top5=True<br>❌ R04: BM25全0=False, gold_in_top5=False  ← 唯一未解<br>✅ R05: BM25全0=False, gold_in_top5=True<br>✅ R11: BM25全0=False, gold_in_top5=True<br>✅ R13: BM25全0=False, gold_in_top5=True<br>✅ R15: BM25全0=False, gold_in_top5=True<br>结果：5/6 通过（唯一失败 R04）<br>```<br><br>**完整公开评测**（HTTP 级别）<br>```<br>DEBUG_LOG5（修 Bug⑤⑥）: 16/22 — M 6/6, R 9/15, H 1/1<br>本次（修 jieba P0）   : 21/22 — M 6/6, R 14/15, H 1/1<br>检索 R: 9/15 → 14/15（+5 题）<br>```<br>新增通过的 5 题：R01/R05/R11/R13/R15。仅 R04（KB-022 纯英文邮件）仍未过——属于跨语言桥接问题，BM25 分已非零但不够高。<br><br>**health 指标不变**（防回归）<br>```<br>kb_docs=35, kb_chunks=186  ← 与修前一致 ✅<br>index_key 从 d57750abb040 变为 b2a54dd17a20  ← 分词版本号 bump 触发重建 ✅<br>```<br><br>**pytest**<br>```<br>tests/: 17 passed ✅<br>eval/tests/: 106 passed, 36 subtests passed ✅<br>```<br>9 道原已通过的检索题（尤其 7 道 ASCII 锚点题）全部保持通过，零回退。 |
| **根因** | `starter/kbqa/tokenizer.py` 第 20-22 行 `tokenize()` 函数：<br>```python<br>def tokenize(text: str) -> list[str]:<br>    """按空白切词，直接喂给 BM25。"""<br>    return normalise(text).split()  # ← 中文句子无空格，整个变成 1 个 token<br>```<br>这是 whitespace tokenizer，不是中文分词器。中文查询「外卖订单多久内可以申请退款」经 normalise() 后还是同一个长串，split() 产出 1 个元素的列表。索引侧同样用这个 tokenize 切 chunk，自然没有任何 chunk 的 token 与之匹配，BM25 全 0。而英文查询（如「beef poke」）恰好有空格，ASCII 锚点题全靠运气过。 |
| **修复** | 1. `requirements.txt` 新增 `jieba` 依赖；<br>2. `tokenizer.py` 引入 jieba + re，新增 `_SEGMENT_RE` 正则和 `_is_cjk()` 辅助函数；<br>3. `tokenize()` 重写：CJK 片段走 jieba.cut 做语义分词，ASCII/数字片段整词保留；<br>4. `TOKENIZER_VERSION` 从 "tokenizer-2" → "tokenizer-3"，触发 index.py content_key 变化，索引自动重建；<br>5. rebuild 后 kb_docs=35、kb_chunks=186 不变，index_key 变化确认缓存失效。<br><br>**修改文件**：<br>• `starter/requirements.txt` L1-5（加一行 jieba）<br>• `starter/kbqa/tokenizer.py` 全文（34 行 → 51 行）<br><br>（git 待提交） |
| **回归测试** | 三层递进验证，全部通过：<br><br>**层级 1：分词单元测试**（改完代码立刻跑，粒度最细）<br>```<br>python3 -c "from kbqa.tokenizer import tokenize; ..."<br>预期：中文正常语义分词、ASCII 锚点不变、中英混合正确切分<br>实测：全部符合 ✅<br>```<br><br>**层级 2：Python API 检索验收**（rebuild 后直接调 Retriever，粒度中等）<br>```<br>6 道失败题，BM25 全 0 → 全 False<br>5/6 gold_in_top5=True<br>```<br>修前：全部 BM25 全 0，全部 gold_in_top5=False<br>修后：全部 BM25 非零，5/6 gold_in_top5=True ✅<br><br>**层级 3：完整 pytest + HTTP 公开评测**（粒度最粗）<br>```<br>pytest tests/: 17 passed（修前 17 passed，零回退）✅<br>pytest eval/tests/: 106 passed + 36 subtests ✅<br>公开评测: 21/22（修前 16/22，+5）✅<br>  metrics 6/6 保持  ✅<br>  retrieval 14/15（修前 9/15，+5）✅<br>  health 1/1 保持  ✅<br>``` |

**修改前代码（tokenizer.py 核心）：**
```python
TOKENIZER_VERSION = "tokenizer-2"

def tokenize(text: str) -> list[str]:
    """按空白切词，直接喂给 BM25。"""
    return normalise(text).split()
```

**修改后代码（tokenizer.py 核心）：**
```python
import re
import jieba

TOKENIZER_VERSION = "tokenizer-3"

_SEGMENT_RE = re.compile(r"[\u3400-\u9fff]+|[a-z0-9]+(?:[-./][a-z0-9]+)*")

def _is_cjk(segment: str) -> bool:
    return bool(segment) and "\u3400" <= segment[0] <= "\u9fff"

def tokenize(text: str) -> list[str]:
    """中文用 jieba 切词、英文与数字整词保留，直接喂给 BM25。"""
    tokens: list[str] = []
    for segment in _SEGMENT_RE.findall(normalise(text)):
        if _is_cjk(segment):
            tokens.extend(jieba.cut(segment))
        else:
            tokens.append(segment)
    return [token for token in tokens if token]
```

**requirements.txt 修改：**
```diff
 fastapi
 uvicorn
 httpx
 pytest
+jieba
```

---

## 修复后评测结果对比（与 DEBUG_LOG5）

| 阶段 | 总分 | 指标 M | 检索 R | 健康 H | 关键变化 |
|------|------|--------|--------|--------|---------|
| DEBUG_LOG5（修 Bug⑤⑥） | 16/22 (72.7%) | 6/6 | 9/15 | 1/1 | 指标接口全过 |
| **DEBUG_LOG6（修 jieba P0）** | **21/22 (95.5%)** | **6/6** | **14/15** | **1/1** | **检索 +5 题，BM25 全 0 根因消除** |

### 检索质量明细（R 14/15）

| 题号 | 金标文档 | 修前（DEBUG_LOG5） | 修后（本次） | 分类 |
|------|---------|---------|---------|------|
| R01 | KB-013 | ❌ top-5 无 | ✅ top-1 | 中文 BM25 修复 |
| R02 | — | ✅ | ✅ | ASCII 锚点（poke） |
| R03 | — | ✅ | ✅ | ASCII 锚点（Super Souper） |
| R04 | KB-022 | ❌ | ❌（BM25 已非零但不够高） | **跨语言桥接，需 P2** |
| R05 | KB-061 | ❌ top-5 无 | ✅ top-1 | 中文 BM25 修复 |
| R06 | — | ✅ | ✅ | ASCII 锚点（618） |
| R07 | — | ✅ | ✅ | ASCII 锚点（S04） |
| R08 | — | ✅ | ✅ | ASCII 锚点（S03） |
| R09 | — | ✅ | ✅ | 别名整词（味噌拉面） |
| R10 | — | ✅ | ✅ | ASCII 锚点（500） |
| R11 | KB-028 | ❌ top-5 无 | ✅ top-1 | 中文 BM25 修复 |
| R12 | — | ✅ | ✅ | ASCII 锚点（S05） |
| R13 | KB-026/KB-053 | ❌ top-5 无 | ✅ top-1/top-2 | 中文 BM25 修复 |
| R14 | — | ✅ | ✅ | ASCII 锚点 |
| R15 | KB-014 | ❌ top-5 无 | ✅ top-1 | 中文 BM25 修复 |

**变化：9/15 → 14/15，新增通过 R01/R05/R11/R13/R15（5 道中文 BM25 修复）**

### 唯一未解：R04

R04 查询「三文鱼那次断供供应商赔了多少钱」，金标 KB-022 是纯英文邮件（Salmon、HU-8842、credit note）。jieba 修后 BM25 已从全 0 变成非零（index_key 变化确认新 tokenizer 已生效），但 KB-022 未进入 top-5。

下一步需查 aliases.distinctive_tokens() 是否正确把 canonical「三文鱼poke」注入到 KB-022 的 tokens 里（index.py:71-81）。如果注入正常但分数仍不够，需要跨语言桥接补丁——按"代码进阶修复方案一（融合后）.txt"P2 执行。

### 完整评测快照

- `debug_log/report_after_bug1_2.md/.json`（修 Bug①② 后，7/22）
- `debug_log/report_after_bug3_4.md/.json`（修 Bug③④ 后，11/22）
- `debug_log/report_after_bug7.md/.json`（修 Bug⑦ 后，13/22）
- `debug_log/report_after_bug8.md/.json`（修 Bug⑧ 后，14/22）
- `debug_log/report_after_bug5_6.md/.json`（修 Bug⑤⑥ 后，16/22）
- **`debug_log/report_after_p0_jieba.md/.json`（修 jieba P0 后，21/22）** ✨

---

AI使用：
用了Trae和CodeBuddy，AI生成修复方案并与方案二对比后选定实现，我对修复方案进行判断是否合理并给AI提示进行改进"的表述。
