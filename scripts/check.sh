#!/usr/bin/env bash
# Run every check in one pass and keep going after failures, so one run
# surfaces the whole list instead of one error per round trip.
#
#   ./scripts/check.sh            everything
#   ./scripts/check.sh backend    backend only
#   ./scripts/check.sh frontend   frontend only

set -uo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
TARGET=${1:-all}
FAILED=0

section() { printf '\n\033[1m== %s ==\033[0m\n' "$1"; }
run() {
  local label=$1; shift
  printf '\n--- %s ---\n' "$label"
  if "$@"; then
    printf '\033[32mPASS\033[0m %s\n' "$label"
  else
    printf '\033[31mFAIL\033[0m %s\n' "$label"
    FAILED=1
  fi
}

if [ "$TARGET" = "all" ] || [ "$TARGET" = "backend" ]; then
  section "Backend"
  cd "$ROOT/backend"

  if [ ! -f .env ]; then
    echo "backend/.env is missing. Copy ../.env.example and fill it in."
    FAILED=1
  fi

  # Import the app for real. Catches everything compileall cannot:
  # wrong import paths, Pydantic and SQLAlchemy API misuse, bad relationships.
  run "import the application" python -c "from app.main import app; print(len(app.routes), 'routes registered')"
  run "ORM metadata builds" python -c "
import app.models
from app.db.base import Base
print(len(Base.metadata.tables), 'tables:', ', '.join(sorted(Base.metadata.tables)))
"
  run "OpenAPI schema generates" python -c "
from app.main import app
schema = app.openapi()
print(len(schema['paths']), 'paths')
"
  run "tests" python -m pytest -q
  printf '\n--- lint (advisory, does not fail the run) ---\n'
  python -m ruff check . || true
fi

if [ "$TARGET" = "all" ] || [ "$TARGET" = "frontend" ]; then
  section "Frontend"
  cd "$ROOT/frontend"

  if [ ! -d node_modules ]; then
    echo "node_modules is missing. Run: npm install"
    FAILED=1
  else
    run "typescript" npx tsc --noEmit
    run "production build" npm run build
  fi
fi

section "Result"
if [ "$FAILED" -eq 0 ]; then
  echo "Everything passed."
else
  echo "Something failed. Copy the output above and send it over."
fi
exit $FAILED
