#!/usr/bin/env bash
# Start the Vite dev server. Run from the repository root.
set -euo pipefail

cd "$(dirname "$0")/../frontend"

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created frontend/.env from the example."
fi

npm run dev
