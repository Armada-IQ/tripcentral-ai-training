#!/usr/bin/env bash
#
# Run both test suites with coverage and build the merged report.
#
#   bash scripts/coverage.sh          # run everything
#   open coverage-report.html
#
# Produces three viewable artifacts:
#   coverage-report.html          combined dashboard (start here)
#   backend/htmlcov/index.html    pytest-cov, line-by-line
#   frontend/coverage/index.html  vitest v8, line-by-line
#
# Playwright is deliberately not part of this: those specs are not
# instrumented, so they contribute no coverage. Run them with
# `cd frontend && npm run test:e2e`.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# --- Backend ---------------------------------------------------------------
echo "==> backend (pytest --cov)"
cd "$ROOT/backend"

if [ -x .venv/bin/python ]; then
  PY=.venv/bin/python
elif [ -x venv/bin/python ]; then
  PY=venv/bin/python
else
  PY=python3
fi

"$PY" -m pytest -ra \
  --cov \
  --cov-report=term-missing \
  --cov-report=html \
  --cov-report=json

# --- Frontend --------------------------------------------------------------
echo
echo "==> frontend (vitest --coverage)"
cd "$ROOT/frontend"
npm run test:coverage

# --- Merge -----------------------------------------------------------------
echo
echo "==> merging"
cd "$ROOT"
node scripts/build-coverage-report.mjs

echo "Open it with:  open coverage-report.html"
