# DEBUG_LOG4 — Bug ⑧ 修复记录

修复日期：2026-12-08
修复人：（手动修复）
涉及文件：`starter/kbqa/service.py`

---

## Bug ⑧：`service.py` 健康检查 `kb_docs` 把 README.md 算进文档数

| 项 | 内容 |
|---|---|
| **现象** | N01 健康检查要求 `kb_docs=35 AND valid_sales_rows=18168` 同时满足。修 Bug⑦ 后 `valid_sales_rows` 已达 18168 ✅，但 `kb_docs` 始终是 **36**，差 1 个。knowledge_base 目录里有 36 个文件（35 个知识库文档 + 1 个 README.md），但 loader.py 已经跳过了 README.md——rebuild 输出"索引完成：35 篇文档"，health 接口却报告 36。 |
| **假设** | 健康检查接口的 `kb_docs` 不是从索引取的，而是直接数目录文件。看 service.py 第 70 行：`sum(1 for path in self.settings.kb_dir.rglob("*") if path.is_file())`——用 `rglob` 数目录下所有文件，把 README.md 也算进去了。更根本的问题：即使以后 knowledge_base 里多放了一些非文档文件（比如 .tmp、.bak），这些也不该被算进去。真正准确的数字应该来自 loader 实际加载了多少文档。 |
| **验证** | 对比 DEBUG_LOG3 和本次评测的 health 接口关键值：<br>• 修前（DEBUG_LOG3）：`kb_docs: 36`，`valid_sales_rows: 18168` → N01=0<br>• 修 Bug⑧ 后：`kb_docs: 35`，`valid_sales_rows: 18168` → **N01=1 ✅**<br>• 两个条件同时满足，健康检查通过<br>• `kb_docs: 35` 与 rebuild 输出"索引完成：35 篇文档"完全一致 |
| **根因** | `starter/kbqa/service.py` 第 70 行，`health()` 方法里 `kb_docs` 的计算方式是 `rglob` 数目录文件，而不是从索引对象取。契约要求 `kb_docs` 是"实际进入索引的文档数"——只有通过 `load_knowledge_base()` 成功加载并构建 Document 的才算。`len(self.index.docs_meta)` 就是 build_index() 里 loader 加载后得到的文档集合，天然排除 README.md 和任何被 SUPPORTED_SUFFIXES 跳过的文件。 |
| **修复** | `"kb_docs": sum(1 for path in self.settings.kb_dir.rglob("*") if path.is_file())` → `"kb_docs": len(self.index.docs_meta)`。修改文件：`starter/kbqa/service.py` L70。（git 待提交） |
| **回归测试** | 当前没有针对 kb_docs 的单元测试。手动验证方式：<br>1. 健康接口 `kb_docs` 应等于 rebuild 输出的"索引完成：X 篇文档"中的 X<br>2. 在 knowledge_base 下添加一个非文档文件（如 .tmp），rebuild 后 `kb_docs` 不应增加<br>3. 临时把 README.md 改名成 README_KB-000.md（让它带上 KB 编号被 loader 加载），此时 `kb_docs` 会变成 36——但这是预期行为，因为 loader 真的加载了它 |

**修改前代码：**
```python
"kb_docs": sum(1 for path in self.settings.kb_dir.rglob("*") if path.is_file()),
```

**修改后代码：**
```python
"kb_docs": len(self.index.docs_meta),
```

---

## 修复后评测结果

运行 `python3 eval/run_eval.py --base-url http://localhost:8000 --questions eval/public_questions.jsonl`

### 五阶段总分走势（含本次）

