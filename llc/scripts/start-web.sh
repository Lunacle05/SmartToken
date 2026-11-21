#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -f config/runtime.env ]]; then set -a; source config/runtime.env; set +a; fi
: "${SMARTTOKEN_API_KEY:?请先设置 SMARTTOKEN_API_KEY}"
: "${SMARTSPACE_ACCESS_PASSWORD:?请先设置网页访问密码}"
export HOST="${HOST:-127.0.0.1}" PORT="${PORT:-6006}"
export ML_PLAN_SERVICE_URL="${ML_PLAN_SERVICE_URL:-http://127.0.0.1:8101/plans}"
export DL_TOKEN_SERVICE_URL="${DL_TOKEN_SERVICE_URL:-http://127.0.0.1:8100/token-predictions}"
export DL_MODEL_POOL_SERVICE_URL="${DL_MODEL_POOL_SERVICE_URL:-http://127.0.0.1:8100/models}"
export ML_SERVICE_API_KEY="$SMARTTOKEN_API_KEY" DL_SERVICE_API_KEY="$SMARTTOKEN_API_KEY"
export SYH_RUN_SERVICE_URL="${SYH_RUN_SERVICE_URL:-http://127.0.0.1:8200/api/v1/run}"
export SYH_ROUTES_SERVICE_URL="${SYH_ROUTES_SERVICE_URL:-http://127.0.0.1:8200/api/v1/routes}"
export SYH_OFFLINE_SERVICE_BASE_URL="${SYH_OFFLINE_SERVICE_BASE_URL:-http://127.0.0.1:8200}"
if [[ -d syh/web ]]; then export SMARTTOKEN_SYH_WEB_ROOT="$PWD/syh/web"; else export SMARTTOKEN_SYH_WEB_ROOT="$(dirname "$PWD")/syh/web"; fi
exec "${SMARTTOKEN_NODE:-node}" llm/server/index.js
