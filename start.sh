#!/usr/bin/env bash
set -e
ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "Starting Seen Telegram Pro on http://127.0.0.1:8000 ..."
backend/.venv/bin/uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
