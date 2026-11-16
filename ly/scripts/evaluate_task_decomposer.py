"""Run 30-case end-to-end regression for rule and ML decomposers."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ly.src.task_decomposer.classifier import TaskClassifier
from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.ml_splitter import MlSplitter
from ly.src.task_decomposer.validator import TaskPlanValidationError, validate_plan_for_request


def _request(case: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "request_id": case["case_id"],
        "original_prompt": case["prompt"],
        "constraints": {
            "budget_usd": 0.1,
            "quality_priority": "balanced",
            "max_subtasks": 4,
            "allow_split": True,
        },
        "generation": {"temperature": 0.2, "max_output_tokens": 1024},
    }


def _dependency_mode(plan: Dict[str, Any]) -> str:
    subtasks = plan["subtasks"]
    if not subtasks:
        return "none"
    if all(not task["depends_on"] for task in subtasks):
        return "parallel"
    return "sequential"


def _evaluate_mode(
    cases: pd.DataFrame,
    decomposer: TaskDecomposer,
    mode: str,
) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    valid_count = 0
    should_split_correct = 0
    task_count_exact = 0
    dependency_correct = 0
    constraint_correct = 0
    task_count_absolute_error: List[int] = []

    for case in cases.to_dict("records"):
        request = _request(case)
        try:
            plan = decomposer.analyze(request)
            validate_plan_for_request(plan, request)
            valid = True
        except TaskPlanValidationError:
            plan = {"subtasks": [], "direct_task": {}}
            valid = False

        predicted_split = int(bool(plan.get("subtasks")))
        predicted_count = len(plan.get("subtasks", []))
        predicted_mode = _dependency_mode(plan)
        all_tasks = [plan.get("direct_task", {})] + list(plan.get("subtasks", []))
        instructions = " || ".join(task.get("instruction", "") for task in all_tasks)
        expected_constraints = str(case.get("expected_global_constraints", "") or "")
        predicted_constraint_ok = True
        if expected_constraints:
            predicted_constraint_ok = all(
                constraint in instructions for constraint in expected_constraints.split("；")
            )

        valid_count += int(valid)
        should_split_correct += int(predicted_split == int(case["expected_should_split"]))
        task_count_exact += int(predicted_count == int(case["expected_task_count"]))
        task_count_absolute_error.append(abs(predicted_count - int(case["expected_task_count"])))
        dependency_correct += int(predicted_mode == case["expected_dependency_mode"])
        constraint_correct += int(predicted_constraint_ok)

        records.append(
            {
                "case_id": case["case_id"],
                "mode": mode,
                "prompt": case["prompt"],
                "expected_should_split": int(case["expected_should_split"]),
                "predicted_should_split": predicted_split,
                "expected_task_count": int(case["expected_task_count"]),
                "predicted_task_count": predicted_count,
                "expected_dependency_mode": case["expected_dependency_mode"],
                "predicted_dependency_mode": predicted_mode,
                "taskplan_valid": int(valid),
                "constraint_preserved": int(predicted_constraint_ok),
                "instructions": instructions,
                "fallback_reason": decomposer.last_fallback_reason,
            }
        )

    total = len(cases)
    metrics = {
        "mode": mode,
        "cases": int(total),
        "taskplan_valid_rate": valid_count / total,
        "should_split_accuracy": should_split_correct / total,
        "task_count_exact_match": task_count_exact / total,
        "task_count_mae": sum(task_count_absolute_error) / total,
        "dependency_mode_accuracy": dependency_correct / total,
        "constraint_preservation_rate": constraint_correct / total,
    }
    return records, metrics


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default=str(PROJECT_ROOT / "ly/experiments/task_decomposer_regression.csv"))
    parser.add_argument("--classifier", default=str(PROJECT_ROOT / "ly/data/models/task_classifier/logreg/model_bundle.joblib"))
    parser.add_argument("--should-split-model", default=str(PROJECT_ROOT / "ly/data/models/dataB_600/structural_should_split_bundle.joblib"))
    parser.add_argument(
        "--boundary-model",
        default=str(
            PROJECT_ROOT
            / "ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib"
        ),
    )
    parser.add_argument("--predictions", default=str(PROJECT_ROOT / "ly/experiments/task_decomposer_regression_results.csv"))
    parser.add_argument("--report", default=str(PROJECT_ROOT / "ly/experiments/task_decomposer_regression_metrics.json"))
    args = parser.parse_args()

    cases = pd.read_csv(args.cases).fillna("")
    classifier = TaskClassifier(args.classifier)
    rule_decomposer = TaskDecomposer(classifier)
    ml_splitter = MlSplitter(args.should_split_model, args.boundary_model)
    ml_decomposer = TaskDecomposer(classifier, splitter=ml_splitter)

    rule_records, rule_metrics = _evaluate_mode(cases, rule_decomposer, "rule")
    ml_records, ml_metrics = _evaluate_mode(cases, ml_decomposer, "ml")

    all_records = rule_records + ml_records
    pd.DataFrame(all_records).to_csv(args.predictions, index=False, encoding="utf-8-sig")
    report = {
        "case_count": int(len(cases)),
        "rule": rule_metrics,
        "ml": ml_metrics,
    }
    Path(args.report).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
