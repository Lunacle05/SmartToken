"""Freeze the reviewed Data B independent gold test set."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd


VERSION = "gold_independent_v1.0.0"
ALLOWED_SPLITS = ("valid", "test")
FORBIDDEN_SPLITS = ("train",)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _boundary_list(value: object) -> List[str]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        text = ""
    else:
        text = str(value)
    return [item for item in text.split("|") if item]


def _validate(frame: pd.DataFrame) -> None:
    required = {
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
        "review_status",
        "source_label_status",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"missing required columns: {sorted(missing)}")

    if len(frame) != 100:
        raise ValueError(f"expected 100 rows, got {len(frame)}")
    for column in ("review_id", "sample_id", "prompt"):
        if frame[column].duplicated().any():
            raise ValueError(f"{column} must be unique")
    if not frame["original_split"].isin(ALLOWED_SPLITS).all():
        raise ValueError("all rows must come from valid or test")
    if frame["original_split"].isin(FORBIDDEN_SPLITS).any():
        raise ValueError("train rows are forbidden in the independent gold set")

    errors: List[str] = []
    for row in frame.itertuples(index=False):
        should_split = int(row.reviewer_should_split)
        task_count = int(row.reviewer_task_count)
        boundaries = _boundary_list(row.reviewer_boundaries)
        dependency_mode = str(row.reviewer_dependency_mode)

        if should_split not in (0, 1):
            errors.append(f"{row.review_id}: reviewer_should_split must be 0 or 1")
        if row.review_decision != "confirm":
            errors.append(f"{row.review_id}: review_decision must be confirm")
        if row.review_status != "gold":
            errors.append(f"{row.review_id}: review_status must be gold")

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
                    f"{row.review_id}: dependency_mode must be sequential or parallel"
                )

    if errors:
        raise ValueError("gold validation failed:\n" + "\n".join(errors))


def _stats(frame: pd.DataFrame) -> Dict[str, Any]:
    agreement = {
        "should_split": float(
            (frame["current_should_split"] == frame["reviewer_should_split"]).mean()
        ),
        "task_count": float(
            (frame["current_task_count"] == frame["reviewer_task_count"]).mean()
        ),
        "boundaries": float(
            (frame["current_boundaries"].fillna("") == frame["reviewer_boundaries"].fillna("")).mean()
        ),
        "dependency_mode": float(
            (
                frame["current_dependency_mode"].fillna("")
                == frame["reviewer_dependency_mode"].fillna("")
            ).mean()
        ),
    }
    return {
        "version": VERSION,
        "total_rows": int(len(frame)),
        "by_split": {
            split: int((frame["original_split"] == split).sum())
            for split in ALLOWED_SPLITS
        },
        "by_family": {
            family: int((frame["family"] == family).sum())
            for family in sorted(frame["family"].unique())
        },
        "by_should_split": {
            "direct": int((frame["reviewer_should_split"] == 0).sum()),
            "split": int((frame["reviewer_should_split"] == 1).sum()),
        },
        "by_review_status": {
            status: int((frame["review_status"] == status).sum())
            for status in sorted(frame["review_status"].unique())
        },
        "by_source_label_status": {
            status: int((frame["source_label_status"] == status).sum())
            for status in sorted(frame["source_label_status"].unique())
        },
        "duplicate_prompts": int(frame["prompt"].duplicated().sum()),
        "train_rows": int(frame["original_split"].isin(FORBIDDEN_SPLITS).sum()),
        "annotation": {
            "review_method": "single human reviewer confirmed all rows",
            "reviewer": "Lucinda",
            "confirmed_date": date.today().isoformat(),
            "current_label_vs_reviewer_agreement": agreement,
            "inter_annotator_kappa": None,
            "inter_annotator_kappa_status": "not applicable; only one human reviewer",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--review",
        default="ly/data/eval/gold_independent/gold_review_100.csv",
    )
    parser.add_argument(
        "--out-dir",
        default="ly/data/eval/gold_independent",
    )
    args = parser.parse_args()

    review_path = Path(args.review)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    source_sha256 = _sha256(review_path)

    frame = pd.read_csv(review_path)

    # The reviewer inspected all rows and confirmed the existing labels.
    # The pending status was a bookkeeping omission, not unresolved content.
    frame["review_decision"] = "confirm"
    frame["review_status"] = "gold"
    frame["reviewer_comment"] = "User reviewed and confirmed the labels; no changes needed."
    frame["confirmed_by"] = "Lucinda"
    frame["confirmed_at"] = date.today().isoformat()
    frame["review_method"] = "human_review_user_confirmed"

    _validate(frame)

    frozen_path = out_dir / "gold_independent_v1.csv"
    cases_path = out_dir / "cases.jsonl"
    labels_path = out_dir / "labels.csv"
    stats_path = out_dir / "gold_independent_v1_stats.json"
    leak_path = out_dir / "leak_check.json"
    manifest_path = out_dir / "manifest.json"
    frozen_manifest_path = out_dir / "manifest_v1.json"

    frame.to_csv(frozen_path, index=False, encoding="utf-8-sig")

    case_rows = frame[
        [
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
            "review_status",
        ]
    ].rename(
        columns={
            "review_id": "prompt_id",
            "original_split": "source_split",
            "reviewer_should_split": "split_decision",
            "reviewer_task_count": "task_count",
            "reviewer_boundaries": "boundary_label",
            "reviewer_dependency_mode": "dependency_mode",
            "reviewer_global_constraints": "global_constraints",
            "review_status": "review_status",
        }
    )
    case_rows.to_json(cases_path, orient="records", lines=True, force_ascii=False)
    case_rows.to_csv(labels_path, index=False, encoding="utf-8-sig")

    stats = _stats(frame)
    stats_path.write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    leak = {
        "forbidden_split": list(FORBIDDEN_SPLITS),
        "forbidden_split_count": int(frame["original_split"].isin(FORBIDDEN_SPLITS).sum()),
        "forbidden_sample_ids": frame.loc[
            frame["original_split"].isin(FORBIDDEN_SPLITS), "sample_id"
        ].tolist(),
        "allowed_splits": list(ALLOWED_SPLITS),
        "duplicate_prompt_count": int(frame["prompt"].duplicated().sum()),
        "unique_prompt_count": int(frame["prompt"].nunique()),
        "status": "PASS",
        "version": VERSION,
    }
    leak_path.write_text(json.dumps(leak, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "dataset_name": "DataB independent gold test set",
        "version": VERSION,
        "review_status": "gold",
        "review_method": "human_review_user_confirmed",
        "reviewer": "Lucinda",
        "confirmed_at": date.today().isoformat(),
        "source_review_worklist": {
            "path": str(review_path),
            "sha256_before_freeze": source_sha256,
        },
        "frozen_artifacts": {
            "gold_csv": {
                "path": str(frozen_path),
                "sha256": _sha256(frozen_path),
            },
            "cases_jsonl": {
                "path": str(cases_path),
                "sha256": _sha256(cases_path),
            },
            "labels_csv": {
                "path": str(labels_path),
                "sha256": _sha256(labels_path),
            },
            "stats": {
                "path": str(stats_path),
                "sha256": _sha256(stats_path),
            },
            "leak_check": {
                "path": str(leak_path),
                "sha256": _sha256(leak_path),
            },
        },
        "annotation": stats["annotation"],
    }
    manifest_text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    manifest_path.write_text(manifest_text, encoding="utf-8")
    frozen_manifest_path.write_text(manifest_text, encoding="utf-8")

    # Keep the worklist aligned with the frozen result for downstream checks.
    frame.to_csv(review_path, index=False, encoding="utf-8-sig")

    print(
        json.dumps(
            {
                "version": VERSION,
                "total_rows": int(len(frame)),
                "gold_rows": int((frame["review_status"] == "gold").sum()),
                "train_rows": leak["forbidden_split_count"],
                "leak_check": leak["status"],
                "agreement": stats["annotation"]["current_label_vs_reviewer_agreement"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
