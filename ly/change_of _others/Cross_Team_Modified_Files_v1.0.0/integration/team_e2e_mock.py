"""Run the first five Mock end-to-end handoff cases.

This is the Phase 2 contract-level smoke test. It exercises the frozen LY,
YJR, LLC, and SYH JSON contracts and the SYH optimizer/runner, but does not
call a real LLM provider.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from syh.src.handoff import Handoff
from syh.src.mocks import MockAdapter, mock_messages, mock_counter
from syh.src.optimizer.costs import CostPolicy


CASES = [
    "simple_direct",
    "sorting_2_steps",
    "interest_3_steps",
    "parallel_3_steps",
    "report_4_steps",
]


def run_case(case_dir: Path, output_dir: Path) -> Dict[str, Any]:
    bundle = Handoff.load(case_dir)
    request_id = bundle.data["request"]["request_id"]
    policy = CostPolicy(allow_unknown_quality=True)
    decision = bundle.optimize(policy=policy)
    adapter = MockAdapter()
    service = bundle.service(
        adapter=adapter,
        build_messages=mock_messages,
        count_input_tokens=mock_counter,
        policy=policy,
        log_path=output_dir / "calls.mock.jsonl",
    )
    result = service.run(bundle.data["request"])

    case_output = {
        "case": case_dir.name,
        "request_id": request_id,
        "decision_status": decision.get("status"),
        "run_status": result.get("status"),
        "mock_call_count": len(adapter.calls),
        "subtask_count": len(bundle.data["plan"]["subtasks"]),
        "contract_valid": True,
    }
    (output_dir / "OptimizationDecision.json").write_text(
        json.dumps(decision, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    (output_dir / "RunResult.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return case_output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases-dir",
        default=str(PROJECT_ROOT / "syh/examples/handoffs"),
    )
    parser.add_argument(
        "--out-dir",
        default=str(PROJECT_ROOT / "integration/reports/mock_5"),
    )
    args = parser.parse_args()

    cases_dir = Path(args.cases_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for case_name in CASES:
        case_dir = cases_dir / case_name
        if not case_dir.is_dir():
            raise FileNotFoundError(f"missing handoff case: {case_dir}")
        case_output_dir = out_dir / case_name
        case_output_dir.mkdir(parents=True, exist_ok=True)
        results.append(run_case(case_dir, case_output_dir))

    passed = all(
        item["contract_valid"]
        and item["decision_status"] in ("feasible", "completed")
        and item["run_status"] == "completed"
        for item in results
    )
    report = {
        "status": "PASS" if passed else "FAIL",
        "case_count": len(results),
        "passed_count": sum(
            1
            for item in results
            if item["contract_valid"]
            and item["decision_status"] in ("feasible", "completed")
            and item["run_status"] == "completed"
        ),
        "cases": results,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
