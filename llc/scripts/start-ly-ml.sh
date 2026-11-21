#!/usr/bin/env bash
# Start LY's four-backend, eight-head selection + trained Data B ML splitter.
# Source of selection: frozen research validation; NOT independent blind proof.
set -euo pipefail
cd "$(dirname "$0")/../.."
: "${SMARTTOKEN_API_KEY:?请先设置 SMARTTOKEN_API_KEY，须与网页网关相同}"
backend="${SMARTTOKEN_LY_BACKEND:-best_per_dimension}"
extra=()
if [[ "$backend" != "v5" && "$backend" != "demo_mock" ]]; then
  extra+=(--allow-research-backend)
fi
if [[ "$backend" == "best_per_dimension" || "$backend" == "best8" || "$backend" == "hybrid_h1" ]]; then
  # Explicit research acceptance: reconstructed Best8 V14 SPM parity is unverified.
  extra+=(--acknowledge-research)
fi
exec "${SMARTTOKEN_PYTHON:-python}" ly/scripts/serve.py \
  --backend "$backend" --splitter ml --host 127.0.0.1 --port 8101 \
  "${extra[@]}" --api-key "$SMARTTOKEN_API_KEY"
