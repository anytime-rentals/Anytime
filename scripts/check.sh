#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "==> Running backend tests..."
(cd backend && .venv/bin/pytest)

if [ -x "backend/.venv/bin/ruff" ]; then
  echo "==> Running backend lint (ruff)..."
  (cd backend && .venv/bin/ruff check app tests)
fi

echo "==> Running workspace TypeScript checks..."
npm run typecheck

echo "==> All M0 checks passed."
