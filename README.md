1.重建命令：替换 `data/` 和 `knowledge_base/` 两个目录（同结构，数字不同，文档有增有改），重新生成清洗后的数据和检索索引。
```bash
cd starter
source .venv/bin/activate
python -m kbqa.rebuild
```

2.目前的环境：Linux 工作区，路径为 `/home/rosnoetic/moneki_test/version 1`。`starter/.venv` 使用 Python 3.12.16，系统 `python3` 为 3.8.10。服务依赖写在 `starter/requirements.txt`（`fastapi`、`uvicorn`、`httpx`、`pytest`、`jieba`）；`eval/run_eval.py` 只依赖 Python 标准库。
建议安装`deep-translator` / `libretranslatepy` / `translate`并配置`deep-translator` / `libretranslatepy` / `translate`，否则查询侧术语扩展自动退回 dict 热路径，不影响服务启动和公开测评，但更换'knowledge_base'后dict可能失效，不适合长期方案。打开项目根目录对应的终端，执行以下命令即可进行安装与配置：
```bash
cd "/home/rosnoetic/moneki_test/version 1"
./setup_translation.sh
```
脚本会自动激活 `starter/.venv` 并安装依赖；若提示输入 `BAIDU_APPID` / `BAIDU_SECRET`，可输入实际值，或直接回车跳过。


3.启动服务与评测命令（运行代码前先执行“1.重建命令”）：
```bash
cd starter
source .venv/bin/activate
python -m uvicorn kbqa.server:app --host 127.0.0.1 --port 8000
# 另一个终端，在项目根目录执行
python3 eval/run_eval.py --base-url http://localhost:8000 --questions eval/public_questions.jsonl
```

4.目录说明：
- `log/`：代码调试前的环境搭建和公开测评记录。
- `debug_log/`：代码调试日志，按修复阶段记录 `DEBUG_LOG1.md` ～ `DEBUG_LOG7.md`为第一轮的调试记录，以及对应的 `report*.md`/'report*.json' / `index_log*.json` 快照，`index_log*.json`为starter/.cache中的备份文件；**`DEBUG_LOG8.md` ～ `DEBUG_LOG11.md`为第二轮的调试记录，以及对应的 `report*.md`**
- `修复代码方案/`（第一轮）：修复过程中产生的方案文件。其中：
  - `修复代码方案/代码初期修复方案一（融合后）.txt`：初期修复主要方案。
  - `修复代码方案/代码进阶分析一(融合后).txt`、`修复代码方案/代码进阶修复方案一（融合后）.txt`、`修复代码方案/代码进阶修复方案一补充（P0）.txt`：进阶修复参考。
  - **`修复代码方案/修复过程中辅助方案和分析/`（第二轮）：其他辅助方案和分析。**
- `第二轮修复代码方案/`：第二轮修复的方案文件。其中：
  - `第二轮修复代码方案/第二轮修复分析1(融合后).txt`：问题分析。
  - `第二轮修复代码方案/第二轮代码修复方案一(融合后).txt`：具体修复代码。
  - `第二轮修复代码方案/修复过程中辅助方案和分析/`：其他辅助方案和分析。
