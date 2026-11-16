"""Integration tests for LY service authentication, rate limiting, and logging."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PYTHON = Path(sys.executable)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.1)
    raise RuntimeError(f"service did not become ready: {url}")


def _request(
    url: str,
    *,
    method: str = "GET",
    payload: dict | None = None,
    token: str | None = None,
) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


class ServiceHardeningTests(unittest.TestCase):
    def test_auth_rate_limit_and_logging(self):
        port = _free_port()
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = Path(temp_dir) / "service.jsonl"
            process = subprocess.Popen(
                [
                    str(PYTHON),
                    "-X",
                    "utf8",
                    str(PROJECT_ROOT / "ly/scripts/serve.py"),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "--classifier",
                    str(
                        PROJECT_ROOT
                        / "ly/data/models/task_classifier/logreg/model_bundle.joblib"
                    ),
                    "--should-split-model",
                    str(
                        PROJECT_ROOT
                        / "ly/data/models/dataB_600/structural_should_split_bundle.joblib"
                    ),
                    "--boundary-model",
                    str(
                        PROJECT_ROOT
                        / "ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib"
                    ),
                    "--splitter",
                    "rule",
                    "--api-key",
                    "test-key",
                    "--rate-limit",
                    "4",
                    "--rate-window-seconds",
                    "60",
                    "--log-path",
                    str(log_path),
                ],
                cwd=PROJECT_ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            try:
                base = f"http://127.0.0.1:{port}"
                _wait_for(f"{base}/health")
                status, _ = _request(f"{base}/health")
                self.assertEqual(status, 200)

                payload = {
                    "schema_version": "1.0",
                    "request_id": "hardening-test",
                    "original_prompt": "解释数据库索引。",
                    "constraints": {
                        "budget_usd": 1,
                        "quality_priority": "balanced",
                        "max_subtasks": 4,
                        "allow_split": True,
                    },
                    "generation": {
                        "temperature": 0.2,
                        "max_output_tokens": 128,
                    },
                }
                status, body = _request(
                    f"{base}/task-plan", method="POST", payload=payload
                )
                self.assertEqual(status, 401)
                self.assertEqual(body["error"], "UNAUTHORIZED")

                status, body = _request(
                    f"{base}/task-plan", method="POST", payload=payload, token="test-key"
                )
                self.assertEqual(status, 200)
                self.assertEqual(body["request_id"], "hardening-test")

                status, body = _request(f"{base}/health")
                self.assertEqual(status, 429)
                self.assertEqual(body["error"], "RATE_LIMITED")

                self.assertTrue(log_path.exists())
                lines = log_path.read_text(encoding="utf-8").splitlines()
                self.assertEqual(len(lines), 5)
                records = [json.loads(line) for line in lines]
                self.assertEqual(
                    [record["status"] for record in records],
                    [200, 200, 401, 200, 429],
                )
                self.assertEqual(records[3]["request_id"], "hardening-test")
                self.assertNotIn("解释数据库索引", "\n".join(lines))
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()


if __name__ == "__main__":
    unittest.main()
