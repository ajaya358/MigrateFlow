#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
(
  cd backend
  .venv/bin/python -m ruff check .
  .venv/bin/python -m pytest --cov=app --cov=mock_shc
  .venv/bin/python -m app.cli --dry-run --output ../data/output/dry-run
)
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend test
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 npm --prefix frontend run build
touch frontend/.next/migrateflow-local-build
