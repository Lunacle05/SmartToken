"""Prefill reviewer labels in the active-learning worklist from model predictions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict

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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--worklist",
        default="ly/data/active_learning/active_learning_worklist_v1.csv",
    )
    parser.add_argument(
        "--out-csv",
        default="ly/data/active_learning/active_learning_worklist_v1_prefilled.csv",
    )
    parser.add_argument(
        "--out-xlsx",
        default="ly/data/active_learning/active_learning_worklist_v1_prefilled.xlsx",
    )
    parser.add_argument(
        "--model",
        default="ly/data/models/task_classifier/sentence_transformer_remediation_final_v1/model_bundle.joblib",
    )
    args = parser.parse_args()

    frame = pd.read_csv(args.worklist)
    required = {f"predicted_{label}" for label in LABEL_COLS}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"worklist is missing prediction columns: {sorted(missing)}")
    if len(frame) != 250:
        raise ValueError(f"expected 250 rows, got {len(frame)}")

    for label in LABEL_COLS:
        frame[f"reviewer_{label}"] = frame[f"predicted_{label}"].astype(int)

    frame["review_status"] = "pending"
    frame["reviewer_comment"] = ""
    frame["prefill_source"] = args.model
    frame["prefill_note"] = "Model prefill; review and correct before marking gold."

    out_csv = Path(args.out_csv)
    out_xlsx = Path(args.out_xlsx)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(out_csv, index=False, encoding="utf-8-sig")

    try:
        frame.to_excel(out_xlsx, index=False, sheet_name="active_learning")
    except ImportError:
        out_xlsx = None

    stats: Dict[str, object] = {
        "rows": int(len(frame)),
        "prefill_source": args.model,
        "review_status": "pending",
        "prefilled_labels": {
            label: int(frame[f"reviewer_{label}"].sum()) for label in LABEL_COLS
        },
        "output_csv": str(out_csv),
        "output_xlsx": str(out_xlsx) if out_xlsx else None,
    }
    stats_path = out_csv.with_suffix(".prefill_stats.json")
    stats_path.write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
