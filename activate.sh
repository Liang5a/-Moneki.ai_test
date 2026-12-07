export PATH="$HOME/.local/share/uv/python/cpython-3.12-linux-x86_64-gnu/bin:$HOME/.local/bin:$PATH"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"
if [ -d "$PROJECT_DIR/starter/.venv" ]; then
  source "$PROJECT_DIR/starter/.venv/bin/activate"
fi
echo "=== 环境已激活 ==="
echo "python : $(python --version)"
echo "git    : $(git --version)"
echo "cwd    : $(pwd)"
echo "==== git / python3.12 / uv / .venv 都已就位，直接用 ===="
