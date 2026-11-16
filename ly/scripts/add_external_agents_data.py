"""Add real external agents examples to the remediation training split."""

from __future__ import annotations

import argparse
import json
import random
import shutil
from pathlib import Path
from typing import Dict, List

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


def _hermes_texts(path: Path, count: int, seed: int) -> List[str]:
    with path.open(encoding="utf-8") as handle:
        records = json.load(handle)
    texts = []
    for record in records:
        conversations = record.get("conversations", [])
        user_messages = [
            message.get("value", "").strip()
            for message in conversations
            if message.get("from") == "human" and message.get("value", "").strip()
        ]
        if user_messages:
            texts.append(user_messages[0])
    rng = random.Random(seed)
    rng.shuffle(texts)
    return texts[:count]


def _toolbench_texts(path: Path, count: int, seed: int) -> List[str]:
    frame = pd.read_parquet(path, columns=["query", "domain"])
    frame = frame.drop_duplicates(subset=["query"])
    rng = random.Random(seed + 1)
    frame = frame.sample(n=min(count, len(frame)), random_state=rng.randint(0, 2**31 - 1))
    return frame["query"].astype(str).tolist()


def _row(text: str, source: str, index: int) -> Dict[str, object]:
    labels = {label: 0 for label in LABEL_COLS}
    labels["agents"] = 1
    return {
        "sample_id": f"REMEDIATION-AGENTS-REAL-{source}-{index:04d}",
        "source_config": f"external_real_agents::{source}",
        "task_name": "real_function_calling",
        "task_id": "",
        "origin_split": "train",
        "group_key": f"external_real_agents::{source}::{index}",
        "turn_index": 0,
        "persona": "",
        "persona_missing": 1,
        "context": "",
        "current_message": text,
        "raw_query": text,
        "normalized_query": text,
        "category": "function_calling",
        "conversation_id": "",
        "language_script": "latin",
        "needs_language_review": 0,
        "char_len_message": len(text),
        "char_len_context": 0,
        "char_len_total": len(text),
        "has_image_marker": 0,
        "has_image_description": 0,
        "is_simulated_multimodal": 0,
        "has_inner_scaffold": 0,
        "label_source": "external_real_agents",
        "none_reason": "",
        "notes": "real external function-calling sample",
        "split_group_key": f"external_real_agents::{source}::{index}",
        "_is_evaluation_sample": 0,
        "split": "train",
        **labels,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--hermes",
        default=r"C:\Users\Lucinda\.cache\huggingface\hub\datasets--NousResearch--hermes-function-calling-v1\snapshots\dae3e1d28cfbcf4b915c04ea1e072030529b4bda\func-calling-singleturn.json",
    )
    parser.add_argument(
        "--toolbench",
        default=r"C:\Users\Lucinda\.cache\huggingface\hub\datasets--Maurus--ToolBench\snapshots\075bdaa040067084426d5828d29e09990b0824ad\data\train-00000-of-00002-fa9fb96dbe89d358.parquet",
    )
    parser.add_argument("--source-dir", default="../data/splits_remediation_v1")
    parser.add_argument("--out-dir", default="../data/splits_remediation_v2")
    parser.add_argument("--per-source", type=int, default=250)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    source_dir = Path(args.source_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    train = pd.read_parquet(source_dir / "dataA_train.parquet")
    valid = pd.read_parquet(source_dir / "dataA_valid.parquet")
    test = pd.read_parquet(source_dir / "dataA_test.parquet")

    hermes_texts = _hermes_texts(Path(args.hermes), args.per_source, args.seed)
    toolbench_texts = _toolbench_texts(Path(args.toolbench), args.per_source, args.seed)

    rows: List[Dict[str, object]] = []
    for index, text in enumerate(hermes_texts):
        rows.append(_row(text, "hermes", index + 1))
    for index, text in enumerate(toolbench_texts):
        rows.append(_row(text, "toolbench", index + 1))

    augmentation = pd.DataFrame(rows)
    augmented_train = pd.concat([train, augmentation], ignore_index=True)
    augmented_train = augmented_train.sample(frac=1.0, random_state=args.seed).reset_index(drop=True)

    augmented_train.to_parquet(out_dir / "dataA_train.parquet", index=False)
    shutil.copy2(source_dir / "dataA_valid.parquet", out_dir / "dataA_valid.parquet")
    shutil.copy2(source_dir / "dataA_test.parquet", out_dir / "dataA_test.parquet")

    stats = {
        "source_dir": str(source_dir),
        "out_dir": str(out_dir),
        "original_train_rows": int(len(train)),
        "hermes_agents_rows": int(len(hermes_texts)),
        "toolbench_agents_rows": int(len(toolbench_texts)),
        "total_real_agents_rows_added": int(len(augmentation)),
        "augmented_train_rows": int(len(augmented_train)),
        "valid_rows": int(len(valid)),
        "test_rows": int(len(test)),
        "seed": args.seed,
        "evaluation_policy": "valid and test are copied unchanged from remediation_v1",
    }
    (out_dir / "external_agents_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
