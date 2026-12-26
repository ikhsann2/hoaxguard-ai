#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
[ -d backend/.venv ] || python3 -m venv backend/.venv
backend/.venv/bin/pip install -q -r backend/requirements.txt
backend/.venv/bin/pip install -q -r backend/requirements-ai.txt || true
backend/.venv/bin/python backend/scripts/init_env.py
backend/.venv/bin/python backend/scripts/pasang_model.py || true
(cd backend && .venv/bin/python -m alembic upgrade head)
cd frontend
[ -d node_modules ] || npm ci --no-fund --no-audit
[ -f .next/BUILD_ID ] || npm run build
cd ..
trap 'kill 0' EXIT
(cd backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8100) &
(cd frontend && npm run start) &
echo "HoaxGuard: http://localhost:3100"
wait
