"""Train the eight-dimension classifier with Sentence Transformer embeddings.

The training pool may contain weak labels and external supplements. Thresholds
are tuned only on human-reviewed validation rows, and reported only on
human-reviewed test rows.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    precision_recall_fscore_support,
    roc_auc_score,
)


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


def _metric_block(y_true: np.ndarray, probability: np.ndarray, threshold: float) -> Dict[str, Any]:
    prediction = probability >= threshold
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true,
        prediction,
        labels=[0, 1],
        zero_division=0,
    )
    result: Dict[str, Any] = {
        "threshold": float(threshold),
        "precision": float(precision[1]),
        "recall": float(recall[1]),
        "f1": float(f1[1]),
        "positive_support": int(support[1]),
        "negative_support": int(support[0]),
    }
    if len(np.unique(y_true)) == 2:
        result["roc_auc"] = float(roc_auc_score(y_true, probability))
        result["average_precision"] = float(average_precision_score(y_true, probability))
    return result


def _overall_metrics(y_true: np.ndarray, probabilities: np.ndarray, thresholds: np.ndarray) -> Dict[str, Any]:
    prediction = probabilities >= thresholds
    micro = precision_recall_fscore_support(
        y_true.ravel(),
        prediction.ravel(),
        average="micro",
        zero_division=0,
    )
    macro = precision_recall_fscore_support(
        y_true.ravel(),
        prediction.ravel(),
        average="macro",
        zero_division=0,
    )
    return {
        "micro": {
            "precision": float(micro[0]),
            "recall": float(micro[1]),
            "f1": float(micro[2]),
        },
        "macro": {
            "precision": float(macro[0]),
            "recall": float(macro[1]),
            "f1": float(macro[2]),
        },
    }


def _best_threshold(y_true: np.ndarray, probability: np.ndarray) -> float:
    if len(np.unique(y_true)) < 2:
        return 0.5
    candidates = np.linspace(0.05, 0.95, 19)
    best_threshold = 0.5
    best_f1 = -1.0
    for threshold in candidates:
        prediction = probability >= threshold
        _, _, f1, _ = precision_recall_fscore_support(
            y_true,
            prediction,
            labels=[0, 1],
            zero_division=0,
        )
        if float(f1[1]) > best_f1:
            best_f1 = float(f1[1])
            best_threshold = float(threshold)
    return best_threshold


def _model_text(frame: pd.DataFrame) -> pd.Series:
    return (
        frame["context"].fillna("").astype(str)
        + "\nUSER:\n"
        + frame["current_message"].fillna("").astype(str)
    )


def _encode(model: SentenceTransformer, texts: pd.Series, batch_size: int) -> np.ndarray:
    return model.encode(
        texts.astype(str).tolist(),
        batch_size=batch_size,
        show_progress_bar=False,
        normalize_embeddings=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split-dir", default="../data/splits_external_reviewed")
    parser.add_argument("--model-name", default="intfloat/multilingual-e5-small")
    parser.add_argument("--out-dir", default="ly/data/models/task_classifier/sentence_transformer_v1")
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    split_dir = Path(args.split_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    frames: Dict[str, pd.DataFrame] = {}
    for split_name in ("train", "valid", "test"):
        frame = pd.read_parquet(split_dir / f"dataA_{split_name}.parquet")
        frame["model_text"] = _model_text(frame)
        frames[split_name] = frame

    train = frames["train"]
    valid_human = frames["valid"][frames["valid"]["label_source"] == "human_reviewed"].copy()
    test_human = frames["test"][frames["test"]["label_source"] == "human_reviewed"].copy()
    if valid_human.empty or test_human.empty:
        raise ValueError("human-reviewed validation and test rows are required")

    model = SentenceTransformer(args.model_name)
    train_features = _encode(model, train["model_text"], args.batch_size)
    valid_features = _encode(model, valid_human["model_text"], args.batch_size)
    test_features = _encode(model, test_human["model_text"], args.batch_size)

    estimators: Dict[str, Any] = {}
    for label in LABEL_COLS:
        y = train[label].to_numpy(dtype=int)
        if y.sum() == 0:
            continue
        estimator = LogisticRegression(
            C=1.0,
            max_iter=1000,
            solver="liblinear",
            class_weight="balanced",
            random_state=args.seed,
        )
        estimator.fit(train_features, y)
        estimators[label] = estimator

    def probabilities(features: np.ndarray) -> np.ndarray:
        values = np.zeros((features.shape[0], len(LABEL_COLS)), dtype=float)
        for index, label in enumerate(LABEL_COLS):
            if label in estimators:
                values[:, index] = estimators[label].predict_proba(features)[:, 1]
        return values

    valid_probabilities = probabilities(valid_features)
    test_probabilities = probabilities(test_features)

    thresholds = np.full(len(LABEL_COLS), 0.5, dtype=float)
    for index, label in enumerate(LABEL_COLS):
        if label in estimators:
            thresholds[index] = _best_threshold(
                valid_human[label].to_numpy(dtype=int),
                valid_probabilities[:, index],
            )

    valid_true = valid_human[LABEL_COLS].to_numpy(dtype=int)
    test_true = test_human[LABEL_COLS].to_numpy(dtype=int)
    valid_metrics = {
        "overall": _overall_metrics(valid_true, valid_probabilities, thresholds),
        "per_label": {
            label: _metric_block(
                valid_true[:, index],
                valid_probabilities[:, index],
                thresholds[index],
            )
            for index, label in enumerate(LABEL_COLS)
        },
    }
    test_metrics = {
        "overall": _overall_metrics(test_true, test_probabilities, thresholds),
        "per_label": {
            label: _metric_block(
                test_true[:, index],
                test_probabilities[:, index],
                thresholds[index],
            )
            for index, label in enumerate(LABEL_COLS)
        },
    }

    threshold_mapping = {
        label: float(thresholds[index]) for index, label in enumerate(LABEL_COLS)
    }
    bundle = {
        "arch": "sentence_transformer",
        "embedding_model_name": args.model_name,
        "estimators": estimators,
        "label_cols": LABEL_COLS,
        "thresholds": threshold_mapping,
        "training_data_version": "external_reviewed_v1",
        "threshold_source": "human_reviewed_valid",
    }
    joblib.dump(bundle, out_dir / "model_bundle.joblib")

    prediction_frame = test_human[
        ["sample_id", "source_config", "task_name", "language_script", *LABEL_COLS]
    ].copy()
    for index, label in enumerate(LABEL_COLS):
        prediction_frame[f"{label}_probability"] = test_probabilities[:, index]
        prediction_frame[f"{label}_prediction"] = (
            test_probabilities[:, index] >= thresholds[index]
        ).astype(int)
        prediction_frame[f"{label}_error"] = (
            prediction_frame[f"{label}_prediction"] != prediction_frame[label]
        ).astype(int)
    prediction_frame.to_parquet(out_dir / "test_predictions.parquet", index=False)

    report = {
        "arch": "sentence_transformer",
        "embedding_model_name": args.model_name,
        "train_rows": int(len(train)),
        "valid_human_rows": int(len(valid_human)),
        "test_human_rows": int(len(test_human)),
        "thresholds": threshold_mapping,
        "valid": valid_metrics,
        "test": test_metrics,
        "model_file": str(out_dir / "model_bundle.joblib"),
    }
    (out_dir / "metrics.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "arch": "sentence_transformer",
                "test_overall": report["test"]["overall"],
                "thresholds": threshold_mapping,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
