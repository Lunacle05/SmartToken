"""Train a boundary model whose threshold is selected without valid/test data."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import FeatureUnion


def _vectorizer() -> FeatureUnion:
    return FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    analyzer="word",
                    ngram_range=(1, 2),
                    max_features=20000,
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
                    max_features=40000,
                    min_df=1,
                    sublinear_tf=True,
                ),
            ),
        ]
    )


def _best_threshold(y_true: np.ndarray, probability: np.ndarray) -> float:
    candidates = np.linspace(0.05, 0.95, 19)
    best_threshold = 0.5
    best_f1 = -1.0
    for threshold in candidates:
        prediction = probability >= threshold
        score = f1_score(y_true, prediction, zero_division=0)
        if score > best_f1:
            best_f1 = float(score)
            best_threshold = float(threshold)
    return best_threshold


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", default="ly/data/annotations/dataB_candidates_600.parquet")
    parser.add_argument("--out", default="ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib")
    parser.add_argument("--report", default="ly/experiments/gold_test_v1/boundary_gold_independent_training.json")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    candidates = pd.read_parquet(args.candidates)
    train = candidates[candidates["split"] == "train"].copy()
    if train.empty:
        raise ValueError("no training candidates found")

    texts = train["candidate_text"].astype(str)
    y_true = train["is_boundary"].to_numpy(dtype=int)

    vectorizer = _vectorizer()
    features = vectorizer.fit_transform(texts)
    model = LogisticRegression(
        C=1.0,
        max_iter=500,
        solver="liblinear",
        class_weight="balanced",
        random_state=args.seed,
    )
    model.fit(features, y_true)

    splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=args.seed)
    out_of_fold_probability = np.zeros(len(train), dtype=float)
    for train_index, valid_index in splitter.split(texts, y_true):
        fold_vectorizer = _vectorizer()
        fold_features = fold_vectorizer.fit_transform(texts.iloc[train_index])
        fold_model = LogisticRegression(
            C=1.0,
            max_iter=500,
            solver="liblinear",
            class_weight="balanced",
            random_state=args.seed,
        )
        fold_model.fit(fold_features, y_true[train_index])
        out_of_fold_probability[valid_index] = fold_model.predict_proba(
            fold_vectorizer.transform(texts.iloc[valid_index])
        )[:, 1]

    threshold = _best_threshold(y_true, out_of_fold_probability)
    joblib.dump(
        {
            "vectorizer": vectorizer,
            "model": model,
            "threshold": threshold,
            "feature": "candidate_text",
            "task": "boundary",
            "threshold_selection": "train_only_5_fold_cv",
        },
        args.out,
    )

    report = {
        "model_path": args.out,
        "training_rows": int(len(train)),
        "threshold": threshold,
        "threshold_selection": "train_only_5_fold_cv",
        "out_of_fold_f1": float(f1_score(y_true, out_of_fold_probability >= threshold, zero_division=0)),
        "seed": args.seed,
    }
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
