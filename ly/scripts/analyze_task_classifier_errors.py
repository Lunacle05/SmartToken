"""Analyze per-label errors from the production classifier test predictions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd


LABEL_COLS = [
    "coding",
    "math",
    "reasoning",
    "knowledge",
    "multimodal",
    "multilingual",
    "agents",
    "instruction_following",
]


def _error_kind(true_value: int, predicted_value: int) -> str:
    if true_value == 1 and predicted_value == 0:
        return "false_negative"
    if true_value == 0 and predicted_value == 1:
        return "false_positive"
    return "correct"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--predictions",
        default="ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/test_predictions.parquet",
    )
    parser.add_argument(
        "--test-data",
        default="../data/splits_external_reviewed/dataA_test.parquet",
    )
    parser.add_argument(
        "--out-dir",
        default="ly/experiments/error_analysis_v1",
    )
    args = parser.parse_args()

    predictions = pd.read_parquet(args.predictions)
    test = pd.read_parquet(args.test_data)
    test = test[test["label_source"] == "human_reviewed"].copy()
    merged = predictions.merge(
        test[["sample_id", "current_message", "context"]],
        on="sample_id",
        how="left",
        validate="one_to_one",
    )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    per_label: Dict[str, Any] = {}
    all_error_rows = []
    for label in LABEL_COLS:
        true_col = label
        pred_col = f"{label}_prediction"
        prob_col = f"{label}_probability"
        error_col = f"{label}_error"
        frame = merged[[label, pred_col, prob_col, error_col]].copy()
        frame["error_kind"] = frame.apply(
            lambda row: _error_kind(int(row[true_col]), int(row[pred_col])),
            axis=1,
        )
        counts = frame["error_kind"].value_counts().to_dict()
        per_label[label] = {
            "support": int(len(frame)),
            "positive_support": int(frame[true_col].sum()),
            "false_positive": int(counts.get("false_positive", 0)),
            "false_negative": int(counts.get("false_negative", 0)),
            "correct": int(counts.get("correct", 0)),
        }

        error_rows = merged[merged[error_col] == 1][
            [
                "sample_id",
                "task_name",
                "source_config",
                "current_message",
                "context",
                true_col,
                pred_col,
                prob_col,
            ]
        ].copy()
        error_rows.insert(0, "label", label)
        error_rows = error_rows.rename(
            columns={
                true_col: "true_value",
                pred_col: "predicted_value",
                prob_col: "probability",
            }
        )
        error_rows["error_kind"] = error_rows.apply(
            lambda row: _error_kind(int(row["true_value"]), int(row["predicted_value"])),
            axis=1,
        )
        error_rows = error_rows.sort_values(
            ["error_kind", "probability"], ascending=[True, False]
        )
        all_error_rows.append(error_rows)

    all_errors = pd.concat(all_error_rows, ignore_index=True)
    all_errors.to_csv(out_dir / "all_errors.csv", index=False, encoding="utf-8-sig")

    summary = {
        "prediction_source": args.predictions,
        "test_data": args.test_data,
        "rows": int(len(merged)),
        "error_rows": int(len(all_errors)),
        "per_label": per_label,
        "most_errors": sorted(
            per_label.items(),
            key=lambda item: item[1]["false_positive"] + item[1]["false_negative"],
            reverse=True,
        )[:3],
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
