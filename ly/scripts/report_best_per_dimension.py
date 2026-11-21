"""Report frozen per-dimension model selection without training or new samples.

Selection: existing 48-item validation F1 (pre-SPM-fix research artifact).
Read-only comparison: existing separate 48-item research_test predictions.
Neither set is independently certified human-blind Gold, and historical
Best8 tokenization parity is unverified. Scores must not be misrepresented.
"""
from __future__ import annotations
import csv
import hashlib
import json
from pathlib import Path

from ly.src.task_decomposer.head_selector import PROJECT_ROOT, load_frozen_selection
from ly.scripts.score_frozen_predictions import score

ROOT = PROJECT_ROOT
BASE = ROOT / "ly/data/datasets/v051_320"
PRE = BASE / "frozen_four_backend_eval_PRE_SPM_FIX"
PRED = PRE / "research_test_predictions.csv"
LABELS = BASE / "TEST_GOLD_PRIVATE/test_labels.csv"
DIMS = ("coding", "math", "reasoning", "knowledge", "multimodal",
        "multilingual", "agents", "instruction_following")


def report() -> dict:
    manifest = load_frozen_selection()
    chosen = manifest["selected_backend_by_dimension"]
    with PRED.open(encoding="utf-8-sig", newline="") as fp:
        rows = list(csv.DictReader(fp))
    with LABELS.open(encoding="utf-8-sig", newline="") as fp:
        gold = {r["sample_id"]: r for r in csv.DictReader(fp)}
    indexed = {}
    for row in rows:
        key = (row["model_id"], row["sample_id"], row["dimension"])
        if key in indexed:
            raise ValueError("duplicate frozen prediction " + str(key))
        indexed[key] = row
    if len(gold) != 48:
        raise ValueError("expected frozen 48-item research test; no replacements permitted")
    per = {}
    tp_total = fp_total = fn_total = 0
    full_match = 0
    for label in DIMS:
        source = chosen[label]
        tp = fp = fn = tn = 0
        for sid, target in gold.items():
            data = indexed[source, sid, label]
            predicted = int(data["prediction"])
            actual = int(target[label])
            if predicted != int(float(data["raw_score"]) >= float(data["threshold"])):
                raise ValueError("frozen prediction disagrees with saved threshold")
            if predicted and actual:
                tp += 1
            elif predicted:
                fp += 1
            elif actual:
                fn += 1
            else:
                tn += 1
        tp_total += tp
        fp_total += fp
        fn_total += fn
        f1 = 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0
        per[label] = {
            "backend": source, "f1": f1, "tp": tp, "fp": fp, "fn": fn,
            "tn": tn, "positive_support": tp+fn,
            "validation_selection_f1": manifest["per_dimension_validation"][label]["selected_f1"],
        }
    for sid, target in gold.items():
        if all(
            int(indexed[chosen[dim], sid, dim]["prediction"]) == int(target[dim])
            for dim in DIMS
        ):
            full_match += 1
    prior = score(PRED, LABELS)["models"]
    return {
        "label": "EXISTING_AI_ASSISTED_RESEARCH_TEST_PREDICTIONS_PRE_SPM_FIX",
        "independent_new_blind_test": False,
        "runtime_best8_tokenizer_parity_verified": False,
        "selection_source": manifest["benchmark"],
        "selected_backend_by_dimension": chosen,
        "validation_selected_macro_f1": manifest["selected_validation_macro_f1"],
        "research_test_selected_macro_f1": sum(x["f1"] for x in per.values()) / 8,
        "research_test_selected_micro_f1": 2*tp_total / (2*tp_total+fp_total+fn_total),
        "research_test_selected_exact_match": full_match / len(gold),
        "research_test_existing_backend_macro_f1": {
            name: prior[name]["macro_f1"] for name in manifest["candidate_backends"]
        },
        "research_test_by_dimension": per,
        "prediction_sha256": hashlib.sha256(PRED.read_bytes()).hexdigest(),
        "label_sha256": hashlib.sha256(LABELS.read_bytes()).hexdigest(),
        "limitation": "Research-only evidence: do not claim these values prove new-runtime generalization."
    }


def main():
    result = report()
    out = ROOT / "ly/release_evidence/best_per_dimension_existing_evidence.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Existing validation selected Macro-F1: {result['validation_selected_macro_f1']:.6f}")
    print(f"Existing research-test Macro-F1 (read-only): {result['research_test_selected_macro_f1']:.6f}")
    print(f"Research-test exact eight-label match: {result['research_test_selected_exact_match']:.2%}")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
