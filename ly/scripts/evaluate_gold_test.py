"""Evaluate the frozen independent gold set for all LY models."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


CUE_PATTERN = re.compile(
    r"首先|然后|接着|其次|最后|再|同时|分别|另外|此外|并且|"
    r"第[一二三四五六七八九十\d]+步|first|second|third|fourth|then|next|"
    r"after that|finally|lastly|meanwhile|at the same time|also|additionally",
    re.IGNORECASE,
)

DIMENSIONS = [
    "coding",
    "math",
    "reasoning",
    "knowledge",
    "multimodal",
    "multilingual",
    "agents",
    "instruction_following",
]

FORBIDDEN_SPLITS = ("train",)


def _write_json(path: Path, value: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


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
        "brier_score": float(brier_score_loss(y_true, probability)),
        "confusion_matrix": {
            "labels": [0, 1],
            "values": confusion_matrix(y_true, prediction, labels=[0, 1]).tolist(),
        },
        "support": {
            "negative": int(support[0]),
            "positive": int(support[1]),
            "total": int(len(y_true)),
        },
    }
    if len(np.unique(y_true)) == 2:
        result["roc_auc"] = float(roc_auc_score(y_true, probability))
        result["average_precision"] = float(average_precision_score(y_true, probability))
    bins = np.minimum((probability * 10).astype(int), 9)
    calibration_bins = []
    for bin_index in range(10):
        mask = bins == bin_index
        if not mask.any():
            continue
        calibration_bins.append(
            {
                "lower": float(bin_index / 10),
                "upper": float((bin_index + 1) / 10),
                "count": int(mask.sum()),
                "mean_probability": float(probability[mask].mean()),
                "positive_rate": float(y_true[mask].mean()),
            }
        )
    result["calibration_bins"] = calibration_bins
    result["expected_calibration_error"] = float(
        sum(
            item["count"] / len(y_true) * abs(item["mean_probability"] - item["positive_rate"])
            for item in calibration_bins
        )
    )
    return result


def _group_binary_metrics(
    frame: pd.DataFrame,
    probability: np.ndarray,
    threshold: float,
    columns: Sequence[str],
) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    prediction = (probability >= threshold).astype(int)
    for column in columns:
        result[column] = {}
        for value in sorted(frame[column].astype(str).unique()):
            mask = frame[column].astype(str).to_numpy() == value
            y_true = frame.loc[mask, "reviewer_should_split"].to_numpy(dtype=int)
            result[column][value] = {
                "accuracy": float(np.mean(y_true == prediction[mask])),
                "support": int(mask.sum()),
            }
    return result


def _evaluate_should_split(
    frame: pd.DataFrame,
    model_path: Path,
) -> Tuple[Dict[str, Any], pd.DataFrame]:
    bundle = joblib.load(model_path)
    if not isinstance(bundle, dict) or bundle.get("feature") != "structural":
        raise ValueError("expected the structural should_split model bundle")
    model = bundle["model"]
    threshold = float(bundle["threshold"])
    probability = model.predict_proba(frame["prompt"].astype(str))[:, 1]
    y_true = frame["reviewer_should_split"].to_numpy(dtype=int)
    metrics = _binary_metrics(y_true, probability, threshold)
    metrics["groups"] = _group_binary_metrics(
        frame,
        probability,
        threshold,
        ("original_split", "family"),
    )

    predictions = frame[["review_id", "sample_id", "prompt", "reviewer_should_split"]].copy()
    predictions["probability"] = probability
    predictions["prediction"] = (probability >= threshold).astype(int)
    predictions["correct"] = (predictions["prediction"] == predictions["reviewer_should_split"]).astype(int)
    metrics["error_rows"] = int((predictions["correct"] == 0).sum())
    return metrics, predictions


def _boundary_candidates(prompt: str) -> List[Dict[str, Any]]:
    candidates = []
    for match in CUE_PATTERN.finditer(prompt):
        start = max(0, match.start() - 40)
        end = min(len(prompt), match.end() + 40)
        candidates.append(
            {
                "cue": match.group(0),
                "cue_start": int(match.start()),
                "cue_end": int(match.end()),
                "candidate_text": prompt[start:end],
            }
        )
    return candidates


def _boundary_values(value: object) -> List[str]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    return [item for item in str(value).split("|") if item]


def _evaluate_boundary(
    frame: pd.DataFrame,
    model_path: Path,
) -> Tuple[Dict[str, Any], pd.DataFrame]:
    bundle = joblib.load(model_path)
    vectorizer = bundle["vectorizer"]
    model = bundle["model"]
    threshold = float(bundle["threshold"])

    candidate_rows: List[Dict[str, Any]] = []
    for row in frame.itertuples(index=False):
        expected = _boundary_values(row.reviewer_boundaries)
        for candidate in _boundary_candidates(row.prompt):
            candidate_rows.append(
                {
                    "review_id": row.review_id,
                    "sample_id": row.sample_id,
                    "prompt": row.prompt,
                    "expected_boundaries": "|".join(expected),
                    "reviewer_should_split": int(row.reviewer_should_split),
                    "reviewer_task_count": int(row.reviewer_task_count),
                    "family": row.family,
                    **candidate,
                    "is_boundary": int(candidate["cue"] in expected),
                }
            )
    candidates = pd.DataFrame(candidate_rows)
    if candidates.empty:
        raise ValueError("no boundary candidates were generated")
    probability = model.predict_proba(
        vectorizer.transform(candidates["candidate_text"].astype(str))
    )[:, 1]
    candidates["probability"] = probability
    candidates["prediction"] = (probability >= threshold).astype(int)
    candidates["correct"] = (candidates["prediction"] == candidates["is_boundary"]).astype(int)

    y_true = candidates["is_boundary"].to_numpy(dtype=int)
    candidate_metrics = _binary_metrics(y_true, probability, threshold)
    candidate_metrics["groups"] = {}
    for family in sorted(candidates["family"].unique()):
        mask = candidates["family"].to_numpy() == family
        candidate_metrics["groups"][family] = {
            "accuracy": float(candidates.loc[mask, "correct"].mean()),
            "support": int(mask.sum()),
        }

    prompt_rows: List[Dict[str, Any]] = []
    for row in frame.itertuples(index=False):
        expected = _boundary_values(row.reviewer_boundaries)
        selected_frame = candidates[
            (candidates["review_id"] == row.review_id) & (candidates["prediction"] == 1)
        ].sort_values("cue_start")
        predicted = selected_frame["cue"].astype(str).tolist()
        expected_count = len(expected)
        predicted_count = len(predicted)
        symmetric_difference = len(set(expected) ^ set(predicted))
        prompt_rows.append(
            {
                "review_id": row.review_id,
                "sample_id": row.sample_id,
                "family": row.family,
                "reviewer_should_split": int(row.reviewer_should_split),
                "expected_boundaries": "|".join(expected),
                "predicted_boundaries": "|".join(predicted),
                "expected_count": expected_count,
                "predicted_count": predicted_count,
                "exact_sequence_match": int(predicted == expected),
                "set_match": int(set(predicted) == set(expected)),
                "off_by_one": int(abs(predicted_count - expected_count) == 1),
                "near_boundary_match": int(
                    predicted == expected
                    or set(predicted) == set(expected)
                    or symmetric_difference == 1
                ),
                "count_absolute_error": abs(predicted_count - expected_count),
            }
        )
    prompt_level = pd.DataFrame(prompt_rows)
    metrics = {
        "candidate_level": candidate_metrics,
        "prompt_level": {
            "support": int(len(prompt_level)),
            "exact_sequence_match": float(prompt_level["exact_sequence_match"].mean()),
            "set_match": float(prompt_level["set_match"].mean()),
            "off_by_one": float(prompt_level["off_by_one"].mean()),
            "near_boundary_match": float(prompt_level["near_boundary_match"].mean()),
            "count_mae": float(prompt_level["count_absolute_error"].mean()),
        },
        "groups": {
            family: {
                "exact_sequence_match": float(
                    prompt_level.loc[prompt_level["family"] == family, "exact_sequence_match"].mean()
                ),
                "support": int((prompt_level["family"] == family).sum()),
            }
            for family in sorted(prompt_level["family"].unique())
        },
        "error_rows": int((prompt_level["exact_sequence_match"] == 0).sum()),
    }
    return metrics, candidates


def _classifier_probabilities(
    bundle: Dict[str, Any],
    frame: pd.DataFrame,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    texts = (
        frame["context"].fillna("").astype(str)
        + "\nUSER:\n"
        + frame["current_message"].fillna("").astype(str)
    )
    features = bundle["vectorizer"].transform(texts)
    if bundle.get("reducer") is not None:
        features = bundle["reducer"].transform(features)
    probabilities = np.zeros((len(frame), len(DIMENSIONS)), dtype=float)
    for index, label in enumerate(DIMENSIONS):
        estimator = bundle["estimators"].get(label)
        if estimator is not None:
            probabilities[:, index] = estimator.predict_proba(features)[:, 1]
    thresholds = np.asarray(
        [float(bundle["thresholds"].get(label, 0.5)) for label in DIMENSIONS],
        dtype=float,
    )
    predictions = (probabilities >= thresholds).astype(int)
    y_true = frame[DIMENSIONS].to_numpy(dtype=int)
    return y_true, probabilities, predictions


def _evaluate_task_classifier(
    data_path: Path,
    model_path: Path,
) -> Tuple[Dict[str, Any], pd.DataFrame]:
    bundle = joblib.load(model_path)
    frame = pd.read_parquet(data_path)
    frame = frame[frame["label_source"] == "human_reviewed"].copy()
    if frame.empty:
        raise ValueError("no human-reviewed rows found in the Data A test split")
    y_true, probabilities, predictions = _classifier_probabilities(bundle, frame)

    micro = precision_recall_fscore_support(
        y_true.ravel(),
        predictions.ravel(),
        average="micro",
        zero_division=0,
    )
    macro = precision_recall_fscore_support(
        y_true.ravel(),
        predictions.ravel(),
        average="macro",
        zero_division=0,
    )
    per_label: Dict[str, Any] = {}
    for index, label in enumerate(DIMENSIONS):
        precision, recall, f1, support = precision_recall_fscore_support(
            y_true[:, index],
            predictions[:, index],
            labels=[0, 1],
            zero_division=0,
        )
        item: Dict[str, Any] = {
            "threshold": float(bundle["thresholds"].get(label, 0.5)),
            "precision": float(precision[1]),
            "recall": float(recall[1]),
            "f1": float(f1[1]),
            "positive_support": int(support[1]),
            "negative_support": int(support[0]),
            "confusion_matrix": {
                "labels": [0, 1],
                "values": confusion_matrix(
                    y_true[:, index],
                    predictions[:, index],
                    labels=[0, 1],
                ).tolist(),
            },
        }
        if len(np.unique(y_true[:, index])) == 2:
            item["roc_auc"] = float(roc_auc_score(y_true[:, index], probabilities[:, index]))
            item["average_precision"] = float(
                average_precision_score(y_true[:, index], probabilities[:, index])
            )
        per_label[label] = item

    prediction_frame = frame[
        ["sample_id", "source_config", "task_name", "language_script", *DIMENSIONS]
    ].copy()
    for index, label in enumerate(DIMENSIONS):
        prediction_frame[f"{label}_probability"] = probabilities[:, index]
        prediction_frame[f"{label}_prediction"] = predictions[:, index]
        prediction_frame[f"{label}_error"] = (
            predictions[:, index] != y_true[:, index]
        ).astype(int)

    metrics = {
        "dataset": {
            "path": str(data_path),
            "split": "test",
            "label_source": "human_reviewed",
            "rows": int(len(frame)),
            "note": "Data A independent test split; not part of the 100-row Data B gold set",
        },
        "overall": {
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
        },
        "per_label": per_label,
        "language_groups": {
            str(language): {
                "rows": int(mask.sum()),
                "micro_f1": float(
                    precision_recall_fscore_support(
                        frame.loc[mask, DIMENSIONS].to_numpy(dtype=int).ravel(),
                        prediction_frame.loc[
                            mask,
                            [f"{label}_prediction" for label in DIMENSIONS],
                        ].to_numpy(dtype=int).ravel(),
                        average="micro",
                        zero_division=0,
                    )[2]
                ),
            }
            for language, mask in (
                (language, frame["language_script"].astype(str).to_numpy() == language)
                for language in sorted(frame["language_script"].astype(str).unique())
            )
        },
    }
    return metrics, prediction_frame


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--gold",
        default="ly/data/eval/gold_independent/gold_independent_v1.csv",
    )
    parser.add_argument(
        "--should-split-model",
        default="ly/data/models/dataB_600/structural_should_split_bundle.joblib",
    )
    parser.add_argument(
        "--boundary-model",
        default="ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib",
    )
    parser.add_argument(
        "--task-classifier-model",
        default="ly/data/models/task_classifier/logreg/model_bundle.joblib",
    )
    parser.add_argument(
        "--data-a-test",
        default="../data/splits/dataA_test.parquet",
    )
    parser.add_argument(
        "--out-dir",
        default="ly/experiments/gold_test_v1",
    )
    args = parser.parse_args()

    gold = pd.read_csv(args.gold)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if len(gold) != 100 or not (gold["review_status"] == "gold").all():
        raise ValueError("gold set must contain 100 reviewed rows")
    if gold["original_split"].isin(FORBIDDEN_SPLITS).any():
        raise ValueError("gold set contains train rows")

    should_split_metrics, should_split_predictions = _evaluate_should_split(
        gold,
        Path(args.should_split_model),
    )
    should_split_predictions.to_csv(
        out_dir / "should_split_predictions.csv",
        index=False,
        encoding="utf-8-sig",
    )
    _write_json(out_dir / "should_split_metrics.json", should_split_metrics)

    boundary_metrics, boundary_predictions = _evaluate_boundary(
        gold,
        Path(args.boundary_model),
    )
    boundary_predictions.to_csv(
        out_dir / "boundary_predictions.csv",
        index=False,
        encoding="utf-8-sig",
    )
    _write_json(out_dir / "boundary_metrics.json", boundary_metrics)

    classifier_metrics, classifier_predictions = _evaluate_task_classifier(
        Path(args.data_a_test),
        Path(args.task_classifier_model),
    )
    classifier_predictions.to_parquet(
        out_dir / "task_classifier_predictions.parquet",
        index=False,
    )
    classifier_errors = classifier_predictions[
        classifier_predictions[
            [f"{label}_error" for label in DIMENSIONS]
        ].to_numpy(dtype=int).sum(axis=1)
        > 0
    ]
    classifier_errors.to_parquet(out_dir / "task_classifier_errors.parquet", index=False)
    _write_json(out_dir / "task_classifier_metrics.json", classifier_metrics)

    summary = {
        "dataset_version": "gold_independent_v1.0.0",
        "gold_rows": int(len(gold)),
        "train_rows": int(gold["original_split"].isin(FORBIDDEN_SPLITS).sum()),
        "should_split": {
            "accuracy": should_split_metrics["accuracy"],
            "f1": should_split_metrics["f1"],
            "brier_score": should_split_metrics["brier_score"],
            "expected_calibration_error": should_split_metrics["expected_calibration_error"],
            "error_rows": should_split_metrics["error_rows"],
        },
        "boundary": {
            "candidate_accuracy": boundary_metrics["candidate_level"]["accuracy"],
            "candidate_f1": boundary_metrics["candidate_level"]["f1"],
            "prompt_exact_sequence_match": boundary_metrics["prompt_level"]["exact_sequence_match"],
            "prompt_near_boundary_match": boundary_metrics["prompt_level"]["near_boundary_match"],
            "error_rows": boundary_metrics["error_rows"],
        },
        "task_classifier": {
            "rows": classifier_metrics["dataset"]["rows"],
            "micro_f1": classifier_metrics["overall"]["micro"]["f1"],
            "macro_f1": classifier_metrics["overall"]["macro"]["f1"],
        },
        "models": {
            "should_split": str(Path(args.should_split_model)),
            "boundary": str(Path(args.boundary_model)),
            "task_classifier": str(Path(args.task_classifier_model)),
        },
    }
    _write_json(out_dir / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
