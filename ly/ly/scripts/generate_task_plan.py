"""Generate a TaskPlan JSON file from a RunRequest JSON file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ly.src.task_decomposer.classifier import TaskClassifier
from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.ml_splitter import MlSplitter


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True, help="Path to RunRequest JSON")
    parser.add_argument(
        "--model",
        default=str(
            PROJECT_ROOT
            / "ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/model_bundle.joblib"
        ),
    )
    parser.add_argument("--splitter", choices=["rule", "ml"], default="ml")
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
    parser.add_argument("--out", default=str(PROJECT_ROOT / "ly/TaskPlan.json"))
    args = parser.parse_args()

    request_path = Path(args.request)
    output_path = Path(args.out)
    request = json.loads(request_path.read_text(encoding="utf-8"))

    classifier = TaskClassifier(args.model)
    splitter = None
    if args.splitter == "ml":
        splitter = MlSplitter(args.should_split_model, args.boundary_model)
    decomposer = TaskDecomposer(classifier, splitter=splitter)
    plan = decomposer.analyze(request)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"saved -> {output_path}")
    if decomposer.last_fallback_reason:
        print(f"fallback reason -> {decomposer.last_fallback_reason}")


if __name__ == "__main__":
    main()
