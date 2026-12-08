# DEBUG_LOG1 — Bug ① + Bug ② 修复记录

修复日期：2026-12-08
修复人：（手动修复）
涉及文件：`starter/kbqa/index.py`、`starter/kbqa/rebuild.py`

---

## Bug ①：`content_key()` 忽略知识库内容 + 没过滤非文档文件

| 项 | 内容 |
|---|---|
| **现象** | 执行 `make rebuild` / `python -m kbqa.rebuild` 后，`.cache/index.json` 的缓存键（`index_key`）永远不变。即使手动删除 `.cache/index.json` 再 rebuild，重建出来的内容和之前完全一样。首次公开评测 health 接口返回 `index_key: 8651fac326e2`，多次 rebuild 始终是这个值。 |
| **假设（一开始猜错的）** | 怀疑是 `load_index()` 里的缓存命中逻辑有 bug，检查 `index.py` 第 160+ 行的 `load_index` 函数。看完发现缓存逻辑是 `content_key(kb_dir)` 算一个 key，和磁盘上存的 key 对比，一致就返回缓存。**那问题一定在 `content_key` 本身**。 |
| **验证** | 对比修改后的 `rebuild` 输出和基线：<br>• 旧 `content_key`（只有版本号哈希）：`8651fac326e2`<br>• 新 `content_key`（版本号 + 文件路径 + size + mtime）：`d57750abb040`<br>• 两者不同 ✅（直接证明修复生效）<br>• 修前 health 报告 `kb_chunks: 25`，修后 rebuild 输出 `kb_chunks: 32`——重建确实发生了<br>• 跑公开评测后对比 `log/首次公开测评结果/report.md` 和 `debug_log/report_after_bug1_2.md`：缓存键从 `8651fac326e2` 变成 `d57750abb040`，但总分仍为 7/22（符合预期，因为 Bug ③-⑧ 尚未修复） |
| **根因** | `starter/kbqa/index.py` 第 23-27 行，`content_key(kb_dir: Path)` 函数签名带 `kb_dir` 参数但函数体内完全没使用，只哈希三个硬编码版本号 `INDEX_VERSION / CHUNKER_VERSION / TOKENIZER_VERSION`。知识库内容变更、loader.py 修复后新加载 .txt/.html 文件、index.py 修复后多 chunk 进来——这些都不会让 key 变化，`load_index()` 永远命中旧缓存。另外原函数没过滤后缀，README.md 也会被算进哈希。 |
| **修复** | 把文件路径、文件大小、mtime 全部纳入哈希，同时加 `SUPPORTED_SUFFIXES` 白名单过滤，和 `loader.py` 保持一致。修改文件：`starter/kbqa/index.py` L23-27 → 扩展到 L23-38。（git 待提交，commit 信息待定） |
| **回归测试** | 当前 `starter/tests/` 和 `eval/tests/` 没有针对 `content_key()` 的单元测试。手动验证方式：<br>1. `rm -f starter/.cache/index.json && cd starter && source .venv/bin/activate && python -m kbqa.rebuild`<br>2. 记录缓存键 `d57750abb040`<br>3. 再执行一次 rebuild，缓存键应相同（缓存被正确复用）<br>4. 修改 knowledge_base 下任意一个 .md 文件后再 rebuild，缓存键应变化 |

**修改前代码：**
```python
def content_key(kb_dir: Path) -> str:
    digest = hashlib.sha256()
    digest.update(("%s|%s|%s\n" % (INDEX_VERSION, CHUNKER_VERSION, TOKENIZER_VERSION)).encode())
    return digest.hexdigest()
```

**修改后代码：**
```python
def content_key(kb_dir: Path) -> str:
    digest = hashlib.sha256()
    digest.update(("%s|%s|%s\n" % (INDEX_VERSION, CHUNKER_VERSION, TOKENIZER_VERSION)).encode())
    SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt", ".html", ".htm"}
    file_infos = []
    for path in sorted(kb_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
            stat = path.stat()
            file_infos.append(
                "%s|%d|%d" % (path.relative_to(kb_dir), stat.st_size, stat.st_mtime)
            )
    for info in sorted(file_infos):
        digest.update(info.encode())
        digest.update(b"\n")
    return digest.hexdigest()
```

