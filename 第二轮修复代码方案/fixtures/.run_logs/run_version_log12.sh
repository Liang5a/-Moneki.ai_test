#!/usr/bin/env bash
# 一次性脚本：D 修复后跑 questions_version_1.jsonl，输出 debug_log/report12_before_kb_version。
# 流程与 fixtures/run_before_eval.sh 的 kb_version 分支一致，只是报告目录改为 report12。
set -u

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
FIX="$ROOT/第二轮修复代码方案/fixtures"
REPORT="$ROOT/debug_log/report12_before_kb_version"
LOG_DIR="$FIX/.run_logs"
INDEX="$ROOT/starter/.cache/index.json"
BACKUP="$LOG_DIR/index_before_log12.json"
PORT=8020

mkdir -p "$REPORT" "$LOG_DIR"
cp "$INDEX" "$BACKUP"
cp "$BACKUP" "$REPORT/index.json"

restore_index() {
  cp "$BACKUP" "$INDEX"
  echo "已恢复真实索引 $(md5sum "$INDEX")"
}
trap restore_index EXIT

cd "$ROOT/starter" || exit 1
rm -rf "$FIX/kb_version/var"
env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL \
    DATA_DIR="$ROOT/data" KB_DIR="$FIX/kb_version" VAR_DIR="$FIX/kb_version/var" \
    .venv/bin/python -m kbqa.rebuild || exit 1

env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL \
    DATA_DIR="$ROOT/data" KB_DIR="$FIX/kb_version" VAR_DIR="$FIX/kb_version/var" \
    .venv/bin/python -m uvicorn kbqa.server:app --host 127.0.0.1 --port "$PORT" \
    > "$LOG_DIR/uvicorn_version_after_log12.log" 2>&1 &
PID=$!

ok=0
for _ in $(seq 1 60); do
  if curl -s "http://127.0.0.1:$PORT/api/health" > "$REPORT/health.json"; then
    ok=1
    break
  fi
  sleep 1
done
if [ "$ok" != "1" ]; then
  echo "server failed:"
  tail -30 "$LOG_DIR/uvicorn_version_after_log12.log"
  kill "$PID" 2>/dev/null
  exit 1
fi
echo "health: $(cat "$REPORT/health.json")"

cd "$ROOT" || exit 1
python3 eval/run_eval_1.py --base-url "http://127.0.0.1:$PORT" \
    --questions "$FIX/questions_version_1.jsonl" --kb "$FIX/kb_version" --out "$REPORT"
rc=$?

kill "$PID" 2>/dev/null
wait "$PID" 2>/dev/null
exit $rc
