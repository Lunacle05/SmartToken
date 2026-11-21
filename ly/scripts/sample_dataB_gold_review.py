"""Sample 80 Data B rows for human gold review."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Dict, List

import pandas as pd


SAMPLE_PLAN = {
    "direct_normal": 30,
    "split_2_sequential": 15,
    "split_2_parallel": 8,
    "split_3_sequential": 12,
    "split_4_sequential": 7,
    "split_chinese": 8,
}


def _sample_family(frame: pd.DataFrame, family: str, count: int, seed: int) -> pd.DataFrame:
    subset = frame[frame["family"] == family].copy()
    if len(subset) < count:
        raise ValueError(f"not enough rows for {family}: {len(subset)} < {count}")
    return subset.sample(n=count, random_state=seed).reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="ly/data/annotations/dataB_600.parquet")
    parser.add_argument("--out", default="ly/data/annotations/dataB_gold_review_80.csv")
    parser.add_argument("--stats", default="ly/data/annotations/dataB_gold_review_80_stats.json")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    frame = pd.read_parquet(args.data)
    sampled_parts: List[pd.DataFrame] = []
    for family, count in SAMPLE_PLAN.items():
        sampled_parts.append(_sample_family(frame, family, count, args.seed))

    sampled = pd.concat(sampled_parts, ignore_index=True)
    sampled = sampled.sort_values("sample_id").reset_index(drop=True)

    rows: List[Dict[str, object]] = []
    for index, record in sampled.iterrows():
        current_task_count = 1 if record["should_split"] == 0 else len(
            str(record["expected_boundaries"]).split("|")
        ) + 1
        rows.append(
            {
                "review_id": f"REVIEW-{index + 1:03d}",
                "sample_id": record["sample_id"],
                "family": record["family"],
                "original_split": record["split"],
                "prompt": record["prompt"],
                "current_should_split": int(record["should_split"]),
                "current_task_count": int(current_task_count),
                "current_boundaries": record["expected_boundaries"],
                "current_dependency_mode": record["dependency_mode"],
                "current_global_constraints": record["global_constraints"],
                "reviewer_should_split": int(record["should_split"]),
                "reviewer_task_count": int(current_task_count),
                "reviewer_boundaries": record["expected_boundaries"],
                "reviewer_dependency_mode": record["dependency_mode"],
                "reviewer_global_constraints": record["global_constraints"],
                "review_decision": "confirm",
                "reviewer_comment": "",
                "review_status": "pending",
            }
        )

    output = pd.DataFrame(rows)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(args.out, index=False, encoding="utf-8-sig")

    stats = {
        "total_rows": int(len(output)),
        "by_family": {
            family: int((output["family"] == family).sum())
            for family in SAMPLE_PLAN
        },
        "by_original_split": {
            split: int((output["original_split"] == split).sum())
            for split in ("train", "valid", "test")
        },
        "by_current_should_split": {
            "direct": int((output["current_should_split"] == 0).sum()),
            "split": int((output["current_should_split"] == 1).sum()),
        },
        "seed": args.seed,
    }
    Path(args.stats).parent.mkdir(parents=True, exist_ok=True)
    Path(args.stats).write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
