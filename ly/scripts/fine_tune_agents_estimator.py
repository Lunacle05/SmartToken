"""Retrain only the agents estimator while preserving the other seven dimensions."""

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


NATURAL_AGENTS_POSITIVE_TEMPLATES = [
    "Can you check the weather in Boston this week?",
    "Can you download the MNIST dataset and train a simple model?",
    "Can you search the web for recent papers on retrieval augmented generation?",
    "Can you book a table for two at a nearby restaurant tonight?",
    "Can you find the latest news about quantum computing?",
    "Can you look up this company's current stock price?",
    "Can you find a flight from Boston to San Francisco next Friday?",
    "Can you check my calendar and suggest a free hour tomorrow?",
    "Can you search this repository for the function that parses YAML?",
    "Can you download this CSV and summarize the columns?",
    "Can you check whether this website is reachable?",
    "Can you find the current exchange rate between USD and EUR?",
    "Can you look up the opening hours of the nearest pharmacy?",
    "Can you search for a hotel in Kyoto with free breakfast?",
    "Can you check the traffic to the airport right now?",
    "Can you find the latest version of this Python package?",
    "Can you search for reviews of this laptop?",
    "Can you look up the publication date of this paper?",
    "Can you check if this username is available on GitHub?",
    "Can you download this image and tell me its dimensions?",
]


NATURAL_AGENTS_HARD_NEGATIVE_TEMPLATES = [
    "What is the weather usually like in Boston?",
    "Explain how to train a model on MNIST.",
    "What are recent trends in retrieval augmented generation?",
    "How should I choose a restaurant for dinner?",
    "Summarize the recent developments in quantum computing.",
    "What factors affect a company's stock price?",
    "What should I consider when booking a flight?",
    "How can I organize my calendar more effectively?",
    "Explain how to search a codebase efficiently.",
    "What are best practices for summarizing a CSV file?",
    "How can I check whether a website is trustworthy?",
    "What affects the exchange rate between USD and EUR?",
    "What are typical pharmacy opening hours?",
    "How do I choose a hotel in Kyoto?",
    "What should I know about airport traffic patterns?",
    "How do I find the version of a Python package?",
    "How should I evaluate laptop reviews?",
    "What information does a paper's publication date provide?",
    "How can I check if a username is available?",
    "How can I determine an image's dimensions without downloading it?",
]


def _model_text(frame: pd.DataFrame) -> pd.Series:
    return (
        frame["context"].fillna("").astype(str)
        + "\nUSER:\n"
        + frame["current_message"].fillna("").astype(str)
    )


