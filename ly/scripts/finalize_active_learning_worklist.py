"""Freeze the reviewed active-learning worklist into a gold supplement."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any, Dict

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


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _validate(frame: pd.DataFrame) -> None:
    if len(frame) != 250:
        raise ValueError(f"expected 250 rows, got {len(frame)}")
    for column in ("review_id", "sample_id"):
        if frame[column].duplicated().any():
            raise ValueError(f"{column} must be unique")
    for label in LABEL_COLS:
        reviewer_column = f"reviewer_{label}"
        if reviewer_column not in frame:
            raise ValueError(f"missing reviewer column: {reviewer_column}")
        values = frame[reviewer_column].dropna()
        if not values.isin([0, 1]).all():
            raise ValueError(f"{reviewer_column} must contain only 0 or 1")
        if frame[reviewer_column].isna().any():
            raise ValueError(f"{reviewer_column} has missing values")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--review",
        default="ly/data/active_learning/active_learning_worklist_v1_prefilled.xlsx",
    )
    parser.add_argument(
        "--out-dir",
        default="ly/data/active_learning/gold_v1",
    )
    parser.add_argument(
        "--version",
        default="active_learning_gold_v1.0.0",
    )
    args = parser.parse_args()

    review_path = Path(args.review)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    source_sha256 = _sha256(review_path)

    if review_path.suffix.lower() == ".csv":
        frame = pd.read_csv(review_path)
    else:
        frame = pd.read_excel(review_path)
    _validate(frame)

    frame["review_status"] = "gold"
    frame["confirmed_by"] = "Lucinda"
    frame["confirmed_at"] = date.today().isoformat()
    frame["review_method"] = "human_review_user_confirmed"

    csv_path = out_dir / "active_learning_gold_250.csv"
    parquet_path = out_dir / "active_learning_gold_250.parquet"
    stats_path = out_dir / "active_learning_gold_250_stats.json"
    manifest_path = out_dir / "manifest.json"

    frame.to_csv(csv_path, index=False, encoding="utf-8-sig")
    frame.to_parquet(parquet_path, index=False)

    agreement = {
        label: float(
            (frame[f"reviewer_{label}"] == frame[f"predicted_{label}"]).mean()
        )
        for label in LABEL_COLS
    }
    stats: Dict[str, Any] = {
        "version": args.version,
        "rows": int(len(frame)),
        "review_status": {
            "gold": int((frame["review_status"] == "gold").sum()),
            "pending": int((frame["review_status"] == "pending").sum()),
        },
        "label_counts": {
            label: int(frame[f"reviewer_{label}"].sum()) for label in LABEL_COLS
        },
        "model_vs_human_agreement": agreement,
        "review_method": "human_review_user_confirmed",
        "reviewer": "Lucinda",
        "confirmed_at": date.today().isoformat(),
        "inter_annotator_kappa": None,
        "inter_annotator_kappa_status": "not applicable; one human reviewer",
    }
    stats_path.write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    manifest = {
        "dataset_name": "Active-learning human-reviewed gold supplement",
        "version": args.version,
        "source_workbook": {
            "path": str(review_path),
            "sha256": source_sha256,
        },
        "artifacts": {
            "csv": {
                "path": str(csv_path),
                "sha256": _sha256(csv_path),
            },
            "parquet": {
                "path": str(parquet_path),
                "sha256": _sha256(parquet_path),
            },
            "stats": {
                "path": str(stats_path),
                "sha256": _sha256(stats_path),
            },
        },
        "review_status": "gold",
        "review_method": "human_review_user_confirmed",
        "reviewer": "Lucinda",
        "confirmed_at": date.today().isoformat(),
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "version": manifest["version"],
                "rows": int(len(frame)),
                "gold_rows": int((frame["review_status"] == "gold").sum()),
                "label_counts": stats["label_counts"],
                "model_vs_human_agreement": agreement,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
