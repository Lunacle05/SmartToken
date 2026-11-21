#!/usr/bin/env bash
# SYH Real runs only if LY, LLC DL/Tokenizer and Ollama are configured.
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo"
: "${SMARTTOKEN_QWEN_TOKENIZER:?Set SMARTTOKEN_QWEN_TOKENIZER to verified local directory}"
: "${SMARTTOKEN_ENCODER_PATH:?Set SMARTTOKEN_ENCODER_PATH to LLC DL compatible encoder directory}"
export SMARTTOKEN_LY_API_KEY="${SMARTTOKEN_LY_API_KEY:-${SMARTTOKEN_API_KEY:-}}"
: "${SMARTTOKEN_LY_API_KEY:?Set SMARTTOKEN_API_KEY or SMARTTOKEN_LY_API_KEY}"
export SMARTTOKEN_SERVICE_FACTORY="syh.team_integration:create_service"
export SMARTTOKEN_RUN_DB="${SMARTTOKEN_RUN_DB:-$repo/syh/logs/server-real.sqlite3}"
exec "${SMARTTOKEN_PYTHON:-python}" -m syh.server serve \
  --host 127.0.0.1 --port "${SMARTTOKEN_SYH_REAL_PORT:-8201}"
