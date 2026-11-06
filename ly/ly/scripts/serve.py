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

from ly.src.task_decomposer.adapter import (
    AdapterError,
    llc_request_to_run_request,
    task_plan_to_task_plans,
)
from ly.src.task_decomposer.classifier import TaskClassifier
from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.ml_splitter import MlSplitter
from ly.src.task_decomposer.validator import (
    TaskPlanValidationError,
    validate_plan_for_request,
)


class DecomposerService:
    def __init__(
        self,
        classifier_path: Path,
        should_split_path: Path,
        boundary_path: Path,
        splitter: str = "ml",
    ) -> None:
        self.classifier = TaskClassifier(classifier_path)
        self.splitter_name = splitter
        if splitter == "ml":
            self.splitter = MlSplitter(should_split_path, boundary_path)
        elif splitter == "rule":
            self.splitter = None
        else:
            raise ValueError(f"unsupported splitter: {splitter}")
        self.decomposer = TaskDecomposer(self.classifier, splitter=self.splitter)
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
                    "models_loaded": True,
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8101)
    parser.add_argument(
        "--classifier",
        default=str(
            PROJECT_ROOT
            / "ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/model_bundle.joblib"
        ),
    )
    parser.add_argument(
        "--should-split-model",
        default=str(PROJECT_ROOT / "ly/data/models/dataB_600/structural_should_split_bundle.joblib"),
    )
    parser.add_argument(
        "--boundary-model",
        default=str(
            PROJECT_ROOT
            / "ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib"
        ),
    )
    parser.add_argument("--splitter", choices=["ml", "rule"], default="ml")
    parser.add_argument(
        "--api-key",
        default=os.environ.get("LY_API_KEY") or os.environ.get("SMARTTOKEN_LY_API_KEY"),
        help="Bearer API key; when set, /task-plan and /plans require authentication",
    )
    parser.add_argument("--rate-limit", type=int, default=120)
    parser.add_argument("--rate-window-seconds", type=float, default=60.0)
    parser.add_argument(
        "--log-path",
        default=str(PROJECT_ROOT / "ly/logs/service.jsonl"),
    )
    args = parser.parse_args()

    if args.rate_limit <= 0:
        raise ValueError("--rate-limit must be positive")
    if args.rate_window_seconds <= 0:
        raise ValueError("--rate-window-seconds must be positive")

    Handler.service = DecomposerService(
        classifier_path=Path(args.classifier),
        should_split_path=Path(args.should_split_model),
        boundary_path=Path(args.boundary_model),
        splitter=args.splitter,
    )
    Handler.auth_key = args.api_key
    Handler.rate_limit = args.rate_limit
    Handler.rate_window_seconds = args.rate_window_seconds
    Handler.log_path = Path(args.log_path)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(
        f"Task Decomposer service: http://{args.host}:{args.port} "
        f"(splitter={args.splitter}, auth={'enabled' if args.api_key else 'disabled'}, "
        f"rate_limit={args.rate_limit}/{args.rate_window_seconds}s)"
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
