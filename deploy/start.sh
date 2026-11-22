#!/usr/bin/env sh
set -eu
PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PORT=${1:-8000}
exec python3 "$PROJECT_ROOT/backend/app.py" --port "$PORT"
