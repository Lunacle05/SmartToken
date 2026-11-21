#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -f config/runtime.env ]]; then set -a; source config/runtime.env; set +a; fi
export SMARTTOKEN_DEMO_ONLY="${SMARTTOKEN_DEMO_ONLY:-1}"
if [[ "$SMARTTOKEN_DEMO_ONLY" == "1" ]]; then
  if [[ ! -d syh && -d ../syh ]]; then export PYTHONPATH="$(dirname "$PWD"):${PYTHONPATH:-}"; fi
  exec "${SMARTTOKEN_PYTHON:-python}" -m uvicorn syh.app.api:app --host 127.0.0.1 --port "${SMARTTOKEN_SYH_PORT:-8200}"
fi
export SMARTTOKEN_SERVICE_FACTORY=syh.team_integration:create_service
export SMARTTOKEN_LLC_ROOT="$PWD"
export SMARTTOKEN_QWEN_TOKENIZER="${SMARTTOKEN_QWEN_TOKENIZER:-$PWD/artifacts/qwen-tokenizer}"
export SMARTTOKEN_RUN_DB="${SMARTTOKEN_RUN_DB:-$PWD/logs/syh-real.sqlite3}"
export SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY="${SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY:-0}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-2}" OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
if [[ ! -d syh && -d ../syh ]]; then export PYTHONPATH="$(dirname "$PWD"):${PYTHONPATH:-}"; fi
exec "${SMARTTOKEN_PYTHON:-python}" -m syh.server serve --host 127.0.0.1 --port "${SMARTTOKEN_SYH_PORT:-8200}"
