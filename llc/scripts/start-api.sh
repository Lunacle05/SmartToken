#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -f config/runtime.env ]]; then set -a; source config/runtime.env; set +a; fi
: "${SMARTTOKEN_API_KEY:?请先在 config/runtime.env 设置 SMARTTOKEN_API_KEY}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-2}" OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
exec "${SMARTTOKEN_PYTHON:-python}" service.py --host 127.0.0.1 --port 8100 --mode "${SMARTTOKEN_MODE:-ml}" --device "${SMARTTOKEN_DEVICE:-cpu}"
