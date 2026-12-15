#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=backend
python3 -m compileall -q backend
python3 -m unittest discover -s backend/tests -v
node scripts/check-frontend.mjs
if python3 -c 'import fastapi,httpx' >/dev/null 2>&1; then
  python3 -m unittest discover -s backend/integration_tests -v
else
  echo 'PENDING: HTTP integration tests require backend/requirements.txt'
fi
if [ -d frontend/node_modules/@dcloudio ]; then
  npm --prefix frontend run typecheck
  npm --prefix frontend run build:h5
  npm --prefix frontend run build:mp-weixin
else
  echo 'PENDING: H5 / WeChat builds require npm install in frontend/'
fi
