"""Validate and normalize a real user-traffic export from LLC."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd


REQUIRED_COLUMNS = {
    "request_id",
    "session_id",
    "timestamp",
    "language",
    "original_prompt",
    "turn_index",
    "has_material",
    "material_reference",
}


def _normalize(frame: pd.DataFrame) -> pd.DataFrame:
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")

    frame = frame.copy()
    frame["request_id"] = frame["request_id"].astype(str).str.strip()
    frame["session_id"] = frame["session_id"].astype(str).str.strip()
    frame["language"] = frame["language"].astype(str).str.strip().str.lower()
    frame["original_prompt"] = frame["original_prompt"].astype(str).str.strip()
    frame["material_reference"] = frame["material_reference"].fillna("").astype(str).str.strip()
    frame["turn_index"] = pd.to_numeric(frame["turn_index"], errors="raise").astype(int)
    frame["has_material"] = frame["has_material"].map(
        {True: True, False: False, "true": True, "false": False, "1": True, "0": False}
    )
    if frame["has_material"].isna().any():
        raise ValueError("has_material must be a boolean")

    errors: list[str] = []
    if frame["request_id"].duplicated().any():
        errors.append("request_id must be unique")
    if (frame["request_id"] == "").any():
        errors.append("request_id must be non-empty")
    if (frame["session_id"] == "").any():
        errors.append("session_id must be non-empty")
    if (frame["original_prompt"] == "").any():
        errors.append("original_prompt must be non-empty")
    if (frame["original_prompt"].str.len() > 20000).any():
        errors.append("original_prompt exceeds 20,000 characters")
    if (frame["turn_index"] < 0).any():
        errors.append("turn_index must be non-negative")
    if (frame["language"] == "").any():
        errors.append("language must be non-empty")

    material_missing = frame["has_material"] & (frame["material_reference"] == "")
    if material_missing.any():
        errors.append("material_reference is required when has_material=true")

    try:
        pd.to_datetime(frame["timestamp"], errors="raise")
    except Exception:
        errors.append("timestamp must be ISO-8601")

    if errors:
        raise ValueError("; ".join(errors))
    return frame


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="ly/data/real_prompts/user_traffic.csv")
    parser.add_argument("--output", default="ly/data/real_prompts/user_traffic.normalized.csv")
    parser.add_argument("--stats", default="ly/data/real_prompts/user_traffic.stats.json")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"real traffic export not found: {input_path}")

    frame = _normalize(pd.read_csv(input_path))
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_path, index=False, encoding="utf-8-sig")

    stats: dict[str, Any] = {
        "input": str(input_path),
        "output": str(output_path),
        "rows": int(len(frame)),
        "unique_request_ids": int(frame["request_id"].nunique()),
        "unique_sessions": int(frame["session_id"].nunique()),
        "duplicate_prompts": int(frame["original_prompt"].duplicated().sum()),
        "languages": frame["language"].value_counts().to_dict(),
        "material_rows": int(frame["has_material"].sum()),
    }
    Path(args.stats).write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