| 阶段 | 总分 | 指标 M | 检索 R | 健康 H | 关键变化 |
|------|------|--------|--------|--------|---------|
| 基线 | 7/22 (31.8%) | 2/6 | 5/15 | 0/1 | — |
| 修 Bug①② | 7/22 (31.8%) | 2/6 | 5/15 | 0/1 | 缓存契约修复，缓存键变化 |
| 修 Bug③④ | 11/22 (50.0%) | 2/6 | **9/15** | 0/1 | loader +154 chunks |
| 修 Bug⑦ | 13/22 (59.1%) | **4/6** | 9/15 | 0/1 | cleaning +329 行恢复 |
| **修 Bug⑧（当前）** | **14/22 (63.6%)** | 4/6 | 9/15 | **1/1** | **N01 健康检查首次通过 ✅** |

### 健康检查 N01 逐阶段详情

N01 题目要求同时满足两个条件：`kb_docs=35` AND `valid_sales_rows=18168`

| 阶段 | kb_docs | valid_sales_rows | N01 结果 | 哪个 bug 修的 |
|------|---------|-----------------|---------|-------------|
| 基线 | 36 | 17839 | 0 | — |
| 修①② | 36 | 17839 | 0 | — |
| 修③④ | 36 | 17839 | 0 | — |
| 修⑦ | 36 | **18168** | 0 | ✅ 解决第二个条件 |
| **修⑧** | **35** | **18168** | **1** | ✅ 解决第一个条件 |

两个条件**必须同时满足**，N01 才通过。Bug⑦ 只解决了 `valid_sales_rows`，Bug⑧ 才让 `kb_docs` 从 36→35。

### 根因 bug 修复完成情况

| Bug | 文件 | 状态 | 对总分的贡献 |
|-----|------|------|------------|
| ① content_key | `index.py` | ✅ 已修 | 间接贡献（让其他修复生效） |
| ② rebuild | `rebuild.py` | ✅ 已修 | 间接贡献 |
| ③ loader | `loader.py` | ✅ 已修 | +0（但让 KB-062/022/061 进索引，为 Bug④ 修复打基础） |
| ④ index 字典覆盖 | `index.py` | ✅ 已修 | +4（R02/R08/R10 新过） |
| ⑦ cleaning | `cleaning.py` | ✅ 已修 | +2（M03/M06 新过） |
| **⑧ kb_docs** | `service.py` | ✅ **已修** | **+1（N01 新过）** |
| ⑤+⑥ SQL | `tools.py` | ❌ 未修 | M01/M02 还没过 |

### 剩余未通过题目（8 题）

| 类 | 题号 | 未通过原因 |
|----|------|-----------|
| **指标（Bug⑤+⑥）** | M01 | refund_amount 硬编码 0，orders 用 COUNT(*) |
| **指标（Bug⑤+⑥）** | M02 | 同上 |
| 检索 | R01 | KB-013 在索引里但 BM25 排不上 top-5 |
| 检索 | R04 | KB-022.txt 已进索引但排不上 |
| 检索 | R05 | KB-061.html 已进索引但排不上 |
| 检索 | R11 | KB-028 在索引里但 BM25 排不上 |
| 检索 | R13 | KB-026/KB-053 都排不上 |
| 检索 | R15 | KB-014 在索引里但 BM25 排不上 |

**检索剩余 6 题**：金标文档已全部在 loader 里（35 篇）、chunk 数量正常（186 段），但 BM25 排名还是上不去——这是检索算法调优问题，不是根因 bug 了。需要在修完 Bug⑤+⑥ 后，根据实际失败情况做 BM25 参数调整、chunk 切分策略或查询改写。

完整评测报告见：
- 修 Bug③④ 后：`debug_log/report_after_bug3_4.md`、`debug_log/report_after_bug3_4.json`
- 修 Bug⑦ 后：`debug_log/report_after_bug7.md`、`debug_log/report_after_bug7.json`
- **修 Bug⑧ 后**：`debug_log/report_after_bug8.md`、`debug_log/report_after_bug8.json`

AI使用：
用了Trae和Amazon工具，AI生成修复方案，我对修复方案进行判断是否合理并给AI提示进行改进"的表述。
