#!/usr/bin/env bash
# Start the API with reload. Run from the repository root.
set -euo pipefail

cd "$(dirname "$0")/../backend"

if [ ! -f .env ]; then
  echo "backend/.env is missing. Copy .env.example from the repository root and fill it in." >&2
  exit 1
fi

uvicorn app.main:app --reload --port 8000
