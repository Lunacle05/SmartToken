"""Train the eight-dimension classifier with per-label threshold tuning.

This script supports two deterministic architectures:
- logreg: TF-IDF + one-vs-rest LogisticRegression
- mlp: TF-IDF + TruncatedSVD + one-vs-rest MLPClassifier

Thresholds are tuned independently on the validation split, then frozen and
reported once on the test split. No test information is used for tuning.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import FeatureUnion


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


def _vectorizer(word_features: int, char_features: int) -> FeatureUnion:
    return FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    analyzer="word",
                    ngram_range=(1, 2),
                    max_features=word_features,
                    min_df=2,
                    sublinear_tf=True,
                    strip_accents="unicode",
                ),
            ),
            (
                "char",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    max_features=char_features,
                    min_df=2,
                    sublinear_tf=True,
                ),
            ),
        ]
    )


def _metric_block(y_true: np.ndarray, probability: np.ndarray, threshold: float) -> Dict[str, Any]:
    prediction = (probability >= threshold).astype(int)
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
        "support_positive": int(support[1]),
        "support_total": int(len(y_true)),
    }
    if len(np.unique(y_true)) == 2:
        result["roc_auc"] = float(roc_auc_score(y_true, probability))
        result["average_precision"] = float(average_precision_score(y_true, probability))
    return result


def _overall_metrics(y_true: np.ndarray, probabilities: np.ndarray, thresholds: np.ndarray) -> Dict[str, Any]:
    predictions = probabilities >= thresholds
    flat_true = y_true.ravel()
    flat_prediction = predictions.ravel()
    micro = precision_recall_fscore_support(
        flat_true,
        flat_prediction,
        average="micro",
        zero_division=0,
    )
    macro = precision_recall_fscore_support(
        flat_true,
        flat_prediction,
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


def _fit_estimators(
    features,
    frame: pd.DataFrame,
    arch: str,
) -> Dict[str, Any]:
    estimators: Dict[str, Any] = {}
    for label in LABEL_COLS:
        y = frame[label].to_numpy(dtype=int)
        if y.sum() == 0:
            continue
        if arch == "logreg":
            estimator = LogisticRegression(
                C=1.0,
                max_iter=500,
                solver="liblinear",
                class_weight="balanced",
                random_state=42,
            )
        elif arch == "mlp":
            estimator = MLPClassifier(
                hidden_layer_sizes=(128,),
                activation="relu",
                solver="adam",
                alpha=1e-4,
                learning_rate_init=1e-3,
                max_iter=200,
                early_stopping=True,
                n_iter_no_change=10,
                random_state=42,
            )
        else:
            raise ValueError(f"unsupported architecture: {arch}")
        estimator.fit(features, y)
        estimators[label] = estimator
    return estimators


def _probabilities(
    estimators: Dict[str, Any],
    features,
) -> np.ndarray:
    probabilities = np.zeros((features.shape[0], len(LABEL_COLS)), dtype=float)
    for index, label in enumerate(LABEL_COLS):
        if label not in estimators:
            continue
        probabilities[:, index] = estimators[label].predict_proba(features)[:, 1]
    return probabilities


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split-dir", default="data/splits")
    parser.add_argument("--arch", choices=["logreg", "mlp"], default="logreg")
    parser.add_argument("--out-dir", default="data/models/task_classifier")
    parser.add_argument("--word-features", type=int, default=50000)
    parser.add_argument("--char-features", type=int, default=100000)
    parser.add_argument("--svd-components", type=int, default=300)
    args = parser.parse_args()

    split_dir = Path(args.split_dir)
    out_dir = Path(args.out_dir) / args.arch
    out_dir.mkdir(parents=True, exist_ok=True)

    frames: Dict[str, pd.DataFrame] = {}
    for split_name in ("train", "valid", "test"):
        frame = pd.read_parquet(split_dir / f"dataA_{split_name}.parquet")
        frame["model_text"] = (
            frame["context"].fillna("").astype(str)
            + "\nUSER:\n"
            + frame["current_message"].fillna("").astype(str)
        )
        frames[split_name] = frame

    vectorizer = _vectorizer(args.word_features, args.char_features)
    train_features = vectorizer.fit_transform(frames["train"]["model_text"])
    reducer = None
    if args.arch == "mlp":
        reducer = TruncatedSVD(n_components=args.svd_components, random_state=42)
        train_features = reducer.fit_transform(train_features)

    estimators = _fit_estimators(train_features, frames["train"], args.arch)

    def transform(frame: pd.DataFrame):
        features = vectorizer.transform(frame["model_text"])
        if reducer is not None:
            features = reducer.transform(features)
        return features

    valid_features = transform(frames["valid"])
    valid_probabilities = _probabilities(estimators, valid_features)
    thresholds = np.full(len(LABEL_COLS), 0.5, dtype=float)
    for index, label in enumerate(LABEL_COLS):
        if label in estimators:
            thresholds[index] = _best_threshold(
                frames["valid"][label].to_numpy(dtype=int),
                valid_probabilities[:, index],
            )

    test_features = transform(frames["test"])
    test_probabilities = _probabilities(estimators, test_features)
    test_true = frames["test"][LABEL_COLS].to_numpy(dtype=int)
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

    valid_true = frames["valid"][LABEL_COLS].to_numpy(dtype=int)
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

    threshold_mapping = {
        label: float(thresholds[index]) for index, label in enumerate(LABEL_COLS)
    }
    joblib.dump(
        {
            "arch": args.arch,
            "vectorizer": vectorizer,
            "reducer": reducer,
            "estimators": estimators,
            "label_cols": LABEL_COLS,
            "thresholds": threshold_mapping,
        },
        out_dir / "model_bundle.joblib",
    )

    prediction_frame = frames["test"][
        ["sample_id", "source_config", "task_name", *LABEL_COLS]
    ].copy()
    for index, label in enumerate(LABEL_COLS):
        prediction_frame[f"{label}_probability"] = test_probabilities[:, index]
        prediction_frame[f"{label}_prediction"] = (
            test_probabilities[:, index] >= thresholds[index]
        ).astype(int)
    prediction_frame.to_parquet(out_dir / "test_predictions.parquet", index=False)

    report = {
        "arch": args.arch,
        "train_rows": int(len(frames["train"])),
        "valid_rows": int(len(frames["valid"])),
        "test_rows": int(len(frames["test"])),
        "feature_shape": list(train_features.shape),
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
                "arch": args.arch,
                "test_overall": report["test"]["overall"],
                "thresholds": threshold_mapping,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
