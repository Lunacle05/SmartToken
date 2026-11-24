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
from ly.src.task_decomposer.demo_classifier import DemoRuleClassifier
from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.ml_splitter import MlSplitter
from ly.src.task_decomposer.research_backends import build_classifier


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True, help="Path to RunRequest JSON")
    parser.add_argument("--model", default=None, help="Explicit legacy classifier path; only with --backend v5")
    parser.add_argument("--backend", choices=["best_per_dimension", "v5", "candidate_c", "best8", "hybrid_h1", "demo_mock"], default="best_per_dimension")
    parser.add_argument("--allow-demo-mock", action="store_true", help="Explicitly opt into synthetic rule labels")
    parser.add_argument("--allow-research-backend", action="store_true", help="Explicit acceptance of research-only head choices")
    parser.add_argument("--accept-unverified-encoder", action="store_true", help="Research only; tokenizer parity not proven")
    parser.add_argument("--enable-explicit-mixed", action="store_true", default=True)
    parser.add_argument("--disable-explicit-mixed", dest="enable_explicit_mixed", action="store_false")
    parser.add_argument("--enable-explicit-parallel", action="store_true", default=True)
    parser.add_argument("--disable-explicit-parallel", dest="enable_explicit_parallel", action="store_false")
    parser.add_argument("--splitter", choices=["auto", "rule", "ml"], default="auto")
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

    if args.backend == "demo_mock" and not args.allow_demo_mock:
        parser.error("DEMO backend requires --allow-demo-mock")
    if args.backend not in ("v5", "demo_mock") and not args.allow_research_backend:
        parser.error("Research backends require --allow-research-backend")
    if args.model and args.backend != "v5":
        parser.error("--model may only be used with --backend v5")
    classifier = (DemoRuleClassifier() if args.backend == "demo_mock" else
                  TaskClassifier(args.model) if args.model else build_classifier(
        args.backend, accept_unverified_encoder=args.accept_unverified_encoder
    ))
    splitter = None
    ml_available = Path(args.should_split_model).is_file() and Path(args.boundary_model).is_file()
    if args.splitter == "ml" and not ml_available:
        parser.error("Requested trained ML splitter, but original Data B model bundles are missing")
    if args.splitter == "ml" or (args.splitter == "auto" and ml_available):
        splitter = MlSplitter(args.should_split_model, args.boundary_model)
        print("Split strategy: trained Data B ML models")
    else:
        print("Split strategy: RULE/TEMPLATE (Data B ML models unavailable or explicitly disabled)")
    decomposer = TaskDecomposer(
        classifier, splitter=splitter,
        enable_explicit_mixed=args.enable_explicit_mixed,
        enable_explicit_parallel_objects=args.enable_explicit_parallel,
    )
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
