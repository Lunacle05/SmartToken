"""HTTP service for the LY Task Decomposer.

Endpoints:
    GET  /health
    POST /task-plan    -> SmartToken TaskPlan v1.7
    POST /plans        -> LLC-compatible task_plans.json
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from machine_learning.src.task_decomposer.adapter import (
    AdapterError,
    llc_request_to_run_request,
    task_plan_to_task_plans,
)
from machine_learning.src.task_decomposer.classifier import TaskClassifier
from machine_learning.src.task_decomposer.demo_classifier import DemoRuleClassifier
from machine_learning.src.task_decomposer.research_backends import build_classifier, V5_PATH
from machine_learning.src.task_decomposer.decomposer import TaskDecomposer
from machine_learning.src.task_decomposer.ml_splitter import MlSplitter
from machine_learning.src.task_decomposer.learned_decomposition import LearnedDecompositionSplitter
from machine_learning.src.task_decomposer.validator import (
    TaskPlanValidationError,
    validate_plan_for_request,
)


class DecomposerService:
    def __init__(
        self,
        *,
        backend: str = "v5",
        classifier_path: Path | None = None,
        should_split_path: Path | None = None,
        boundary_path: Path | None = None,
        learned_decomposition_path: Path | None = None,
        learned_decomposition_sha256: str | None = None,
        splitter: str = "auto",
        allow_research_backend: bool = False,
        acknowledge_research: bool = False,
        allow_demo_mock: bool = False,
        enable_explicit_mixed: bool = True,
        enable_explicit_parallel: bool = True,
    ) -> None:
        if backend == "demo_mock":
            if not allow_demo_mock:
                raise PermissionError("DEMO MOCK is not a trained classifier: use --allow-demo-mock explicitly")
        elif backend != "v5" and not allow_research_backend:
            raise PermissionError("Non-V5 backends require --allow-research-backend")
        if classifier_path is not None and backend != "v5":
            raise ValueError("--classifier can only override the V5 backend")
        if classifier_path is not None and classifier_path.resolve() != V5_PATH.resolve():
            raise ValueError("--classifier must point to the frozen official V5 file")
        self.classifier = (
            DemoRuleClassifier() if backend == "demo_mock" else
            TaskClassifier(classifier_path) if classifier_path is not None
            else build_classifier(backend, accept_unverified_encoder=acknowledge_research)
        )
        self.backend = backend
        # Keep direct DecomposerService() and the CLI consistent: auto uses
        # the restored historical Data B models rather than silently rules.
        if should_split_path is None:
            should_split_path = PROJECT_ROOT / "machine_learning/data/models/dataB_600/structural_should_split_bundle.joblib"
        if boundary_path is None:
            boundary_path = PROJECT_ROOT / "machine_learning/data/models/dataB_600/boundary_gold_independent_bundle.joblib"
        have_data_b = bool(should_split_path and boundary_path
                           and Path(should_split_path).is_file() and Path(boundary_path).is_file())
        if splitter not in ("auto", "ml", "rule", "learned"):
            raise ValueError(f"unsupported splitter: {splitter}")
        if splitter == "learned" and (not allow_research_backend or learned_decomposition_path is None):
            raise PermissionError("Learned decomposition requires research opt-in and an explicit artifact path")
        if splitter == "ml" and not have_data_b:
            raise FileNotFoundError("Data B ML splitter requires the original should_split and boundary bundles")
        self.splitter_name = "ml" if splitter == "learned" or have_data_b and splitter in ("ml", "auto") else "rule"
        self.splitter = (LearnedDecompositionSplitter(learned_decomposition_path,
                                                    expected_sha256=learned_decomposition_sha256)
                         if splitter == "learned" else
                         MlSplitter(should_split_path, boundary_path) if self.splitter_name == "ml" else None)
        self.splitter_backend = ("learned_decomposition_v1" if splitter == "learned" else
                                 "historical_data_b" if self.splitter_name == "ml" else "rule")
        self.splitter_artifact_sha256 = getattr(self.splitter, "artifact_sha256", None)
        self.splitter_evidence = (self.splitter.provenance if self.splitter is not None
                                  else "rule_fallback_missing_dataB" if splitter == "auto" else "rule_explicit")
        self.decomposer = TaskDecomposer(
            self.classifier, splitter=self.splitter,
            enable_explicit_mixed=enable_explicit_mixed,
            enable_explicit_parallel_objects=enable_explicit_parallel,
            allow_rule_fallback=splitter != "learned",
        )
        self.lock = threading.Lock()

    def analyze(self, request: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            return self.decomposer.analyze(request)


class Handler(BaseHTTPRequestHandler):
    service: DecomposerService
    auth_key: str | None = None
    rate_limit: int = 120
    rate_window_seconds: float = 60.0
    log_path: Path | None = None
    _rate_lock = threading.Lock()
    _request_times: dict[str, deque] = {}
    _log_lock = threading.Lock()

    def _client_ip(self) -> str:
        return self.client_address[0] if self.client_address else "unknown"

    def _authorized(self) -> bool:
        if not self.auth_key:
            return True
        supplied = self.headers.get("Authorization", "")
        expected = f"Bearer {self.auth_key}"
        return hmac.compare_digest(
            supplied.encode("utf-8"), expected.encode("utf-8")
        )

    def _allow_request(self) -> bool:
        ip = self._client_ip()
        now = time.monotonic()
        with self._rate_lock:
            bucket = self._request_times.setdefault(ip, deque())
            while bucket and now - bucket[0] > self.rate_window_seconds:
                bucket.popleft()
            if len(bucket) >= self.rate_limit:
                return False
            bucket.append(now)
            return True

    def _log_request(
        self,
        *,
        status: int,
        request_id: str = "",
        error_code: str | None = None,
        latency_ms: float | None = None,
    ) -> None:
        if not self.log_path:
            return
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": request_id or self.headers.get("X-Request-ID", ""),
            "method": self.command,
            "path": self.path,
            "status": status,
            "client_ip": self._client_ip(),
            "latency_ms": latency_ms,
            "error_code": error_code,
        }
        line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
        with self._log_lock:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as handle:
                handle.write(line)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        started = time.perf_counter()
        if not self._allow_request():
            self._send_json(429, {"error": "RATE_LIMITED"})
            self._log_request(status=429, error_code="RATE_LIMITED", latency_ms=(time.perf_counter()-started)*1000)
            return
        if self.path == "/health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "schema_version": "1.0",
                    "splitter": self.service.splitter_name,
                    "splitter_backend": self.service.splitter_backend,
                    "splitter_artifact_sha256": self.service.splitter_artifact_sha256,
                    "splitter_evidence": self.service.splitter_evidence,
                    "models_loaded": (self.service.backend != "demo_mock"
                                      or self.service.splitter_name == "ml"),
                    "classifier_model_loaded": self.service.backend != "demo_mock",
                    "splitter_model_loaded": self.service.splitter_name == "ml",
                    "backend": self.service.backend,
                    "dimension_head_mapping": (
                        self.service.classifier.model_mapping()
                        if callable(getattr(self.service.classifier, "model_mapping", None))
                        else None
                    ),
                    "selection_evidence_status": (
                        "research_validation_pre_spm_fix"
                        if self.service.backend == "best_per_dimension"
                        else None
                    ),
                    "demo_only": self.service.backend == "demo_mock",
                    "research_only": self.service.backend not in ("v5", "demo_mock"),
                },
            )
            self._log_request(status=200, latency_ms=(time.perf_counter()-started)*1000)
            return
        if not self._authorized():
            self._send_json(401, {"error": "UNAUTHORIZED"})
            self._log_request(status=401, error_code="UNAUTHORIZED", latency_ms=(time.perf_counter()-started)*1000)
            return
        self._send_json(404, {"error": "NOT_FOUND"})
        self._log_request(status=404, error_code="NOT_FOUND", latency_ms=(time.perf_counter()-started)*1000)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            raise AdapterError("INVALID_REQUEST", "request body is required")
        if length > 1024 * 1024:
            raise AdapterError("REQUEST_TOO_LARGE", "request body exceeds 1MB")
        raw = self.rfile.read(length)
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AdapterError("INVALID_JSON", f"request body is not valid JSON: {exc}")
        if not isinstance(value, dict):
            raise AdapterError("INVALID_REQUEST", "request body must be a JSON object")
        return value

    def do_POST(self) -> None:
        started = time.perf_counter()
        if not self._allow_request():
            self._send_json(429, {"error": "RATE_LIMITED"})
            self._log_request(status=429, error_code="RATE_LIMITED", latency_ms=(time.perf_counter()-started)*1000)
            return
        if not self._authorized():
            self._send_json(401, {"error": "UNAUTHORIZED"})
            self._log_request(status=401, error_code="UNAUTHORIZED", latency_ms=(time.perf_counter()-started)*1000)
            return
        try:
            payload = self._read_json()
            request_id = str(
                payload.get("request_id")
                or self.headers.get("X-Request-ID")
                or ""
            )
            if self.path == "/task-plan":
                request = payload
                plan = self.service.analyze(request)
                validate_plan_for_request(plan, request)
                self._send_json(200, plan)
                self._log_request(status=200, request_id=request_id, latency_ms=(time.perf_counter()-started)*1000)
                return

            if self.path == "/plans":
                request = llc_request_to_run_request(payload)
                plan = self.service.analyze(request)
                validate_plan_for_request(plan, request)
                legacy = task_plan_to_task_plans(plan, request["original_prompt"])
                legacy['run_request_v1'] = request  # optional metadata; canonical /task-plan remains authoritative
                legacy['planning_diagnostics'] = {
                    'classifier_backend': self.service.backend,
                    'dimension_head_sources': (
                        {label: entry['selected_backend'] for label, entry in
                         self.service.classifier.model_mapping().items()}
                        if callable(getattr(self.service.classifier, 'model_mapping', None))
                        else None
                    ),
                    'splitter_backend': self.service.splitter_name,
                    'splitter_implementation': self.service.splitter_backend,
                    'splitter_artifact_sha256': self.service.splitter_artifact_sha256,
                    'strategy': self.service.decomposer.last_plan_strategy,
                    'fallback_reason': self.service.decomposer.last_fallback_reason,
                }
                self._send_json(200, legacy)
                self._log_request(status=200, request_id=request_id, latency_ms=(time.perf_counter()-started)*1000)
                return

            self._send_json(404, {"error": "NOT_FOUND"})
            self._log_request(status=404, error_code="NOT_FOUND", latency_ms=(time.perf_counter()-started)*1000)
        except AdapterError as exc:
            self._send_json(400, {"error": exc.code, "message": exc.message})
            self._log_request(status=400, error_code=exc.code, latency_ms=(time.perf_counter()-started)*1000)
        except TaskPlanValidationError as exc:
            self._send_json(422, {"error": "INVALID_TASK_PLAN", "message": str(exc)})
            self._log_request(status=422, error_code="INVALID_TASK_PLAN", latency_ms=(time.perf_counter()-started)*1000)
        except Exception as exc:
            self._send_json(500, {"error": "INTERNAL_ERROR", "message": str(exc)})
            self._log_request(status=500, error_code="INTERNAL_ERROR", latency_ms=(time.perf_counter()-started)*1000)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8101)
    parser.add_argument("--backend", choices=["best_per_dimension", "v5", "candidate_c", "best8", "hybrid_h1", "demo_mock"], default="best_per_dimension")
    parser.add_argument("--allow-demo-mock", action="store_true", help="Required for synthetic demo labels; never claim ML inference")
    parser.add_argument("--allow-research-backend", action="store_true",
                        help="Required for non-V5 classifier backends; research caveats remain explicit")
    parser.add_argument("--acknowledge-research", action="store_true",
                        help="Required for Best8 / Hybrid / best_per_dimension: V14 tokenizer parity not independently verified")
    parser.add_argument("--classifier", type=Path, default=None,
                        help="Optional absolute frozen official V5 joblib path only")
    parser.add_argument("--should-split-model", type=Path, default=PROJECT_ROOT / "machine_learning/data/models/dataB_600/structural_should_split_bundle.joblib")
    parser.add_argument("--boundary-model", type=Path, default=PROJECT_ROOT / "machine_learning/data/models/dataB_600/boundary_gold_independent_bundle.joblib")
    parser.add_argument("--learned-decomposition-model", type=Path, default=None)
    parser.add_argument("--learned-decomposition-sha256", default=None)
    parser.add_argument("--splitter", choices=["auto", "rule", "ml", "learned"], default="auto",
                        help="Auto prefers original DataB ML bundles; otherwise explicitly reports rule fallback")
    parser.add_argument("--enable-explicit-mixed", action="store_true", default=True)
    parser.add_argument("--disable-explicit-mixed", dest="enable_explicit_mixed", action="store_false")
    parser.add_argument("--enable-explicit-parallel", action="store_true", default=True)
    parser.add_argument("--disable-explicit-parallel", dest="enable_explicit_parallel", action="store_false")
    parser.add_argument("--api-key", default=os.environ.get("LY_API_KEY") or os.environ.get("SMARTTOKEN_LY_API_KEY"))
    parser.add_argument("--rate-limit", type=int, default=120)
    parser.add_argument("--rate-window-seconds", type=float, default=60.0)
    parser.add_argument("--log-path", default=str(PROJECT_ROOT / "machine_learning/logs/service.jsonl"))
    args = parser.parse_args()
    if args.rate_limit <= 0 or args.rate_window_seconds <= 0:
        raise ValueError("Rate limit/window must be positive")
    if args.host not in {"localhost", "127.0.0.1", "::1"} and not args.api_key:
        raise ValueError("Non-local bindings require --api-key or LY_API_KEY")
    Handler.service = DecomposerService(
        backend=args.backend,
        classifier_path=args.classifier,
        should_split_path=args.should_split_model,
        boundary_path=args.boundary_model,
        learned_decomposition_path=args.learned_decomposition_model,
        learned_decomposition_sha256=args.learned_decomposition_sha256,
        splitter=args.splitter,
        allow_research_backend=args.allow_research_backend,
        acknowledge_research=args.acknowledge_research,
        allow_demo_mock=args.allow_demo_mock,
        enable_explicit_mixed=args.enable_explicit_mixed,
        enable_explicit_parallel=args.enable_explicit_parallel,
    )
    Handler.auth_key = args.api_key
    Handler.rate_limit = args.rate_limit
    Handler.rate_window_seconds = args.rate_window_seconds
    Handler.log_path = Path(args.log_path)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"LY server http://{args.host}:{args.port}, backend={args.backend}, splitter={args.splitter}")
    server.serve_forever()


if __name__ == "__main__":
    main()
