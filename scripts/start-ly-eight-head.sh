#!/usr/bin/env bash
# Root runner for LY four-backend per-label selector + trained Data B ML splitter.
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo"
: "${SMARTTOKEN_API_KEY:?Set SMARTTOKEN_API_KEY for the LY service}"
exec "${SMARTTOKEN_PYTHON:-python}" ly/scripts/serve.py \
  --backend best_per_dimension --allow-research-backend --acknowledge-research \
  --splitter ml --host 127.0.0.1 --port "${SMARTTOKEN_LY_PORT:-8101}" \
  --api-key "$SMARTTOKEN_API_KEY"
