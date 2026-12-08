# DEBUG_LOG2 — Bug ③ + Bug ④ 修复记录

修复日期：2026-12-08
修复人：（手动修复）
涉及文件：`starter/kbqa/loader.py`、`starter/kbqa/index.py`

---

## Bug ③：loader.py SUPPORTED_SUFFIXES 只支持 .md / .markdown

| 项 | 内容 |
|---|---|
| **现象** | R03 期望金标文档 KB-062（.txt）、R04 期望 KB-022（.txt）、R05 期望 KB-061（.html）——这三题的金标文档永远不在 top-5。修 Bug①② 后 rebuild 输出"索引完成：32 篇文档"，但 knowledge_base 目录实际有 36 个文件（33 个 .md + 2 个 .txt + 1 个 .html，含 README.md），应该能加载 35 篇（去掉 README.md）。差的 3 篇正好是那三个非 .md 文件。 |
| **假设** | 一开始怀疑是 loader.py 内部某处路径错误。但直接用 `find knowledge_base -type f` 列出所有文件后，发现后缀只有 .md/.txt/.html 三种。再看 loader.py 第 13 行 `SUPPORTED_SUFFIXES = {".md", ".markdown"}`——白名单根本没有 .txt 和 .html！但第 225-226 行的 `fmt` 字典里明明有 txt 和 html 的解析逻辑——是白名单把它们挡在门外了。 |
| **验证** | rebuild 输出关键数字对比（修前 → 修后）：<br>• 修 Bug①② 后：**32 篇文档**（loader 跳过 .txt/.html）<br>• 修 Bug③ 后：**35 篇文档**（KB-022.txt、KB-062.txt、KB-061.html 全进来了）<br>• 差异 = +3 篇，正好是 knowledge_base 里那三个非 .md 的文档<br>• 对比 `log/首次公开测评结果/report.md`、`debug_log/report_after_bug1_2.md`、`debug_log/report_after_bug3_4.md`：health 接口里的 `kb_chunks` 从 32 跃升到 186（Bug④ 同时修复的效果），检索题 R03 从 0→1（KB-062 进索引了） |
| **根因** | `starter/kbqa/loader.py` 第 13 行，`SUPPORTED_SUFFIXES` 白名单过时，只有 `.md` 和 `.markdown`。knowledge_base 目录实际有 KB-022.txt、KB-062.txt、KB-061.html 三个文件。loader.py 内部已有 txt 和 html 的解析逻辑（`fmt` 字典），只是白名单没更新。 |
| **修复** | `SUPPORTED_SUFFIXES = {".md", ".markdown"}` → `SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt", ".html", ".htm"}`。修改文件：`starter/kbqa/loader.py` L13。（git 待提交） |
| **回归测试** | 当前 `starter/tests/` 和 `eval/tests/` 没有针对 SUPPORTED_SUFFIXES 的单元测试。手动验证方式：<br>1. 检查 rebuild 输出"索引完成：X 篇文档"——修前 32，修后 35<br>2. 检查 health 接口 `kb_warnings` 不应新增其他跳过告警<br>3. 检索题 R03（KB-062）、R04（KB-022）、R05（KB-061）应至少有一个进入 top-5 |

**修改前代码：**
```python
SUPPORTED_SUFFIXES = {".md", ".markdown"}
```

**修改后代码：**
```python
SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt", ".html", ".htm"}
```

---

## Bug ④：index.py 用 doc_id 做字典 key 导致每篇文档只剩最后 1 个 chunk

| 项 | 内容 |
|---|---|
| **现象** | 修 Bug③ 后 loader 能加载 35 篇文档，但 BM25 索引只有 35 个 chunk（health 里 `kb_chunks: 32`，和 docs 数相等）。正常一篇文档切几段应该有几十段甚至上百段——35 篇文档只产生 35 个 chunk，说明每篇文档的 chunk 被压成了 1 个。检索题 R01、R02、R08、R10、R11、R15 等即使金标文档在 loader 里，BM25 排名也上不去——因为 chunk 太少，词频稀疏。 |
| **假设** | 一开始怀疑 chunker 切分逻辑有问题，直接跑了 `chunk_documents(documents)` 看返回——确实有 186 个 chunk，每篇文档平均 5.3 段。那问题一定在 chunk_documents 返回之后的处理代码。看 index.py 第 172 行 `list({chunk.doc_id: chunk for chunk in chunk_documents(documents)}.values())`——**用 doc_id 做字典 key**！一篇文档有 5 个 chunk，字典只会保留最后一个 doc_id，前 4 个全丢了。 |
| **验证** | rebuild 输出关键数字对比：<br>• 修 Bug①② 后：32 篇文档，**32 个片段**（每文档 1 段，因为 Bug③ 还没修所以是 32 不是 35）<br>• 修 Bug③④ 后：35 篇文档，**186 个片段**（35 × 5.3 = 186）<br>• 差异：chunks 从 32→186（+154，81% 丢失率被修复）<br>• 对比三份 report.md：检索题通过数从 5/15 升到 **9/15**（R02、R08、R10 新通过），总分从 7/22 升到 **11/22** |
| **根因** | `starter/kbqa/index.py` 第 172 行，`chunks = list({chunk.doc_id: chunk for chunk in chunk_documents(documents)}.values())`。字典 key 用了 `chunk.doc_id`，但一篇文档有多个 chunk，doc_id 不是唯一标识——chunk 本身才有独立的 chunk_id。Python 字典 key 重复时后面的覆盖前面的，导致每文档只剩最后一个 chunk。 |
| **修复** | 直接用 `list(chunk_documents(documents))`，去掉字典去重。chunk_documents() 返回的本身就是正确的列表，不需要再去重。修改文件：`starter/kbqa/index.py` L172。（git 待提交） |
| **回归测试** | 当前没有针对 chunk 数量的单元测试。手动验证方式：<br>1. rebuild 输出"索引完成：X 篇文档，Y 个片段"——修前 Y=X（每文档 1 段），修后 Y ≥ 3X（每文档平均 3+ 段）<br>2. BM25Index.chunks 的长度应等于 chunk_documents(documents) 的返回长度<br>3. 检索 top-5 结果应包含来自同一文档的多个 chunk（如果查询词多次出现） |

