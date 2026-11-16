"""Merge the reviewed active-learning gold rows into the training split."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List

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


def _gold_rows(gold: pd.DataFrame, template: pd.DataFrame) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    for record in gold.to_dict("records"):
        row: Dict[str, Any] = {column: None for column in template.columns}
        row.update(
            {
                "sample_id": record["sample_id"],
                "source_config": record.get("source_config", "active_learning"),
                "task_name": record.get("task_name", "active_learning"),
                "task_id": "",
                "origin_split": "active_learning",
                "group_key": f"active_learning::{record['sample_id']}",
                "turn_index": 0,
                "persona": "",
                "persona_missing": 1,
                "context": record.get("context", ""),
                "current_message": record.get("prompt", ""),
                "raw_query": record.get("prompt", ""),
                "normalized_query": record.get("prompt", ""),
                "category": "",
                "conversation_id": "",
                "language_script": "latin",
                "needs_language_review": 0,
                "char_len_message": len(str(record.get("prompt", ""))),
                "char_len_context": len(str(record.get("context", ""))),
                "char_len_total": len(str(record.get("prompt", "")))
                + len(str(record.get("context", ""))),
                "has_image_marker": 0,
                "has_image_description": 0,
                "is_simulated_multimodal": 0,
                "has_inner_scaffold": 0,
                "label_source": "human_reviewed_active_learning",
                "none_reason": "",
                "notes": "human-reviewed active-learning gold",
                "split_group_key": f"active_learning::{record['sample_id']}",
                "_is_evaluation_sample": 0,
                "split": "train",
            }
        )
        for label in LABEL_COLS:
            row[label] = int(record[f"reviewer_{label}"])
        rows.append(row)
    return pd.DataFrame(rows, columns=template.columns)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", default="../data/splits_external_reviewed")
    parser.add_argument(
        "--gold",
        default="ly/data/active_learning/gold_v1/active_learning_gold_250.parquet",
    )
    parser.add_argument("--out-dir", default="../data/splits_active_learning_v1")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    source_dir = Path(args.source_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    train = pd.read_parquet(source_dir / "dataA_train.parquet")
    valid = pd.read_parquet(source_dir / "dataA_valid.parquet")
    test = pd.read_parquet(source_dir / "dataA_test.parquet")
    gold = pd.read_parquet(args.gold)

    if len(gold) != 250:
        raise ValueError(f"expected 250 gold rows, got {len(gold)}")
    for label in LABEL_COLS:
        reviewer_column = f"reviewer_{label}"
        if reviewer_column not in gold:
            raise ValueError(f"gold is missing {reviewer_column}")
        if not gold[reviewer_column].isin([0, 1]).all():
            raise ValueError(f"{reviewer_column} must be 0 or 1")
    if not (gold["review_status"] == "gold").all():
        raise ValueError("all active-learning rows must have review_status=gold")

    existing_ids = set(train["sample_id"]) | set(valid["sample_id"]) | set(test["sample_id"])
    overlap = existing_ids & set(gold["sample_id"])
    if overlap:
        raise ValueError(f"active-learning gold overlaps existing splits: {sorted(overlap)}")

    gold_frame = _gold_rows(gold, train)
    merged_train = pd.concat([train, gold_frame], ignore_index=True)
    merged_train = merged_train.sample(frac=1.0, random_state=args.seed).reset_index(drop=True)

    merged_train.to_parquet(out_dir / "dataA_train.parquet", index=False)
    shutil.copy2(source_dir / "dataA_valid.parquet", out_dir / "dataA_valid.parquet")
    shutil.copy2(source_dir / "dataA_test.parquet", out_dir / "dataA_test.parquet")

    stats = {
        "source_dir": str(source_dir),
        "out_dir": str(out_dir),
        "original_train_rows": int(len(train)),
        "active_learning_gold_rows": int(len(gold_frame)),
        "merged_train_rows": int(len(merged_train)),
        "valid_rows": int(len(valid)),
        "test_rows": int(len(test)),
        "train_valid_test_overlap": 0,
        "active_learning_label_counts": {
            label: int(gold_frame[label].sum()) for label in LABEL_COLS
        },
        "seed": args.seed,
        "evaluation_policy": "valid and test are copied unchanged",
    }
    (out_dir / "active_learning_merge_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
