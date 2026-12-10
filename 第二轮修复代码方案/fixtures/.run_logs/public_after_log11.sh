#!/usr/bin/env bash
# 真实环境公开题回归：C-1 修复 + rebuild 后跑 eval/public_questions.jsonl。
set -u

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
OUT="$ROOT/第二轮修复代码方案/fixtures/.run_logs/public_after_log11"
PORT=8019

mkdir -p "$OUT"
cd "$ROOT/starter" || exit 1
env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL \
    .venv/bin/python -m uvicorn kbqa.server:app --host 127.0.0.1 --port "$PORT" \
    > "$OUT/uvicorn.log" 2>&1 &
PID=$!

ok=0
for _ in $(seq 1 60); do
  if curl -s "http://127.0.0.1:$PORT/api/health" > "$OUT/health.json"; then
    ok=1
    break
  fi
  sleep 1
done
if [ "$ok" != "1" ]; then
  echo "server failed:"
  tail -30 "$OUT/uvicorn.log"
  kill "$PID" 2>/dev/null
  exit 1
fi

cd "$ROOT" || exit 1
python3 eval/run_eval.py --base-url "http://127.0.0.1:$PORT" \
    --questions eval/public_questions.jsonl --out "$OUT"
rc=$?

kill "$PID" 2>/dev/null
wait "$PID" 2>/dev/null
exit $rc
