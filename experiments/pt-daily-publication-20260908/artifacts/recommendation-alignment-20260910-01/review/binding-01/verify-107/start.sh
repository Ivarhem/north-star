#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
: "${PAPER_TRADER_SESSION_SECRET:?Explicit authenticated deployment required}"
export PT_READ_DB="${PT_READ_DB:-$ROOT_DIR/state/terminal/read.sqlite3}"
exec "${PT_PYTHON:-$ROOT_DIR/.venv/bin/python}" -m uvicorn terminal.web:create_app --factory --host 127.0.0.1 --port "${PORT:-8000}"
