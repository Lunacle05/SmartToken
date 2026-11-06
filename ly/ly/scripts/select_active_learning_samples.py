"""Select high-uncertainty active-learning samples for human review."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np
import pandas as pd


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


def _probability_columns(label: str) -> str:
    return f"{label}_probability"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pool",
        default="../data/splits_external_reviewed/dataA_active_learning_pool.parquet",
    )
    parser.add_argument(
        "--model",
        default="ly/data/models/task_classifier/sentence_transformer_remediation_final_v1/model_bundle.joblib",
    )
    parser.add_argument(
        "--out",
        default="ly/data/active_learning/active_learning_worklist_v1.csv",
    )
    parser.add_argument(
        "--exclude",
        default="ly/data/active_learning/active_learning_worklist_v1.csv",
    )
    parser.add_argument("--review-prefix", default="AL")
    parser.add_argument("--agents-count", type=int, default=100)
    parser.add_argument("--if-count", type=int, default=100)
    parser.add_argument("--entropy-count", type=int, default=50)
    args = parser.parse_args()

    pool = pd.read_parquet(args.pool)
    exclude_ids = set()
    if args.exclude and Path(args.exclude).exists():
        previous = pd.read_csv(args.exclude)
        exclude_ids = set(previous["sample_id"].astype(str))
        pool = pool[~pool["sample_id"].astype(str).isin(exclude_ids)].copy()
    bundle = joblib.load(args.model)
    embedding_model_name = bundle["embedding_model_name"]
    if not Path(embedding_model_name).exists():
        raise ValueError(f"local embedding model not found: {embedding_model_name}")

    from sentence_transformers import SentenceTransformer

    embedding_model = SentenceTransformer(embedding_model_name)
    texts = _model_text(pool)
    features = embedding_model.encode(
        texts.astype(str).tolist(),
        batch_size=64,
        show_progress_bar=False,
        normalize_embeddings=True,
    )

    probabilities = np.zeros((len(pool), len(LABEL_COLS)), dtype=float)
    for index, label in enumerate(LABEL_COLS):
        estimator = bundle["estimators"].get(label)
        if estimator is not None:
            probabilities[:, index] = estimator.predict_proba(features)[:, 1]

    threshold_array = np.asarray(
        [float(bundle["thresholds"].get(label, 0.5)) for label in LABEL_COLS],
        dtype=float,
    )
    prediction = probabilities >= threshold_array
    entropy = -np.sum(
        probabilities * np.log(np.clip(probabilities, 1e-12, 1.0))
        + (1.0 - probabilities) * np.log(np.clip(1.0 - probabilities, 1e-12, 1.0)),
        axis=1,
    )

    work = pool.copy()
    for index, label in enumerate(LABEL_COLS):
        work[_probability_columns(label)] = probabilities[:, index]
        work[f"{label}_prediction"] = prediction[:, index].astype(int)
    work["entropy"] = entropy
    work["agents_threshold_distance"] = np.abs(
        probabilities[:, LABEL_COLS.index("agents")]
        - float(bundle["thresholds"]["agents"])
    )
    work["instruction_following_threshold_distance"] = np.abs(
        probabilities[:, LABEL_COLS.index("instruction_following")]
        - float(bundle["thresholds"]["instruction_following"])
    )

    selected_ids = set()
    selected_rows = []

    def take_closest(column: str, count: int, reason: str) -> None:
        candidates = work[~work["sample_id"].isin(selected_ids)].sort_values(column)
        chosen = candidates.head(count)
        for _, row in chosen.iterrows():
            selected_ids.add(row["sample_id"])
            selected_rows.append((row, reason))

    take_closest(
        "agents_threshold_distance",
        args.agents_count,
        "agents_threshold_uncertainty",
    )
    take_closest(
        "instruction_following_threshold_distance",
        args.if_count,
        "instruction_following_threshold_uncertainty",
    )
    entropy_candidates = work[~work["sample_id"].isin(selected_ids)].sort_values(
        "entropy", ascending=False
    )
    for _, row in entropy_candidates.head(args.entropy_count).iterrows():
        selected_ids.add(row["sample_id"])
        selected_rows.append((row, "high_label_entropy"))

    output_rows = []
    for row, reason in selected_rows:
        output: Dict[str, Any] = {
            "review_id": f"{args.review_prefix}-{len(output_rows) + 1:03d}",
            "sample_id": row["sample_id"],
            "source_config": row.get("source_config", ""),
            "task_name": row.get("task_name", ""),
            "context": row.get("context", ""),
            "prompt": row.get("current_message", ""),
            "selection_reason": reason,
            "entropy": float(row["entropy"]),
        }
        for label in LABEL_COLS:
            output[f"predicted_{label}"] = int(row[f"{label}_prediction"])
            output[f"{label}_probability"] = float(row[_probability_columns(label)])
        for label in LABEL_COLS:
            output[f"reviewer_{label}"] = ""
        output["review_status"] = "pending"
        output["reviewer_comment"] = ""
        output_rows.append(output)

    output_frame = pd.DataFrame(output_rows)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    output_frame.to_csv(out_path, index=False, encoding="utf-8-sig")

    stats = {
        "pool_rows": int(len(pool)),
        "excluded_rows": int(len(exclude_ids)),
        "selected_rows": int(len(output_frame)),
        "agents_uncertainty_rows": int(args.agents_count),
        "instruction_following_uncertainty_rows": int(args.if_count),
        "entropy_rows": int(args.entropy_count),
        "model": args.model,
        "output": str(out_path),
        "review_status": "pending",
    }
    stats_path = out_path.with_suffix(".stats.json")
    stats_path.write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
