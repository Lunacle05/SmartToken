#!/usr/bin/env bash
# Keep historical SYH 3 x Top-3 simulation independent of all real models.
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo"
exec "${SMARTTOKEN_PYTHON:-python}" -m uvicorn syh.app.api:app \
  --host 127.0.0.1 --port "${SMARTTOKEN_SYH_DEMO_PORT:-8200}"
