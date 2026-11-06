"""Run the unified 30-case internal end-to-end regression set."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from integration.team_e2e_internal_10 import run_case
from ly.src.task_decomposer.classifier import TaskClassifier
from ly.src.task_decomposer.ml_splitter import MlSplitter
from ly.src.task_decomposer.decomposer import TaskDecomposer
from yjr.src.model_catalog.catalog import Catalog
from yjr.src.model_catalog.real_catalog import RealCatalog


FOUR_STEP_PROMPT = "首先读取文件，然后清洗数据，接着生成图表，最后输出分析报告。"


def _load_cases() -> list[dict[str, str]]:
    path = PROJECT_ROOT / "ly/experiments/task_decomposer_regression.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    direct = [row for row in rows if row["expected_should_split"] == "0"][:15]
    split = [row for row in rows if row["expected_should_split"] == "1"][:14]
    cases = direct + split
    cases.append(
        {
            "case_id": "CUSTOM-4STEP",
            "prompt": FOUR_STEP_PROMPT,
            "expected_should_split": "1",
            "expected_task_count": "4",
            "expected_dependency_mode": "sequential",
            "expected_global_constraints": "",
        }
    )
    if len(cases) != 30:
        raise ValueError(f"expected 30 cases, got {len(cases)}")
    return cases


def _request(case_index: int, prompt: str) -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "request_id": f"internal-30-{case_index:03d}",
        "original_prompt": prompt,
        "constraints": {
            "budget_usd": 1.0,
            "quality_priority": "balanced",
            "max_subtasks": 4,
            "allow_split": True,
        },
        "generation": {
            "temperature": 0.2,
            "max_output_tokens": 512,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--classifier",
        default=str(
            PROJECT_ROOT
            / "ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/model_bundle.joblib"
        ),
    )
    parser.add_argument(
        "--should-split-model",
        default=str(
            PROJECT_ROOT
            / "ly/data/models/dataB_600/structural_should_split_bundle.joblib"
        ),
    )
    parser.add_argument(
        "--boundary-model",
        default=str(
            PROJECT_ROOT
            / "ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib"
        ),
    )
    parser.add_argument(
        "--models",
        default=str(PROJECT_ROOT / "syh/fixtures/03_models_YJR.json"),
    )
    parser.add_argument(
        "--out-dir",
        default=str(PROJECT_ROOT / "integration/reports/internal_30"),
    )
    args = parser.parse_args()

    classifier = TaskClassifier(args.classifier)
    splitter = MlSplitter(args.should_split_model, args.boundary_model)
    decomposer = TaskDecomposer(classifier, splitter)
    models = json.loads(Path(args.models).read_text(encoding="utf-8"))
    catalog = Catalog(models, allow_unknown_quality=True)
    real_catalog = RealCatalog()

    cases = _load_cases()
    out_dir = Path(args.out_dir)
    results = []
    for index, case in enumerate(cases, start=1):
        request = _request(index, case["prompt"])
        case_dir = out_dir / f"case_{index:03d}_{case['case_id']}"
        item = run_case(request, decomposer, catalog, case_dir, real_catalog)
        item["source_case_id"] = case["case_id"]
        item["expected_should_split"] = int(case["expected_should_split"])
        item["expected_task_count"] = int(case["expected_task_count"])
        item["expected_dependency_mode"] = case["expected_dependency_mode"]
        item["ly_split_correct"] = (
            (item["task_count"] > 0) == bool(item["expected_should_split"])
        )
        results.append(item)

    passed = all(item["run_status"] == "completed" for item in results)
    split_correct = sum(item["ly_split_correct"] for item in results)
    summary = {
        "status": "PASS" if passed else "FAIL",
        "case_count": len(results),
        "passed_count": sum(item["run_status"] == "completed" for item in results),
        "ly_split_correct": split_correct,
        "ly_split_accuracy": split_correct / len(results),
        "llm_adapter": "mock",
        "chain_boundary": "real LY/YJR/LLC-predictor/SYH internals; mock LLM adapter only",
        "real_catalog_boundary": "RealCatalog audit attached; execution still uses mock catalog because all real models are unverified",
        "cases": results,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
