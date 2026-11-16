"""Train a structural-feature should_split model on Data B."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ly.src.task_decomposer.structural_features import extract_structural_features


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="ly/data/annotations/dataB_600.parquet")
    parser.add_argument("--out", default="ly/data/models/dataB_600/structural_should_split_bundle.joblib")
    parser.add_argument("--report", default="ly/experiments/structural_should_split_metrics.json")
    args = parser.parse_args()

    frame = pd.read_parquet(args.data)
    train = frame[frame["split"] == "train"]
    valid = frame[frame["split"] == "valid"]
    test = frame[frame["split"] == "test"]

    model = Pipeline(
        [
            ("features", FunctionTransformer(extract_structural_features, validate=False)),
            ("scale", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
        ]
    )
    model.fit(train["prompt"], train["should_split"])

    def evaluate(split: pd.DataFrame) -> dict[str, float]:
        prediction = model.predict(split["prompt"])
        y_true = split["should_split"].to_numpy(dtype=int)
        return {
            "accuracy": float((prediction == y_true).mean()),
            "f1": float(f1_score(y_true, prediction)),
            "precision": float(precision_score(y_true, prediction)),
            "recall": float(recall_score(y_true, prediction)),
        }

    report = {
        "train": evaluate(train),
        "valid": evaluate(valid),
        "test": evaluate(test),
        "rows": {
            "train": int(len(train)),
            "valid": int(len(valid)),
            "test": int(len(test)),
        },
    }

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "feature": "structural",
            "model": model,
            "threshold": 0.5,
        },
        args.out,
    )
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