---

## Bug ②：`rebuild.py` 没传 `rebuild=True`

| 项 | 内容 |
|---|---|
| **现象** | 修复 Bug ① 后，第一次 rebuild 正常重建了（因为缓存键变了，旧缓存不命中）。但如果缓存键不变（比如 knowledge_base 没改动，只是改了 loader.py 想强制重建），rebuild 命令不会重建索引。 |
| **假设** | `load_index` 默认 `rebuild=False`，即使传了新算的 key，如果磁盘上缓存文件的 key 和新 key 碰巧一样还是会直接返回缓存。rebuild 命令的契约本意就是强制重建，应该绕过缓存检查。 |
| **验证** | 跑公开评测后对比 `log/首次公开测评结果/report.md` 和 `debug_log/report_after_bug1_2.md`。rebuild 输出里缓存键 `d57750abb040` 是新算出来的，且 `index.py` 里的 `load_index(..., rebuild=True)` 调用确保了 rebuild 命令一定跳过缓存检查。Bug ① 和 Bug ② 必须同时修，否则只修 ① 的情况下 rebuild 命令可能因为 key 碰巧相同而不重建。 |
| **根因** | `starter/kbqa/rebuild.py` 第 22 行，调用 `load_index(settings.kb_dir, settings.index_path)` 没传第三个参数 `rebuild=True`，走了默认 `rebuild=False` 的缓存检查逻辑。 |
| **修复** | 加 `rebuild=True`。修改文件：`starter/kbqa/rebuild.py` L22。（git 待提交） |
| **回归测试** | 手动验证：`rm -f starter/.cache/index.json && python -m kbqa.rebuild` 应输出 `0.5 秒` 左右的重建耗时，不应出现"缓存命中"。连续执行两次 rebuild，第二次应因缓存复用而更快（但 Bug ② 修后 rebuild 每次都强制重建，所以两次耗时应接近）。 |

**修改前代码：**
```python
index = load_index(settings.kb_dir, settings.index_path)
```

**修改后代码：**
```python
index = load_index(settings.kb_dir, settings.index_path, rebuild=True)
```

---

## 修复后评测结果

运行 `python3 eval/run_eval.py --base-url http://localhost:8000 --questions eval/public_questions.jsonl`

| 对比项 | 修复前（基线） | 修 Bug①② 后 | 变化 |
|--------|---------------|-------------|------|
| 总分 | 7/22 (31.8%) | 7/22 (31.8%) | **+0** |
| index_key | 8651fac326e2 | **d57750abb040** | 缓存键变化 ✅ |
| kb_docs | 36 | 36 | 不变（Bug⑧ 未修） |
| kb_chunks | 25 | **32** | 重建真实发生 ✅ |
| valid_sales_rows | 17839 | 17839 | 不变（Bug⑦ 未修） |

**说明**：Bug ①② 是缓存契约层修复，确保 rebuild 命令"真正重建"。但 Bug ③（loader 跳过 .txt/.html）、Bug ④（字典覆盖丢 chunk）、Bug ⑤⑥（SQL）、Bug ⑦（cleaning 丢行）、Bug ⑧（kb_docs 计数）都还没修，所以 7/22 的分数不变是**完全符合预期**的。缓存契约层修复的价值在于——修 Bug ③ 之后再 rebuild，loader 的变化才会真正被反映到索引里，而不是继续命中旧缓存。

完整评测报告见：
- 修复前：`log/首次公开测评结果/report.md`、`log/首次公开测评结果/report.json`
- 修复后：`debug_log/report_after_bug1_2.md`、`debug_log/report_after_bug1_2.json`

AI使用：
用了Trae和Amazon工具，AI生成修复方案，我对修复方案进行判断是否合理并给AI提示进行改进”的表述。
