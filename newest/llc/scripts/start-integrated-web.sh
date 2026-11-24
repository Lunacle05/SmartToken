#!/usr/bin/env bash
# The latest LLC Reference Forecast launcher remains unchanged (plan-only).
# This second Node instance exposes SYH Demo and SYH Real as separate paths.
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repo"
: "${SMARTSPACE_ACCESS_PASSWORD:?Set a local SmartSpace access password}"
export HOST=127.0.0.1
export PORT="${SMARTTOKEN_INTEGRATED_WEB_PORT:-6007}"
export SMARTTOKEN_PLAN_ONLY=0
export SYH_OFFLINE_SERVICE_BASE_URL="${SYH_OFFLINE_SERVICE_BASE_URL:-http://127.0.0.1:8200}"
export SYH_ROUTES_SERVICE_URL="${SYH_ROUTES_SERVICE_URL:-http://127.0.0.1:8201/api/v1/routes}"
export SYH_RUN_SERVICE_URL="${SYH_RUN_SERVICE_URL:-http://127.0.0.1:8201/api/v1/run}"
export ML_PLAN_SERVICE_URL="${ML_PLAN_SERVICE_URL:-http://127.0.0.1:8101/plans}"
export ML_SERVICE_API_KEY="${ML_SERVICE_API_KEY:-${SMARTTOKEN_LY_API_KEY:-${SMARTTOKEN_API_KEY:-}}}"
export SMARTTOKEN_SYH_WEB_ROOT="$repo/syh/web"
exec "${SMARTTOKEN_NODE:-node}" llc/llm/server/index.js
