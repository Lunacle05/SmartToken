"""Recalibrate per-label thresholds on the human-reviewed validation split."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_fscore_support


os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from sentence_transformers import SentenceTransformer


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


def _model_text(frame: pd.DataFrame) -> pd.Series:
    return (
        frame["context"].fillna("").astype(str)
        + "\nUSER:\n"
        + frame["current_message"].fillna("").astype(str)
    )


def _best_threshold(y_true: np.ndarray, probability: np.ndarray) -> float:
    if len(np.unique(y_true)) < 2:
        return 0.5
    best_threshold = 0.5
    best_f1 = -1.0
    best_precision = -1.0
    for threshold in np.linspace(0.05, 0.95, 19):
        prediction = probability >= threshold
        precision, _, f1, _ = precision_recall_fscore_support(
            y_true,
            prediction,
            labels=[0, 1],
            zero_division=0,
        )
        current_f1 = float(f1[1])
        current_precision = float(precision[1])
        if current_f1 > best_f1 or (
            current_f1 == best_f1 and current_precision > best_precision
        ):
            best_f1 = current_f1
            best_precision = current_precision
            best_threshold = float(threshold)
    return best_threshold


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--model",
        default="ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/model_bundle.joblib",
    )
    parser.add_argument(
        "--valid",
        default="../data/splits_external_reviewed/dataA_valid.parquet",
    )
    parser.add_argument(
        "--out",
        default="ly/experiments/threshold_calibration_v1.json",
    )
    args = parser.parse_args()

    bundle = joblib.load(args.model)
    frame = pd.read_parquet(args.valid)
    frame = frame[frame["label_source"] == "human_reviewed"].copy()
    model = SentenceTransformer(bundle["embedding_model_name"])
    features = model.encode(
        _model_text(frame).astype(str).tolist(),
        batch_size=64,
        show_progress_bar=False,
        normalize_embeddings=True,
    )

    result: Dict[str, Any] = {
        "model": args.model,
        "validation_rows": int(len(frame)),
        "labels": {},
    }
    for label in LABEL_COLS:
        estimator = bundle["estimators"].get(label)
        if estimator is None:
            continue
        probability = estimator.predict_proba(features)[:, 1]
        y_true = frame[label].to_numpy(dtype=int)
        best = _best_threshold(y_true, probability)
        current = float(bundle["thresholds"].get(label, 0.5))
        result["labels"][label] = {
            "current_threshold": current,
            "best_threshold": best,
            "change_required": bool(abs(best-current) > 1e-9),
            "positive_support": int(y_true.sum()),
        }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