def _synthetic_agent_frame(count: int, positive: bool) -> pd.DataFrame:
    templates = (
        NATURAL_AGENTS_POSITIVE_TEMPLATES
        if positive
        else NATURAL_AGENTS_HARD_NEGATIVE_TEMPLATES
    )
    rows = []
    for index in range(count):
        text = templates[index % len(templates)]
        labels = {label: 0 for label in LABEL_COLS}
        labels["agents"] = int(positive)
        row = {
            "sample_id": f"AGENTS-NATURAL-{'POS' if positive else 'NEG'}-{index + 1:04d}",
            "source_config": "synthetic_natural_agents",
            "task_name": "natural_agents_positive" if positive else "natural_agents_hard_negative",
            "task_id": "",
            "origin_split": "train",
            "group_key": f"synthetic_natural_agents::{index + 1}",
            "turn_index": 0,
            "persona": "",
            "persona_missing": 1,
            "context": "",
            "current_message": text,
            "raw_query": text,
            "normalized_query": text,
            "category": "",
            "conversation_id": "",
            "language_script": "latin",
            "needs_language_review": 0,
            "char_len_message": len(text),
            "char_len_context": 0,
            "char_len_total": len(text),
            "has_image_marker": 0,
            "has_image_description": 0,
            "is_simulated_multimodal": 0,
            "has_inner_scaffold": 0,
            "label_source": "synthetic_natural_agents",
            "none_reason": "",
            "notes": "natural-language agents remediation",
            "split_group_key": f"synthetic_natural_agents::{index + 1}",
            "_is_evaluation_sample": 0,
            "split": "train",
        }
        row.update(labels)
        rows.append(row)
    return pd.DataFrame(rows)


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
            best_f1 = float(f1[1])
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
        default="ly/data/models/task_classifier/sentence_transformer_v1/model_bundle.joblib",
    )
    parser.add_argument("--base-split-dir", default="../data/splits_external_reviewed")
    parser.add_argument("--real-agents-split-dir", default="../data/splits_remediation_v2")
    parser.add_argument("--out-dir", default="ly/data/models/task_classifier/sentence_transformer_agents_focused_v1")
    parser.add_argument("--negative-count", type=int, default=900)
    parser.add_argument("--natural-only", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    base_model_path = Path(args.base_model)
    base_split_dir = Path(args.base_split_dir)
    real_agents_split_dir = Path(args.real_agents_split_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    bundle = joblib.load(base_model_path)
    embedding_model = SentenceTransformer(bundle["embedding_model_name"])
    local_embedding_path = out_dir / "embedding_model"
    embedding_model.save(str(local_embedding_path))

    base_train = pd.read_parquet(base_split_dir / "dataA_train.parquet")
    real_agents_train = pd.read_parquet(real_agents_split_dir / "dataA_train.parquet")
    real_agents = real_agents_train[
        real_agents_train["source_config"].astype(str).str.startswith("external_real_agents")
    ].copy()
    bfcl_agents = base_train[
        (base_train["agents"] == 1)
        & (base_train["source_config"].astype(str).str.contains("bfcl", case=False, na=False))
    ].copy()
    negatives = base_train[base_train["agents"] == 0].copy()
    negatives = negatives.sample(
        n=min(args.negative_count, len(negatives)),
        random_state=args.seed,
    )
    natural_positives = _synthetic_agent_frame(count=300, positive=True)
    natural_negatives = _synthetic_agent_frame(count=300, positive=False)

    if args.natural_only:
        positives = natural_positives.copy()
        training_frame = pd.concat(
            [natural_positives, natural_negatives],
            ignore_index=True,
        )
    else:
        positives = pd.concat(
            [bfcl_agents, real_agents, natural_positives],
            ignore_index=True,
        )
        training_frame = pd.concat(
            [positives, negatives, natural_negatives],
            ignore_index=True,
        )
    training_texts = _model_text(training_frame)
    training_features = embedding_model.encode(
        training_texts.astype(str).tolist(),
        batch_size=64,
        show_progress_bar=False,
        normalize_embeddings=True,
    )
    training_labels = training_frame["agents"].to_numpy(dtype=int)

    agents_estimator = LogisticRegression(
        C=1.0,
        max_iter=1000,
        solver="liblinear",
        class_weight="balanced",
        random_state=args.seed,
    )
    agents_estimator.fit(training_features, training_labels)

    valid = pd.read_parquet(base_split_dir / "dataA_valid.parquet")
    valid_human = valid[valid["label_source"] == "human_reviewed"].copy()
    valid_texts = _model_text(valid_human)
    valid_features = embedding_model.encode(
        valid_texts.astype(str).tolist(),
        batch_size=64,
        show_progress_bar=False,
        normalize_embeddings=True,
    )
    valid_agents_probability = agents_estimator.predict_proba(valid_features)[:, 1]
    agents_threshold = _best_threshold(
        valid_human["agents"].to_numpy(dtype=int),
        valid_agents_probability,
    )

    test = pd.read_parquet(base_split_dir / "dataA_test.parquet")
    test_human = test[test["label_source"] == "human_reviewed"].copy()
    test_texts = _model_text(test_human)
    test_features = embedding_model.encode(
        test_texts.astype(str).tolist(),
        batch_size=64,
        show_progress_bar=False,
        normalize_embeddings=True,
    )

    estimators = dict(bundle["estimators"])
    estimators["agents"] = agents_estimator
    thresholds = dict(bundle["thresholds"])
    thresholds["agents"] = float(agents_threshold)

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
    new_bundle["embedding_model_name"] = str(local_embedding_path)
    new_bundle["agents_training"] = {
        "positive_rows": int(len(positives)),
        "negative_rows": int(len(negatives)),
        "threshold": float(agents_threshold),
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
        "agents_training": new_bundle["agents_training"],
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
                "agents_training": new_bundle["agents_training"],
                "test_overall": overall,
                "agents": per_label["agents"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
