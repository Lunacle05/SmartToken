"""Build a train-free Data B gold review worklist.

The independent gold test set must never contain rows from the original
training split. This script therefore samples only from `valid` and `test`,
prefills reviewer fields for convenience, and emits an explicit leak report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import pandas as pd


ALLOWED_SPLITS = ("valid", "test")
FORBIDDEN_SPLITS = ("train",)

TARGET_QUotas = {
    "direct_normal": 30,
    "split_2_parallel": 10,
    "split_2_sequential": 22,
    "split_3_sequential": 15,
    "split_4_sequential": 16,
    "split_chinese": 7,
}

REVIEW_COLUMNS = [
    "review_id",
    "sample_id",
    "family",
    "original_split",
    "prompt",
    "current_should_split",
    "current_task_count",
    "current_boundaries",
    "current_dependency_mode",
    "current_global_constraints",
    "reviewer_should_split",
    "reviewer_task_count",
    "reviewer_boundaries",
    "reviewer_dependency_mode",
    "reviewer_global_constraints",
    "review_decision",
    "reviewer_comment",
    "review_status",
    "source_label_status",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _task_count(row: pd.Series) -> int:
    if int(row["should_split"]) == 0:
        return 1
    return len(str(row["expected_boundaries"]).split("|")) + 1


def _validate_source(frame: pd.DataFrame) -> None:
    required = {
        "sample_id",
        "prompt",
        "should_split",
        "expected_boundaries",
        "dependency_mode",
        "global_constraints",
        "family",
        "split",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"source is missing columns: {sorted(missing)}")
    if frame["sample_id"].duplicated().any():
        raise ValueError("source sample_id values must be unique")
    if frame["prompt"].isna().any() or (frame["prompt"].astype(str).str.strip() == "").any():
        raise ValueError("source prompt values must be non-empty")


def _validate_gold(frame: pd.DataFrame) -> None:
    required = {"sample_id", "prompt", "should_split", "expected_boundaries", "dependency_mode", "global_constraints", "family", "split", "review_status"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"gold source is missing columns: {sorted(missing)}")
    if frame["sample_id"].duplicated().any():
        raise ValueError("gold sample_id values must be unique")
    if not (frame["review_status"] == "gold").all():
        raise ValueError("all rows in the gold source must have review_status=gold")


def _select_rows(source: pd.DataFrame, gold: pd.DataFrame, seed: int) -> pd.DataFrame:
    allowed = source[source["split"].isin(ALLOWED_SPLITS)].copy()
    if allowed.empty:
        raise ValueError("no rows are available from valid/test")

    existing_gold = gold[gold["split"].isin(ALLOWED_SPLITS)].copy()
    existing_ids = set(existing_gold["sample_id"])

    selected_parts: List[pd.DataFrame] = []
    for family, target in TARGET_QUotas.items():
        family_rows = allowed[allowed["family"] == family].copy()
        gold_rows = family_rows[family_rows["sample_id"].isin(existing_ids)].copy()
        if len(gold_rows) > target:
            raise ValueError(f"existing gold rows exceed target for {family}: {len(gold_rows)} > {target}")

        remaining = family_rows[~family_rows["sample_id"].isin(existing_ids)].copy()
        needed = target - len(gold_rows)
        if len(remaining) < needed:
            raise ValueError(
                f"not enough valid/test candidates for {family}: "
                f"available={len(remaining)}, needed={needed}"
            )
        if needed:
            remaining = remaining.sample(n=needed, random_state=seed).reset_index(drop=True)
        else:
            remaining = remaining.iloc[0:0].copy()

        selected_parts.extend([gold_rows, remaining])

    selected = pd.concat(selected_parts, ignore_index=True)
    selected = selected.drop_duplicates(subset=["sample_id"]).reset_index(drop=True)
    selected = selected.sort_values(["family", "sample_id"]).reset_index(drop=True)
    return selected


def _build_review_frame(selected: pd.DataFrame, gold: pd.DataFrame) -> pd.DataFrame:
    gold_by_id = gold.set_index("sample_id")
    rows: List[Dict[str, object]] = []

    for index, record in selected.iterrows():
        is_gold = record["sample_id"] in gold_by_id.index
        if is_gold:
            gold_record = gold_by_id.loc[record["sample_id"]]
            reviewer_should_split = int(gold_record["should_split"])
            reviewer_boundaries = str(gold_record["expected_boundaries"])
            reviewer_dependency_mode = str(gold_record["dependency_mode"])
            reviewer_global_constraints = str(gold_record["global_constraints"])
            reviewer_task_count = 1 if reviewer_should_split == 0 else len(reviewer_boundaries.split("|")) + 1
            review_decision = "confirm"
            review_status = "gold"
            source_label_status = "existing_gold"
        else:
            reviewer_should_split = int(record["should_split"])
            reviewer_boundaries = str(record["expected_boundaries"])
            reviewer_dependency_mode = str(record["dependency_mode"])
            reviewer_global_constraints = str(record["global_constraints"])
            reviewer_task_count = 1 if reviewer_should_split == 0 else len(reviewer_boundaries.split("|")) + 1
            review_decision = "pending"
            review_status = "pending"
            source_label_status = "silver_candidate"

        rows.append(
            {
                "review_id": f"GOLD-{index + 1:03d}",
                "sample_id": record["sample_id"],
                "family": record["family"],
                "original_split": record["split"],
                "prompt": record["prompt"],
                "current_should_split": int(record["should_split"]),
                "current_task_count": _task_count(record),
                "current_boundaries": str(record["expected_boundaries"]),
                "current_dependency_mode": str(record["dependency_mode"]),
                "current_global_constraints": str(record["global_constraints"]),
                "reviewer_should_split": reviewer_should_split,
                "reviewer_task_count": reviewer_task_count,
                "reviewer_boundaries": reviewer_boundaries,
                "reviewer_dependency_mode": reviewer_dependency_mode,
                "reviewer_global_constraints": reviewer_global_constraints,
                "review_decision": review_decision,
                "reviewer_comment": "",
                "review_status": review_status,
                "source_label_status": source_label_status,
            }
        )

    return pd.DataFrame(rows, columns=REVIEW_COLUMNS)


def _stats(frame: pd.DataFrame) -> Dict[str, object]:
    return {
        "total_rows": int(len(frame)),
        "by_split": {
            split: int((frame["original_split"] == split).sum())
            for split in ALLOWED_SPLITS
        },
        "by_family": {
            family: int((frame["family"] == family).sum())
            for family in TARGET_QUotas
        },
        "by_should_split": {
            "direct": int((frame["reviewer_should_split"] == 0).sum()),
            "split": int((frame["reviewer_should_split"] == 1).sum()),
        },
        "by_review_status": {
            "gold": int((frame["review_status"] == "gold").sum()),
            "pending": int((frame["review_status"] == "pending").sum()),
        },
        "by_source_label_status": {
            "existing_gold": int((frame["source_label_status"] == "existing_gold").sum()),
            "silver_candidate": int((frame["source_label_status"] == "silver_candidate").sum()),
        },
    }


def _leak_report(frame: pd.DataFrame) -> Dict[str, object]:
    train_rows = frame[frame["original_split"].isin(FORBIDDEN_SPLITS)]
    duplicate_prompts = int(frame["prompt"].duplicated().sum())
    return {
        "forbidden_split": list(FORBIDDEN_SPLITS),
        "forbidden_split_count": int(len(train_rows)),
        "forbidden_sample_ids": train_rows["sample_id"].tolist(),
        "allowed_splits": list(ALLOWED_SPLITS),
        "duplicate_prompt_count": duplicate_prompts,
        "unique_prompt_count": int(frame["prompt"].nunique()),
        "status": "PASS" if len(train_rows) == 0 and duplicate_prompts == 0 else "FAIL",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="ly/data/annotations/dataB_600.csv")
    parser.add_argument("--gold", default="ly/data/annotations/dataB_gold_80.csv")
    parser.add_argument("--out-dir", default="ly/data/eval/gold_independent")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    source_path = Path(args.source)
    gold_path = Path(args.gold)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    source = pd.read_csv(source_path)
    gold = pd.read_csv(gold_path)
    _validate_source(source)
    _validate_gold(gold)

    selected = _select_rows(source, gold, args.seed)
    review = _build_review_frame(selected, gold)
    if len(review) != sum(TARGET_QUotas.values()):
        raise ValueError(
            f"expected {sum(TARGET_QUotas.values())} rows, got {len(review)}"
        )

    review_path = out_dir / "gold_review_100.csv"
    stats_path = out_dir / "gold_review_100_stats.json"
    leak_path = out_dir / "leak_check.json"
    manifest_path = out_dir / "manifest.json"

    review.to_csv(review_path, index=False, encoding="utf-8-sig")
    stats = _stats(review)
    leak = _leak_report(review)
    if leak["status"] != "PASS":
        raise ValueError(f"leak check failed: {leak}")

    manifest = {
        "dataset_name": "DataB independent gold review worklist",
        "version": "v0.1-pending-review",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": args.seed,
        "allowed_splits": list(ALLOWED_SPLITS),
        "forbidden_splits": list(FORBIDDEN_SPLITS),
        "source": {
            "path": str(source_path),
            "sha256": _sha256(source_path),
        },
        "gold_source": {
            "path": str(gold_path),
            "sha256": _sha256(gold_path),
        },
        "output": {
            "path": str(review_path),
            "sha256": _sha256(review_path),
        },
        "target_quotas": TARGET_QUotas,
        "review_status": "pending",
    }

    stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    leak_path.write_text(json.dumps(leak, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"stats": stats, "leak_check": leak}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
