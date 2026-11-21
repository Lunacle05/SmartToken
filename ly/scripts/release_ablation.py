"""Reproducible Rule vs trained ML vs ML-first-safe-fallback evaluation.

Uses ONLY the already present 100 reviewed Data B records.  The deterministic
zero-label classifier isolates split decision / DAG geometry; it is *not* an
accuracy evaluation of the eight-label classifier.  The reviewer Gold overlaps
historic model development; do not call this a new independent blind test.

Run from repo root:
 python ly/scripts/release_ablation.py --out-dir ly/release_evidence
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.ml_splitter import MlSplitter
from ly.src.task_decomposer.validator import validate_plan_for_request

GOLD = ROOT / "ly/data/eval/gold_independent/gold_independent_v1.csv"
SHOULD = ROOT / "ly/data/models/dataB_600/structural_should_split_bundle.joblib"
BOUNDARY = ROOT / "ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib"


class ZeroLabelsFixture:
    """No classifier performance claims: deterministic fixture for all methods."""
    def classify(self, text, context=""):
        return {"dimensions": [], "dimension_confidence": {}}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relation_mode(tasks) -> str:
    if not tasks:
        return "none"
    if all(not task["depends_on"] for task in tasks):
        return "parallel"
    if all(task["depends_on"] == ([] if i == 0 else [f"T{i}"])
           for i, task in enumerate(tasks)):
        return "sequential"
    return "mixed"


def evaluate(rows, splitter, *, allow_fallback=True):
    success = Counter()
    strategies = Counter()
    results = []
    for row in rows:
        prompt = row["prompt"]
        planner = TaskDecomposer(ZeroLabelsFixture(), splitter=splitter,
                                 allow_rule_fallback=allow_fallback)
        request = {"schema_version": "1.0", "request_id": row["review_id"],
                   "original_prompt": prompt,
                   "constraints": {"budget_usd": 0.05, "quality_priority": "balanced",
                                   "max_subtasks": 4, "allow_split": True},
                   "generation": {"temperature": 0.2, "max_output_tokens": 1024}}
        plan = planner.analyze(request)
        validate_plan_for_request(plan, request)
        predicted_count = len(plan["subtasks"]) if plan["subtasks"] else 1
        predicted_split = int(bool(plan["subtasks"]))
        predicted_mode = relation_mode(plan["subtasks"])
        actual_count = int(row["reviewer_task_count"])
        actual_split = int(row["reviewer_should_split"])
        actual_mode = row["reviewer_dependency_mode"]
        success["n"] += 1
        success["valid_plan"] += 1
        success["split_correct"] += int(predicted_split == actual_split)
        success["count_correct"] += int(predicted_count == actual_count)
        success["mode_correct"] += int(predicted_mode == actual_mode)
        strategies[planner.last_plan_strategy] += 1
        results.append({"review_id": row["review_id"], "gold_split": actual_split,
                        "predicted_split": predicted_split, "gold_count": actual_count,
                        "predicted_count": predicted_count, "gold_mode": actual_mode,
                        "predicted_mode": predicted_mode,
                        "planning_strategy": planner.last_plan_strategy,
                        "fallback_reason": planner.last_fallback_reason or ""})
    return {"metrics": {k: int(v) for k, v in success.items()},
            "strategies": dict(strategies), "predictions": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "ly/release_evidence")
    args = parser.parse_args()
    with GOLD.open(encoding="utf-8-sig", newline="") as stream:
        gold_rows = list(csv.DictReader(stream))
    splitter = MlSplitter(SHOULD, BOUNDARY)
    models = {"rule_only": None, "ml_only_safe_dag": splitter,
              "ml_first_safe_fallback": splitter}
    results = {}
    for name, model in models.items():
        results[name] = evaluate(gold_rows, model,
                                 allow_fallback=name == "ml_first_safe_fallback")
    summary = {
        "evidence_type": "EXISTING_REVIEWED_DATA_B_REGRESSION_NOT_NEW_BLIND_TEST",
        "disclaimer": "Fixture labels isolate split and dependency; they do not measure eight-label classifier accuracy.",
        "dataset_rows": len(gold_rows), "gold_source_sha256": sha256(GOLD),
        "model_shas": {"should_split": sha256(SHOULD), "boundary": sha256(BOUNDARY)},
        "splitter_evidence": splitter.provenance,
        "methods": {k: {"metrics": v["metrics"], "strategies": v["strategies"]}
                    for k, v in results.items()},
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "split_ablation.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (args.out_dir / "split_ablation_per_case.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=["method", *results["rule_only"]["predictions"][0]])
        writer.writeheader()
        for method, content in results.items():
            for record in content["predictions"]:
                writer.writerow({"method": method, **record})
    for method, content in results.items():
        print(method, content["metrics"], content["strategies"])
    print("Wrote", args.out_dir)


if __name__ == "__main__":
    main()
