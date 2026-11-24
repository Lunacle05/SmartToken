"""Train and evaluate should_split and boundary models on Data B.

The script intentionally keeps the two ML problems separate:
1. should_split: prompt-level binary classification.
2. boundary: candidate-level binary classification.

It also evaluates the deterministic rule splitter as a baseline on the same
test split, so ML is never accepted just because it exists.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.pipeline import FeatureUnion

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _vectorizer(word_features: int = 20000, char_features: int = 40000) -> FeatureUnion:
    return FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    analyzer="word",
                    ngram_range=(1, 2),
                    max_features=word_features,
                    min_df=1,
                    sublinear_tf=True,
                    strip_accents="unicode",
                ),
            ),
            (
                "char",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(2, 5),
                    max_features=char_features,
                    min_df=1,
                    sublinear_tf=True,
                ),
            ),
        ]
    )


def _binary_metrics(y_true: np.ndarray, probability: np.ndarray, threshold: float) -> Dict[str, Any]:
    prediction = (probability >= threshold).astype(int)
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true,
        prediction,
        labels=[0, 1],
        zero_division=0,
    )
    result: Dict[str, Any] = {
        "threshold": float(threshold),
        "accuracy": float(np.mean(y_true == prediction)),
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


def _best_threshold(y_true: np.ndarray, probability: np.ndarray) -> float:
    candidates = np.linspace(0.05, 0.95, 19)
    best_threshold = 0.5
    best_f1 = -1.0
    for threshold in candidates:
        prediction = (probability >= threshold).astype(int)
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


def _train_binary_model(
    texts: pd.Series,
    labels: pd.Series,
) -> Tuple[FeatureUnion, LogisticRegression, np.ndarray]:
    vectorizer = _vectorizer()
    features = vectorizer.fit_transform(texts.astype(str))
    model = LogisticRegression(
        C=1.0,
        max_iter=500,
        solver="liblinear",
        class_weight="balanced",
        random_state=42,
    )
    model.fit(features, labels.astype(int))
    probability = model.predict_proba(features)[:, 1]
    return vectorizer, model, probability


def _predict_probability(
    vectorizer: FeatureUnion,
    model: LogisticRegression,
    texts: pd.Series,
) -> np.ndarray:
    return model.predict_proba(vectorizer.transform(texts.astype(str)))[:, 1]


def _task_count_metrics(
    frame: pd.DataFrame,
    predicted_counts: np.ndarray,
) -> Dict[str, Any]:
    expected_counts = frame["expected_boundaries"].fillna("").apply(
        lambda value: 0 if not value else len(value.split("|")) + 1
    )
    expected_counts = expected_counts.to_numpy(dtype=int)
    absolute_error = np.abs(expected_counts - predicted_counts)
    return {
        "mae": float(np.mean(absolute_error)),
        "exact_match": float(np.mean(expected_counts == predicted_counts)),
        "support": int(len(expected_counts)),
    }


def _rule_predictions(frame: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
    from ly.src.task_decomposer.splitter import generate_split_candidates

    should_split: List[int] = []
    task_counts: List[int] = []
    for prompt in frame["prompt"]:
        result = generate_split_candidates(prompt, 4)
        predicted_split = int(len(result.instructions) >= 2)
        should_split.append(predicted_split)
        task_counts.append(len(result.instructions) if predicted_split else 0)
    return np.asarray(should_split), np.asarray(task_counts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", default="data/annotations/dataB_seed.parquet")
    parser.add_argument("--candidates", default="data/annotations/dataB_candidates.parquet")
    parser.add_argument("--out-dir", default="data/models/dataB")
    parser.add_argument("--report", default="experiments/dataB_metrics.json")
    args = parser.parse_args()

    frame = pd.read_parquet(args.seed)
    candidates = pd.read_parquet(args.candidates)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)

    train = frame[frame["split"] == "train"]
    valid = frame[frame["split"] == "valid"]
    test = frame[frame["split"] == "test"]

    candidate_train = candidates[candidates["split"] == "train"]
    candidate_valid = candidates[candidates["split"] == "valid"]
    candidate_test = candidates[candidates["split"] == "test"]

    # should_split model
    split_vectorizer, split_model, _ = _train_binary_model(
        train["prompt"],
        train["should_split"],
    )
    valid_split_probability = _predict_probability(
        split_vectorizer,
        split_model,
        valid["prompt"],
    )
    split_threshold = _best_threshold(valid["should_split"].to_numpy(dtype=int), valid_split_probability)
    test_split_probability = _predict_probability(
        split_vectorizer,
        split_model,
        test["prompt"],
    )
    test_split_prediction = (test_split_probability >= split_threshold).astype(int)

    # boundary model
    boundary_vectorizer, boundary_model, _ = _train_binary_model(
        candidate_train["candidate_text"],
        candidate_train["is_boundary"],
    )
    valid_boundary_probability = _predict_probability(
        boundary_vectorizer,
        boundary_model,
        candidate_valid["candidate_text"],
    )
    boundary_threshold = _best_threshold(
        candidate_valid["is_boundary"].to_numpy(dtype=int),
        valid_boundary_probability,
    )
    test_boundary_probability = _predict_probability(
        boundary_vectorizer,
        boundary_model,
        candidate_test["candidate_text"],
    )
    test_boundary_prediction = (test_boundary_probability >= boundary_threshold).astype(int)

    # Save model bundles.
    joblib.dump(
        {
            "vectorizer": split_vectorizer,
            "model": split_model,
            "threshold": split_threshold,
            "feature": "prompt",
            "task": "should_split",
        },
        out_dir / "should_split_bundle.joblib",
    )
    joblib.dump(
        {
            "vectorizer": boundary_vectorizer,
            "model": boundary_model,
            "threshold": boundary_threshold,
            "feature": "candidate_text",
            "task": "boundary",
        },
        out_dir / "boundary_bundle.joblib",
    )

    # Build ML task-count predictions from should_split and boundary votes.
    candidate_test = candidate_test.copy()
    candidate_test["predicted_boundary"] = test_boundary_prediction
    boundary_votes = (
        candidate_test.groupby("sample_id")["predicted_boundary"].sum().astype(int).to_dict()
    )
    ml_task_counts: List[int] = []
    for row in test.itertuples(index=False):
        if row.sample_id in boundary_votes:
            count = min(int(boundary_votes[row.sample_id]) + 1, 4)
            if count >= 2:
                ml_task_counts.append(count)
                continue
        ml_task_counts.append(0)
    ml_task_counts_array = np.asarray(ml_task_counts)

    rule_should_split, rule_task_counts = _rule_predictions(test)

    report: Dict[str, Any] = {
        "dataset": {
            "seed_rows": int(len(frame)),
            "train_rows": int(len(train)),
            "valid_rows": int(len(valid)),
            "test_rows": int(len(test)),
            "candidate_rows": int(len(candidates)),
            "candidate_train_rows": int(len(candidate_train)),
            "candidate_valid_rows": int(len(candidate_valid)),
            "candidate_test_rows": int(len(candidate_test)),
            "duplicate_prompts": int(frame["prompt"].duplicated().sum()),
            "cross_split_prompt_overlap": int(
                len(set(train["prompt"]) & set(test["prompt"]))
            ),
        },
        "should_split_ml": _binary_metrics(
            test["should_split"].to_numpy(dtype=int),
            test_split_probability,
            split_threshold,
        ),
        "boundary_ml": _binary_metrics(
            candidate_test["is_boundary"].to_numpy(dtype=int),
            test_boundary_probability,
            boundary_threshold,
        ),
        "ml_task_count": _task_count_metrics(test, ml_task_counts_array),
        "rule_should_split": {
            "accuracy": float(np.mean(test["should_split"].to_numpy(dtype=int) == rule_should_split)),
            "support": int(len(test)),
        },
        "rule_task_count": _task_count_metrics(test, rule_task_counts),
        "model_files": {
            "should_split": str(out_dir / "should_split_bundle.joblib"),
            "boundary": str(out_dir / "boundary_bundle.joblib"),
        },
    }

    prediction_output = test[["sample_id", "prompt", "should_split", "expected_boundaries"]].copy()
    prediction_output["predicted_should_split"] = test_split_prediction
    prediction_output["predicted_should_split_probability"] = test_split_probability
    prediction_output["predicted_task_count"] = ml_task_counts_array
    prediction_output.to_parquet(out_dir / "test_predictions.parquet", index=False)

    Path(args.report).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
