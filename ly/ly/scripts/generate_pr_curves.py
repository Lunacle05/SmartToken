"""Generate per-dimension precision-recall curves from saved test predictions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve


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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--predictions",
        default="ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/test_predictions.parquet",
    )
    parser.add_argument("--out-dir", default="ly/experiments/pr_curves_v1")
    args = parser.parse_args()

    frame = pd.read_parquet(args.predictions)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = {}
    for label in LABEL_COLS:
        y_true = frame[label].to_numpy(dtype=int)
        scores = frame[f"{label}_probability"].to_numpy(dtype=float)
        precision, recall, thresholds = precision_recall_curve(y_true, scores)
        curve = {
            "precision": precision.tolist(),
            "recall": recall.tolist(),
            "thresholds": thresholds.tolist(),
        }
        (out_dir / f"{label}.json").write_text(
            json.dumps(curve, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        summary[label] = {
            "positive_support": int(y_true.sum()),
            "points": int(len(precision)),
        }

    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
