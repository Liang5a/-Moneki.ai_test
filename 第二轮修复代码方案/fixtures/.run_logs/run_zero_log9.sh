#!/usr/bin/env bash
# 一次性脚本：A-1 修复后跑 questions_zero.jsonl，输出 debug_log/report9_before_zero_amount。
# 流程与 fixtures/run_before_eval.sh 的 zero_amount 分支一致，只是报告目录改为 report9。
set -u

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
FIX="$ROOT/第二轮修复代码方案/fixtures"
REPORT="$ROOT/debug_log/report9_before_zero_amount"
LOG_DIR="$FIX/.run_logs"
INDEX="$ROOT/starter/.cache/index.json"
BACKUP="$LOG_DIR/index_before_log9.json"
PORT=8014

mkdir -p "$REPORT" "$LOG_DIR"
cp "$INDEX" "$BACKUP"

restore_index() {
  cp "$BACKUP" "$INDEX"
  echo "已恢复真实索引 $(md5sum "$INDEX")"
}
trap restore_index EXIT

cd "$ROOT/starter" || exit 1
rm -rf "$FIX/zero_amount/var"
env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL \
    DATA_DIR="$FIX/zero_amount" KB_DIR="$ROOT/knowledge_base" VAR_DIR="$FIX/zero_amount/var" \
    .venv/bin/python -m kbqa.rebuild || exit 1

env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL \
    DATA_DIR="$FIX/zero_amount" KB_DIR="$ROOT/knowledge_base" VAR_DIR="$FIX/zero_amount/var" \
    .venv/bin/python -m uvicorn kbqa.server:app --host 127.0.0.1 --port "$PORT" \
    > "$LOG_DIR/uvicorn_zero_after.log" 2>&1 &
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
  tail -30 "$LOG_DIR/uvicorn_zero_after.log"
  kill "$PID" 2>/dev/null
  exit 1
fi
echo "health: $(cat "$REPORT/health.json")"

cd "$ROOT" || exit 1
python3 eval/run_eval_1.py --base-url "http://127.0.0.1:$PORT" \
    --questions "$FIX/questions_zero.jsonl" --kb "$ROOT/knowledge_base" --out "$REPORT"
rc=$?

kill "$PID" 2>/dev/null
wait "$PID" 2>/dev/null
exit $rc
