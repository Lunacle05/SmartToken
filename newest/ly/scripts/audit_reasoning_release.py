"""Read-only v0.5.1 reasoning threshold / precision-guard comparison.

Threshold choices are computed only on frozen validation predictions. The
research-test sample is evaluated read-only and is NEVER searched for a
"winning" threshold. Do not edit original label or prediction files.
"""
import csv, hashlib, json
from pathlib import Path
from ly.src.task_decomposer.reasoning_policy import (
    PROJECT_ROOT, load_calibration, suppress_plain_retrieval_reasoning
)

ROOT = PROJECT_ROOT / "ly/data/datasets/v051_320"
PRED = ROOT / "frozen_four_backend_eval_PRE_SPM_FIX"

def load_rows(stage):
    preds = (PRED / ("validation_predictions.csv" if stage == "validation"
                     else "research_test_predictions.csv"))
    labels = (ROOT / ("validation.csv" if stage == "validation"
                      else "TEST_GOLD_PRIVATE/test_labels.csv"))
    with labels.open(encoding="utf-8-sig", newline="") as f:
        reference = {r["sample_id"]: r for r in csv.DictReader(f)}
    with preds.open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f)
                if r["model_id"] == "candidate_c" and r["dimension"] == "reasoning"]
    if len(rows) != len(reference) or len(reference) != 48:
        raise ValueError("unexpected frozen research sample coverage")
    for row in rows:
        if row["sample_id"] not in reference:
            raise ValueError("unmatched ID")
    return [(float(r["raw_score"]), int(reference[r["sample_id"]]["reasoning"]),
             reference[r["sample_id"]].get("text", "")) for r in rows], {
             "predictions_sha256":hashlib.sha256(preds.read_bytes()).hexdigest(),
             "labels_sha256":hashlib.sha256(labels.read_bytes()).hexdigest(),
             "n": len(rows)}

def metrics(rows, threshold, negative_guard=False):
    tp=fp=tn=fn=0
    for score, label, text in rows:
        pred = score >= threshold
        if pred and negative_guard:
            pred = not suppress_plain_retrieval_reasoning(text, score, threshold)
        if pred and label: tp+=1
        elif pred: fp+=1
        elif label: fn+=1
        else: tn+=1
    f1 = 2*tp/(2*tp+fp+fn) if tp+fp+fn else 0.0
    return {"threshold":threshold,"negative_guard":negative_guard,
            "tp":tp,"fp":fp,"fn":fn,"tn":tn,"precision":tp/(tp+fp) if tp+fp else 0.0,
            "recall":tp/(tp+fn) if tp+fn else 0.0,"f1":f1}

def report():
    cfg = load_calibration()
    val, val_hashes = load_rows("validation")
    test, test_hashes = load_rows("research_test")
    options = [round(x/100, 2) for x in range(45, 91, 5)]
    val_scores = {f"{t:.2f}":metrics(val,t) for t in options}
    # Choose on Validation only. Tie: prefer smallest threshold among equals.
    best = max(options,key=lambda x: val_scores[f"{x:.2f}"]["f1"])
    assert abs(best - cfg["candidate_threshold"]) < 1e-9, (best, cfg["candidate_threshold"])
    original = cfg["original_threshold"]
    return {
        "source": "EXISTING_V051_AI_ASSISTED_FROZEN_RESEARCH_PRE_SPM_FIX",
        "validation": {"hashes":val_hashes,"current":metrics(val,original),
                       "candidate":metrics(val,best),
                       "candidate_with_optional_negative_guard":metrics(val,best,True),
                       "grid_sweep":val_scores},
        "existing_research_test_READ_ONLY": {"hashes":test_hashes,
                          "current":metrics(test,original),
                          "candidate":metrics(test,best),
                          "candidate_with_optional_negative_guard":metrics(test,best,True)},
        "not_a_new_blind_test":True,
        "threshold_selected_using_research_test":False,
        "label_policy_version":"v0.5.1",
        "note":"When team labels were widened after v0.5.1, reconcile policy before activating 0.80."
    }

if __name__ == "__main__":
    result = report()
    path = PROJECT_ROOT / "ly/release_evidence/reasoning_threshold_ablation.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for section in ("validation","existing_research_test_READ_ONLY"):
        print(section)
        for key in ("current","candidate","candidate_with_optional_negative_guard"):
            row=result[section][key]
            print(" ",key,"threshold=",row["threshold"],"TP/FP/FN=",
                  row["tp"],row["fp"],row["fn"],"F1=",f"{row['f1']:.4f}")
    print("Wrote",path)
