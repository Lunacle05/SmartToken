"""Fail-closed HTTP boundary for LY's frozen eight-head / Data B ML planner.

This client only accepts a loopback /task-plan URL. It checks /health on every
request to reject accidental V5/LLC/demo fallback, and validates the unchanged
RunRequest/TaskPlan V1.0 objects. It never calls a paid LLM itself.
"""
from __future__ import annotations

from http.client import HTTPConnection, HTTPException
import json
import os
from urllib.parse import urlsplit

from optimization.src.contracts import ContractError, validate_request


class TaskAnalysisClient:
    def __init__(self, endpoint: str, api_key: str, *, timeout: float = 30.0,
                 connection_factory=HTTPConnection):
        url = urlsplit(endpoint)
        if (url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost", "::1")
                or url.username or url.password or url.query or url.fragment
                or url.path != "/task-plan"):
            raise ContractError("LY endpoint must be a loopback HTTP /task-plan URL",
                                "LY_NOT_CONFIGURED")
        if not isinstance(api_key, str) or not api_key.strip():
            raise ContractError("LY service Bearer key is required", "LY_NOT_CONFIGURED")
        if not isinstance(timeout, (int, float)) or timeout <= 0 or timeout > 120:
            raise ContractError("Invalid LY timeout", "LY_NOT_CONFIGURED")
        self.host, self.port = url.hostname, url.port or 80
        self.api_key, self.timeout = api_key, float(timeout)
        self.connection_factory = connection_factory
        self.last_health = None

    @classmethod
    def from_env(cls):
        endpoint = os.environ.get("SMARTTOKEN_LY_TASKPLAN_URL",
                                  "http://127.0.0.1:8101/task-plan")
        key = os.environ.get("SMARTTOKEN_LY_API_KEY") or os.environ.get("SMARTTOKEN_API_KEY")
        return cls(endpoint, key)

    def _request(self, method: str, path: str, payload=None):
        conn = self.connection_factory(self.host, self.port, timeout=self.timeout)
        headers = {"Accept": "application/json",
                   "Authorization": f"Bearer {self.api_key}"}
        body = None
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
            if len(body) > 1024 * 1024:
                raise ContractError("LY request too large", "INVALID_REQUEST")
            headers["Content-Type"] = "application/json"
        try:
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            status = response.status
            data = response.read(1024 * 1024 + 1)
            if len(data) > 1024 * 1024:
                raise ContractError("LY response too large", "LY_UPSTREAM_INVALID")
            if status == 401 or status == 403:
                raise ContractError("LY authentication failed", "LY_AUTH_FAILED")
            if status != 200:
                raise ContractError(f"LY returned HTTP {status}", "LY_UPSTREAM_UNAVAILABLE")
            if "application/json" not in (response.getheader("Content-Type") or "").lower():
                raise ContractError("LY did not return JSON", "LY_UPSTREAM_INVALID")
            try:
                document = json.loads(data)
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ContractError("LY returned invalid JSON", "LY_UPSTREAM_INVALID") from exc
            if not isinstance(document, dict):
                raise ContractError("LY returned a non-object", "LY_UPSTREAM_INVALID")
            return document
        except (OSError, TimeoutError, HTTPException) as exc:
            raise ContractError("LY connection unavailable", "LY_UPSTREAM_UNAVAILABLE") from exc
        finally:
            conn.close()

    def health(self):
        from machine_learning.src.task_decomposer.schema import DIMENSIONS
        health = self._request("GET", "/health")
        mapping = health.get("dimension_head_mapping")
        if not (health.get("status") == "ok"
                and health.get("backend") == "best_per_dimension"
                and health.get("splitter") == "ml"
                and health.get("classifier_model_loaded") is True
                and health.get("splitter_model_loaded") is True
                and isinstance(mapping, dict) and set(mapping) == set(DIMENSIONS)
                and all(isinstance(x, dict) and x.get("selected_backend")
                        in ("candidate_c", "v5", "best8", "hybrid_h1")
                        for x in mapping.values())):
            raise ContractError(
                "LY health is not the verified eight-head ML splitter service",
                "LY_BACKEND_MISMATCH"
            )
        self.last_health = health
        return health

    def analyze(self, request):
        from machine_learning.src.task_decomposer.validator import (
            TaskPlanValidationError, validate_plan_for_request,
        )
        validate_request(request)
        self.health()  # fail-closed if the configured service changed modes
        plan = self._request("POST", "/task-plan", request)
        try:
            validate_plan_for_request(plan, request)
        except (TaskPlanValidationError, KeyError, TypeError, ValueError) as exc:
            raise ContractError("LY returned an invalid TaskPlan", "INVALID_DAG") from exc
        return plan
