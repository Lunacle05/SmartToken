"""Five-case end-to-end smoke test through the LLC Node gateway."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import socket
from pathlib import Path
from typing import Any, Dict, List


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PYTHON = Path(sys.executable)
NODE = Path(r"C:\Users\Lucinda\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe")


CASES: List[Dict[str, Any]] = [
    {
        "prompt_id": "MOCK-DIRECT-001",
        "original_prompt": "解释一下傅里叶变换。",
        "expected_steps": 1,
        "expected_dependencies": [],
    },
    {
        "prompt_id": "MOCK-SPLIT-002",
        "original_prompt": "先解释机器学习的基本概念，然后给出两个实际应用例子。",
        "expected_steps": 2,
        "expected_dependencies": ["T1"],
    },
    {
        "prompt_id": "MOCK-SPLIT-003",
        "original_prompt": "首先分析数据，然后生成趋势说明，最后给出两条建议。",
        "expected_steps": 3,
        "expected_dependencies": ["T1", "T2"],
    },
    {
        "prompt_id": "MOCK-PARALLEL-004",
        "original_prompt": "同时分析A方案和B方案，分别给出优缺点。",
        "expected_steps": 2,
        "expected_dependencies": [],
    },
    {
        "prompt_id": "MOCK-CONSTRAINT-005",
        "original_prompt": "先写Python计算增长率，然后用中文解释结果，最后给出两条建议。",
        "expected_steps": 3,
        "expected_dependencies": ["T1", "T2"],
    },
]


def wait_for(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.2)
    raise RuntimeError(f"service did not become ready: {url}")


def post_json(url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"unexpected HTTP status from {url}: {response.status}")
        return json.loads(response.read().decode("utf-8"))


def is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.2)
        return sock.connect_ex((host, port)) == 0


def validate_legacy_plan(case: Dict[str, Any], plan: Dict[str, Any]) -> None:
    if plan.get("schema_version") != "1.0":
        raise AssertionError("legacy schema_version must be 1.0")
    plans = plan.get("plans", [])
    if len(plans) != 1:
        raise AssertionError(f"expected one plan for {case['prompt_id']}")
    record = plans[0]
    if record.get("prompt_id") != case["prompt_id"]:
        raise AssertionError("prompt_id mismatch")
    if record.get("original_prompt") != case["original_prompt"]:
        raise AssertionError("original_prompt was not preserved")
    subtasks = record.get("subtasks", [])
    if len(subtasks) != case["expected_steps"]:
        raise AssertionError(
            f"expected {case['expected_steps']} steps, got {len(subtasks)}"
        )
    ids = [task.get("step_id") for task in subtasks]
    if ids != [f"T{index}" for index in range(1, len(subtasks) + 1)]:
        raise AssertionError(f"step IDs are not contiguous: {ids}")
    for task in subtasks:
        if not task.get("prompt_template"):
            raise AssertionError("prompt_template is empty")
        if not task.get("dimensions"):
            raise AssertionError("dimensions must not be empty")
        if not isinstance(task.get("depends_on"), list):
            raise AssertionError("depends_on must be an array")
        if not isinstance(task.get("context_from"), list):
            raise AssertionError("context_from must be an array")
    if case["expected_dependencies"]:
        for dependency in case["expected_dependencies"]:
            dependent = next(
                task for task in subtasks if dependency in task.get("depends_on", [])
            )
            context_ids = {
                context.get("step_id") for context in dependent.get("context_from", [])
            }
            if dependency not in context_ids:
                raise AssertionError(f"missing context_from for {dependency}")


def main() -> None:
    service = None
    if not is_port_open("127.0.0.1", 8101):
        api_key = "ly-e2e-test-key"
        service = subprocess.Popen(
            [
                str(PYTHON),
                "-X",
                "utf8",
                str(PROJECT_ROOT / "ly/scripts/serve.py"),
                "--host",
                "127.0.0.1",
                "--port",
                "8101",
                "--api-key",
                api_key,
                "--rate-limit",
                "120",
                "--log-path",
                str(PROJECT_ROOT / "ly/logs/e2e_mock.jsonl"),
            ],
            cwd=PROJECT_ROOT,
        )
    node_env = os.environ.copy()
    node_env.update(
        {
            "HOST": "127.0.0.1",
            "PORT": "3000",
            "ML_PLAN_SERVICE_URL": "http://127.0.0.1:8101/plans",
            "ML_SERVICE_API_KEY": "ly-e2e-test-key",
            "SMARTSPACE_ALLOW_UNAUTHENTICATED": "1",
        }
    )
    node = None
    if not is_port_open("127.0.0.1", 3000):
        node = subprocess.Popen(
            [str(NODE), str(PROJECT_ROOT / "llc/llm/server/index.js")],
            cwd=PROJECT_ROOT / "llc/frontend",
            env=node_env,
        )

    try:
        wait_for("http://127.0.0.1:8101/health")
        wait_for("http://127.0.0.1:3000/")
        for case in CASES:
            plan = post_json("http://127.0.0.1:3000/api/plans", case)
            validate_legacy_plan(case, plan)
            print(f"PASS {case['prompt_id']} steps={case['expected_steps']}")
        print("5-case LLC -> LY end-to-end smoke test: PASS")
    finally:
        if node is not None:
            node.terminate()
            try:
                node.wait(timeout=5)
            except subprocess.TimeoutExpired:
                node.kill()
        if service is not None:
            service.terminate()
            try:
                service.wait(timeout=5)
            except subprocess.TimeoutExpired:
                service.kill()


if __name__ == "__main__":
    main()
