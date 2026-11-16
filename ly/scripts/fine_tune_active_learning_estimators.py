"""Fine-tune agents and instruction-following using reviewed active-learning gold."""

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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--base-model",
        default="ly/data/models/task_classifier/sentence_transformer_remediation_final_v1/model_bundle.joblib",
    )
    parser.add_argument(
        "--active-learning-gold",
        default="ly/data/active_learning/gold_v1/active_learning_gold_250.parquet",
    )
    parser.add_argument("--split-dir", default="../data/splits_external_reviewed")
    parser.add_argument(
        "--out-dir",
        default="ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--labels",
        nargs="+",
        choices=["agents", "instruction_following"],
        default=["agents", "instruction_following"],
    )
    args = parser.parse_args()

    base_model_path = Path(args.base_model)
    active_learning_path = Path(args.active_learning_gold)
    split_dir = Path(args.split_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    bundle = joblib.load(base_model_path)
    embedding_model = SentenceTransformer(bundle["embedding_model_name"])
    active_learning = pd.read_parquet(active_learning_path)

    active_learning = active_learning.rename(
        columns={
            "prompt": "current_message",
            **{f"reviewer_{label}": label for label in LABEL_COLS},
        }
    )
    active_texts = _model_text(active_learning)
    active_features = embedding_model.encode(
        active_texts.astype(str).tolist(),
        batch_size=64,
        show_progress_bar=False,
        normalize_embeddings=True,
    )

    estimators = dict(bundle["estimators"])
    thresholds = dict(bundle["thresholds"])
    fine_tuned_labels = args.labels

    for label in fine_tuned_labels:
        y = active_learning[label].to_numpy(dtype=int)
        estimator = LogisticRegression(
            C=1.0,
            max_iter=1000,
            solver="liblinear",
            class_weight="balanced",
            random_state=args.seed,
        )
        estimator.fit(active_features, y)
        estimators[label] = estimator

    valid = pd.read_parquet(split_dir / "dataA_valid.parquet")
    valid_human = valid[valid["label_source"] == "human_reviewed"].copy()
    valid_texts = _model_text(valid_human)
    valid_features = embedding_model.encode(
        valid_texts.astype(str).tolist(),
        batch_size=64,
        show_progress_bar=False,
        normalize_embeddings=True,
    )

    for label in fine_tuned_labels:
        probability = estimators[label].predict_proba(valid_features)[:, 1]
        thresholds[label] = _best_threshold(
            valid_human[label].to_numpy(dtype=int),
            probability,
        )

    test = pd.read_parquet(split_dir / "dataA_test.parquet")
    test_human = test[test["label_source"] == "human_reviewed"].copy()
    test_texts = _model_text(test_human)
    test_features = embedding_model.encode(
        test_texts.astype(str).tolist(),
        batch_size=64,
        show_progress_bar=False,
        normalize_embeddings=True,
    )

    probabilities = np.zeros((len(test_human), len(LABEL_COLS)), dtype=float)
    for index, label in enumerate(LABEL_COLS):
        if label in estimators:
            probabilities[:, index] = estimators[label].predict_proba(test_features)[:, 1]

    threshold_array = np.asarray([thresholds[label] for label in LABEL_COLS], dtype=float)
    y_true = test_human[LABEL_COLS].to_numpy(dtype=int)
    overall = _overall_metrics(y_true, probabilities, threshold_array)
    per_label = {
        label: _metric_block(
            y_true[:, index],
            probabilities[:, index],
            threshold_array[index],
        )
        for index, label in enumerate(LABEL_COLS)
    }

    new_bundle = dict(bundle)
    new_bundle["estimators"] = estimators
    new_bundle["thresholds"] = thresholds
    new_bundle["active_learning_training"] = {
        "rows": int(len(active_learning)),
        "labels": fine_tuned_labels,
        "positive_counts": {
            label: int(active_learning[label].sum()) for label in fine_tuned_labels
        },
        "base_model": str(base_model_path),
    }
    joblib.dump(new_bundle, out_dir / "model_bundle.joblib")

    prediction_frame = test_human[
        ["sample_id", "source_config", "task_name", "language_script", *LABEL_COLS]
    ].copy()
    for index, label in enumerate(LABEL_COLS):
        prediction_frame[f"{label}_probability"] = probabilities[:, index]
        prediction_frame[f"{label}_prediction"] = (
            probabilities[:, index] >= threshold_array[index]
        ).astype(int)
        prediction_frame[f"{label}_error"] = (
            prediction_frame[f"{label}_prediction"] != prediction_frame[label]
        ).astype(int)
    prediction_frame.to_parquet(out_dir / "test_predictions.parquet", index=False)

    report = {
        "base_model": str(base_model_path),
        "embedding_model_name": bundle["embedding_model_name"],
        "active_learning_training": new_bundle["active_learning_training"],
        "thresholds": thresholds,
        "test_overall": overall,
        "test_per_label": per_label,
        "test_rows": int(len(test_human)),
    }
    (out_dir / "metrics.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "active_learning_training": new_bundle["active_learning_training"],
                "test_overall": overall,
                "agents": per_label["agents"],
                "instruction_following": per_label["instruction_following"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
