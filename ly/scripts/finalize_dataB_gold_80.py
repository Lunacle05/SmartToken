"""Finalize the 80-row Data B human review workbook into a gold subset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from openpyxl import load_workbook


REQUIRED_COLUMNS = {
    "review_id",
    "sample_id",
    "family",
    "original_split",
    "prompt",
    "reviewer_should_split",
    "reviewer_task_count",
    "reviewer_boundaries",
    "reviewer_dependency_mode",
    "reviewer_global_constraints",
    "review_decision",
    "review_status",
}


def _validate(frame: pd.DataFrame) -> None:
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    if len(frame) != 80:
        raise ValueError(f"expected 80 rows, got {len(frame)}")
    if frame["review_id"].duplicated().any():
        raise ValueError("review_id must be unique")
    if frame["sample_id"].duplicated().any():
        raise ValueError("sample_id must be unique")
    if frame["prompt"].isna().any() or (frame["prompt"].astype(str).str.strip() == "").any():
        raise ValueError("prompt must be non-empty")

    errors: List[str] = []
    for row in frame.itertuples(index=False):
        should_split = int(row.reviewer_should_split)
        task_count = int(row.reviewer_task_count)
        boundaries = [value for value in str(row.reviewer_boundaries).split("|") if value]
        dependency_mode = str(row.reviewer_dependency_mode)

        if should_split not in (0, 1):
            errors.append(f"{row.review_id}: reviewer_should_split must be 0 or 1")

        if should_split == 0:
            if task_count != 1:
                errors.append(f"{row.review_id}: Direct must have task_count=1")
            if boundaries:
                errors.append(f"{row.review_id}: Direct must have empty boundaries")
            if dependency_mode != "none":
                errors.append(f"{row.review_id}: Direct must have dependency_mode=none")
        else:
            if task_count not in (2, 3, 4):
                errors.append(f"{row.review_id}: Split task_count must be 2-4")
            if len(boundaries) != task_count - 1:
                errors.append(
                    f"{row.review_id}: boundary count {len(boundaries)} "
                    f"does not match task_count {task_count}"
                )
            if dependency_mode not in ("sequential", "parallel"):
                errors.append(
                    f"{row.review_id}: Split dependency_mode must be sequential or parallel"
                )

        if row.review_status != "gold":
            errors.append(f"{row.review_id}: review_status must be gold")

    if errors:
        raise ValueError("validation failed:\n" + "\n".join(errors))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--review", default="ly/data/annotations/dataB_gold_review_80.xlsx")
    parser.add_argument("--out-parquet", default="ly/data/annotations/dataB_gold_80.parquet")
    parser.add_argument("--out-csv", default="ly/data/annotations/dataB_gold_80.csv")
    parser.add_argument("--stats", default="ly/data/annotations/dataB_gold_80_stats.json")
    args = parser.parse_args()

    review_path = Path(args.review)
    frame = pd.read_excel(review_path).fillna("")

    # Apply the reviewer-confirmed correction for REVIEW-005.
    mask = frame["review_id"] == "REVIEW-005"
    if not mask.any():
        raise ValueError("REVIEW-005 is missing")
    frame.loc[mask, "reviewer_boundaries"] = "同时"
    frame.loc[mask, "reviewer_task_count"] = 2
    frame.loc[mask, "reviewer_dependency_mode"] = "parallel"
    frame.loc[mask, "reviewer_global_constraints"] = ""
    frame.loc[mask, "review_decision"] = "confirm"
    frame.loc[mask, "reviewer_comment"] = ""

    # The reviewer confirmed all 80 rows.
    frame["review_status"] = "gold"

    _validate(frame)

    gold = pd.DataFrame(
        {
            "sample_id": frame["sample_id"],
            "prompt": frame["prompt"],
            "should_split": frame["reviewer_should_split"].astype(int),
            "expected_boundaries": frame["reviewer_boundaries"],
            "dependency_mode": frame["reviewer_dependency_mode"],
            "global_constraints": frame["reviewer_global_constraints"],
            "family": frame["family"],
            "split": frame["original_split"],
            "label_source": "human_reviewed_gold",
            "review_status": frame["review_status"],
            "reviewer_comment": frame["reviewer_comment"],
        }
    )

    Path(args.out_parquet).parent.mkdir(parents=True, exist_ok=True)
    gold.to_parquet(args.out_parquet, index=False)
    gold.to_csv(args.out_csv, index=False, encoding="utf-8-sig")

    stats: Dict[str, Any] = {
        "total_rows": int(len(gold)),
        "direct_rows": int((gold["should_split"] == 0).sum()),
        "split_rows": int((gold["should_split"] == 1).sum()),
        "by_family": {
            family: int((gold["family"] == family).sum())
            for family in sorted(gold["family"].unique())
        },
        "by_split": {
            split: int((gold["split"] == split).sum())
            for split in ("train", "valid", "test")
        },
        "review_status": {
            "gold": int((gold["review_status"] == "gold").sum()),
        },
        "validation": "PASS",
    }
    Path(args.stats).parent.mkdir(parents=True, exist_ok=True)
    Path(args.stats).write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Keep the source review workbook aligned with the exported gold subset.
    workbook = load_workbook(review_path)
    worksheet = workbook["review"]
    headers = {
        cell.value: cell.column for cell in worksheet[1] if cell.value is not None
    }
    for row in range(2, worksheet.max_row + 1):
        if worksheet.cell(row=row, column=headers["review_id"]).value != "REVIEW-005":
            continue
        worksheet.cell(row=row, column=headers["reviewer_boundaries"]).value = "同时"
        worksheet.cell(row=row, column=headers["reviewer_task_count"]).value = 2
        worksheet.cell(row=row, column=headers["reviewer_dependency_mode"]).value = "parallel"
        worksheet.cell(row=row, column=headers["reviewer_global_constraints"]).value = ""
        worksheet.cell(row=row, column=headers["review_decision"]).value = "confirm"
        worksheet.cell(row=row, column=headers["reviewer_comment"]).value = ""
        break
    for row in range(2, worksheet.max_row + 1):
        worksheet.cell(row=row, column=headers["review_status"]).value = "gold"
    workbook.save(review_path)

    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
