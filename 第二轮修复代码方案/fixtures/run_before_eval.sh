#!/usr/bin/env bash
# 第二轮反馈 fixture：一键跑三组 before 评测。
# 用法（仓库根目录）：bash "第二轮修复代码方案/fixtures/run_before_eval.sh"
set -u

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
FIX="$ROOT/第二轮修复代码方案/fixtures"
LOG_DIR="$FIX/.run_logs"
INDEX="$ROOT/starter/.cache/index.json"
BACKUP="$LOG_DIR/index_real_backup.json"
mkdir -p "$LOG_DIR"

# index_path 固定在 starter/.cache/index.json，不能用环境变量切换。
# 开跑前只备份一次"真实知识库"的索引；每个报告目录各存一份快照；
# 脚本退出（含失败）时把真实索引恢复回去。
if [ -f "$INDEX" ]; then
  cp "$INDEX" "$BACKUP"
  echo "已备份真实索引 $(md5sum "$BACKUP")"
else
  BACKUP=""
  echo "提醒：starter/.cache/index.json 不存在，跳过备份/恢复"
fi

restore_index() {
  if [ -n "$BACKUP" ] && [ -f "$BACKUP" ]; then
    cp "$BACKUP" "$INDEX"
    echo "已恢复真实索引 $(md5sum "$INDEX")"
  fi
}
trap restore_index EXIT

run_case() {
  local name="$1" data_dir="$2" kb_dir="$3" var_dir="$4" questions="$5" report="$6" port="$7"
  mkdir -p "$report"
  if [ -n "$BACKUP" ] && [ -f "$BACKUP" ]; then
    cp "$BACKUP" "$report/index.json"
  fi
  cd "$ROOT/starter" || return 1
  echo "=== case: $name ==="
  rm -rf "$var_dir"
  env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL \
      DATA_DIR="$data_dir" KB_DIR="$kb_dir" VAR_DIR="$var_dir" \
      .venv/bin/python -m kbqa.rebuild || return 1
  env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL \
      DATA_DIR="$data_dir" KB_DIR="$kb_dir" VAR_DIR="$var_dir" \
      .venv/bin/python -m uvicorn kbqa.server:app --host 127.0.0.1 --port "$port" \
      > "$LOG_DIR/uvicorn_$name.log" 2>&1 &
  local pid=$!
  local ok=0
  for _ in $(seq 1 60); do
    if curl -s "http://127.0.0.1:$port/api/health" > "$LOG_DIR/health_$name.json"; then ok=1; break; fi
    sleep 1
  done
  if [ "$ok" != "1" ]; then
    echo "server failed:"; tail -20 "$LOG_DIR/uvicorn_$name.log"; kill "$pid" 2>/dev/null; return 1
  fi
  echo "health: $(head -c 300 "$LOG_DIR/health_$name.json")"
  cd "$ROOT" || return 1
  python3 eval/run_eval_1.py --base-url "http://127.0.0.1:$port" \
      --questions "$questions" --kb "$kb_dir" --out "$report"
  local rc=$?
  kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
  return $rc
}

CASE="${1:-all}"

if [ "$CASE" = "all" ] || [ "$CASE" = "zero_amount" ]; then
  run_case zero_amount \
    "$FIX/zero_amount" "$ROOT/knowledge_base" "$FIX/zero_amount/var" \
    "$FIX/questions_zero.jsonl" "$ROOT/debug_log/report8_before_zero_amount" 8011 || exit 1
fi

if [ "$CASE" = "all" ] || [ "$CASE" = "kb_docid" ]; then
  run_case kb_docid \
    "$ROOT/data" "$FIX/kb_docid" "$FIX/kb_docid/var" \
    "$FIX/questions_docid.jsonl" "$ROOT/debug_log/report8_before_kb_docid" 8012 || exit 1
fi

if [ "$CASE" = "all" ] || [ "$CASE" = "kb_version" ]; then
  run_case kb_version \
    "$ROOT/data" "$FIX/kb_version" "$FIX/kb_version/var" \
    "$FIX/questions_version_1.jsonl" "$ROOT/debug_log/report8_before_kb_version" 8013 || exit 1
fi

echo "=== all done ==="