**修改前代码：**
```python
chunks = list({chunk.doc_id: chunk for chunk in chunk_documents(documents)}.values())
```

**修改后代码：**
```python
chunks = list(chunk_documents(documents))
```

---

## 修复后评测结果

运行 `python3 eval/run_eval.py --base-url http://localhost:8000 --questions eval/public_questions.jsonl`

| 对比项 | 基线 | 修 Bug①② 后 | 修 Bug③④ 后 | 变化 |
|--------|------|-------------|-------------|------|
| **总分** | 7/22 (31.8%) | 7/22 (31.8%) | **11/22 (50.0%)** | **+4** |
| index_key | 8651fac326e2 | d57750abb040 | d57750abb040 | 稳定（Bug①② 生效） |
| **kb_docs（loader 加载）** | 32 | 32 | **35** | +3（KB-022/061/062 进来了） |
| **kb_chunks** | 25（health 报告） | 32 | **186** | **+154**（字典覆盖修复） |
| valid_sales_rows | 17839 | 17839 | 17839 | 不变（Bug⑦ 未修） |
| 检索通过 | 5/15 | 5/15 | **9/15** | **+4** |
| 指标通过 | 2/6 | 2/6 | 2/6 | 不变（Bug⑤⑥ 未修） |
| 健康通过 | 0/1 | 0/1 | 0/1 | 不变（Bug⑦⑧ 未修） |

### 检索题逐题变化（15 题）

| 题号 | 基线 | 修①②后 | 修③④后 | 变化原因 |
|------|------|--------|--------|---------|
| R01 | 0 | 0 | 0 | KB-013 在 loader 里但 BM25 排不上（需进一步排查） |
| **R02** | 0 | 0 | **1** | ✅ chunk 不再被覆盖，KB-040 排名上来了 |
| **R03** | 0 | 0 | **1** | ✅ Bug③：KB-062.txt 被 loader 加载进索引 |
| R04 | 0 | 0 | 0 | KB-022.txt 已进索引但排不上（需进一步排查） |
| R05 | 0 | 0 | 0 | KB-061.html 已进索引但排不上（需进一步排查） |
| R06 | 1 | 1 | 1 | 本来就过 |
| R07 | 1 | 1 | 1 | 本来就过 |
| **R08** | 0 | 0 | **1** | ✅ chunk 不再被覆盖，KB-011 排名上来了 |
| R09 | 1 | 1 | 1 | 本来就过 |
| **R10** | 0 | 0 | **1** | ✅ chunk 不再被覆盖，KB-029 排名上来了 |
| R11 | 0 | 0 | 0 | KB-028 在 loader 里但 BM25 排不上 |
| R12 | 1 | 1 | 1 | 本来就过 |
| R13 | 0 | 0 | 0 | 两个金标 KB-026/KB-053 都排不上 |
| R14 | 1 | 1 | 1 | 本来就过 |
| R15 | 0 | 0 | 0 | KB-014 在 loader 里但 BM25 排不上 |

### 剩余未通过检索题分析（R01/R04/R05/R11/R13/R15 共 6 题）

这些题的金标文档**已经在 loader 里**（35 篇全进来了）、**chunk 数量也够**（186 段），但 BM25 排名还是上不去。可能原因：
1. 金标文档本身内容少，切分后只有 1-2 段，词频不够
2. 其他文档（如 KB-001/003/020/021/023 这五个"常驻"）内容太长，BM25 词频被它们淹没
3. BM25 本身的参数（K1=1.5, B=0.75）需要调整
4. 查询词和金标文档的用词不完全匹配（词表问题）

这不是 Bug③④ 能解决的问题——需要在所有根因 bug 修完后，作为检索算法调优来处理。

完整评测报告见：
- 修复前（基线）：`log/首次公开测评结果/report.md`、`log/首次公开测评结果/report.json`
- 修 Bug①② 后：`debug_log/report_after_bug1_2.md`、`debug_log/report_after_bug1_2.json`
- **修 Bug③④ 后**：`debug_log/report_after_bug3_4.md`、`debug_log/report_after_bug3_4.json`

AI使用：
用了Trae和Amazon工具，AI生成修复方案，我对修复方案进行判断是否合理并给AI提示进行改进”的表述。

