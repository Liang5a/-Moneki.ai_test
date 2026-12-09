#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/starter/.venv"
ENV_FILE="$VENV/.env.translation"

if [[ ! -f "$VENV/bin/activate" ]]; then
  echo "未找到虚拟环境：$VENV" >&2
  exit 1
fi

# shellcheck disable=SC1090
source "$VENV/bin/activate"

echo "安装翻译库（可重复运行）..."
python -m pip install --disable-pip-version-check deep-translator libretranslatepy translate

BAIDU_APPID_VALUE="${BAIDU_APPID:-}"
BAIDU_SECRET_VALUE="${BAIDU_SECRET:-}"
if [[ -z "$BAIDU_APPID_VALUE" || -z "$BAIDU_SECRET_VALUE" ]]; then
  read -r -p "BAIDU_APPID（直接回车跳过）: " BAIDU_APPID_VALUE || true
  read -r -s -p "BAIDU_SECRET（直接回车跳过）: " BAIDU_SECRET_VALUE || true
  echo
fi

{
  echo "export QUERY_TRANSLATE_ENABLED=\"${QUERY_TRANSLATE_ENABLED:-1}\""
  echo "export QUERY_TRANSLATE_TIMEOUT=\"${QUERY_TRANSLATE_TIMEOUT:-2.0}\""
  if [[ -n "$BAIDU_APPID_VALUE" ]]; then
    echo "export BAIDU_APPID=\"$BAIDU_APPID_VALUE\""
  fi
  if [[ -n "$BAIDU_SECRET_VALUE" ]]; then
    echo "export BAIDU_SECRET=\"$BAIDU_SECRET_VALUE\""
  fi
} > "$ENV_FILE"
chmod 600 "$ENV_FILE"

ACTIVATE="$VENV/bin/activate"
LOAD_LINE="source \"$ENV_FILE\""
if ! grep -Fqx "$LOAD_LINE" "$ACTIVATE"; then
  printf '\n# 查询侧术语扩展的翻译配置\n%s\n' "$LOAD_LINE" >> "$ACTIVATE"
fi

echo "完成：配置已写入 $ENV_FILE，并已在虚拟环境 activate 中自动加载。"
echo "之后执行 source starter/.venv/bin/activate 即可生效。"
