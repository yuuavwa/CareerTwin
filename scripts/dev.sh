#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "${1:-}" == '--help' ]]; then
  echo 'Usage: ./scripts/dev.sh'
  echo 'Install missing dependencies, then start API on 127.0.0.1:8000 and H5 on 127.0.0.1:5173.'
  echo 'Run in a normal terminal with network access and permission to listen on localhost.'
  exit 0
fi
if ! command -v npm >/dev/null || ! command -v python3 >/dev/null; then
  echo '需要安装 Node.js 20+ / npm 和 Python 3.12。' >&2
  exit 1
fi
python3 - <<'PY'
import socket,sys
for port in (8000,5173):
    try:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',port))
    except OSError as exc:
        sys.exit(f'无法监听 127.0.0.1:{port}：{exc}。请在普通终端运行，并确认端口未被占用。')
PY
mkdir -p .run .cache/npm
if [[ ! -x .venv/bin/python ]]; then
  if ! python3 -m venv .venv; then
    runtime_python="${CAREERTWIN_BOOTSTRAP_PYTHON:-$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python}"
    if [[ ! -x "$runtime_python" ]]; then
      echo '无法创建虚拟环境。Ubuntu 可安装 python3-venv，或用 CAREERTWIN_BOOTSTRAP_PYTHON 指定完整 Python。' >&2
      exit 1
    fi
    "$runtime_python" -m venv .venv
  fi
fi
if ! .venv/bin/python -c 'import fastapi,httpx,uvicorn,python_multipart,pypdf,docx' >/dev/null 2>&1; then
  .venv/bin/python -m pip install -r backend/requirements.txt
fi
if [[ ! -x frontend/node_modules/.bin/uni ]]; then
  npm --prefix frontend install --cache "$PWD/.cache/npm" --no-audit --no-fund
fi
if [[ ! -f .env ]]; then cp .env.example .env; fi
set -a
source .env
set +a
export PYTHONPATH="$PWD/backend"
api_pid=''
web_pid=''
cleanup() {
  [[ -z "$web_pid" ]] || kill "$web_pid" 2>/dev/null || true
  [[ -z "$api_pid" ]] || kill "$api_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM
.venv/bin/python -m uvicorn careertwin.main:app --host 127.0.0.1 --port 8000 --no-access-log > .run/api.log 2>&1 &
api_pid=$!
if ! .venv/bin/python - <<'PY'
import time,urllib.request,sys
for _ in range(100):
    try:
        with urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=1) as response:
            if response.status==200: sys.exit(0)
    except OSError: time.sleep(.2)
sys.exit(1)
PY
then
  cat .run/api.log >&2
  exit 1
fi
(cd frontend && exec ./node_modules/.bin/uni --host 127.0.0.1 --port 5173 --strictPort) > .run/web.log 2>&1 &
web_pid=$!
if ! .venv/bin/python - <<'PY'
import time,urllib.request,sys
for _ in range(150):
    try:
        with urllib.request.urlopen('http://127.0.0.1:5173',timeout=1) as response:
            if response.status==200: sys.exit(0)
    except OSError: time.sleep(.2)
sys.exit(1)
PY
then
  cat .run/web.log >&2
  exit 1
fi
printf '\nCareerTwin 已启动：http://localhost:5173\nAPI 文档：http://127.0.0.1:8000/api/docs\n日志：.run/api.log 和 .run/web.log\n按 Ctrl+C 停止前后端。管理员初始化见 README。\n'
wait -n "$api_pid" "$web_pid"
