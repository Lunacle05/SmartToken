"""Build a 600-sample Data B silver set.

This set is not human-reviewed gold. It is a deterministic silver set built
from unique reviewed Data A prompts, plus explicit split connectors. It is
intended to unblock single-person training and regression work quickly.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any, Dict, List, Sequence

import pandas as pd


CUE_PATTERN = re.compile(
    r"首先|然后|接着|其次|最后|再|同时|分别|另外|此外|并且|"
    r"第[一二三四五六七八九十\d]+步|first|second|third|fourth|then|next|"
    r"after that|finally|lastly|meanwhile|at the same time|also|additionally",
    re.IGNORECASE,
)

CHINESE_SPLIT_PROMPTS = [
    ("先解释机器学习的基本概念，然后给出两个实际应用例子。", ("然后",)),
    ("先用Python计算1到100的和，再用中文解释结果。", ("再",)),
    ("先总结这篇文章，然后翻译成英文。", ("然后",)),
    ("首先分析这组数据，然后画出趋势说明，最后给出两条建议。", ("然后", "最后")),
    ("先写一个SQL查询，然后解释每个字段的意义。", ("然后",)),
    ("先生成产品文案，然后翻译成日语。", ("然后",)),
    ("第一步调研用户需求，第二步设计问卷，第三步输出报告。", ("第二步", "第三步")),
    ("先解释算法原理，然后写Python实现，最后给出复杂度分析。", ("然后", "最后")),
    ("同时分析A方案和B方案，并分别给出优缺点。", ("同时",)),
    ("先梳理这段代码的逻辑，然后修复其中的错误。", ("然后",)),
    ("先列出五个选题，然后为每个选题写一句话介绍。", ("然后",)),
    ("先写一份项目计划，再给出风险清单。", ("再",)),
    ("首先比较两种模型，然后推荐一个，最后说明理由。", ("然后", "最后")),
    ("先解释这个公式，然后用具体数字举例。", ("然后",)),
    ("先生成一份菜单，然后计算总热量。", ("然后",)),
    ("先写英文邮件，再翻译成中文。", ("再",)),
    ("先分析市场，然后写三个推广策略。", ("然后",)),
    ("先设计数据库表结构，然后生成SQL。", ("然后",)),
    ("第一步清洗数据，第二步训练模型，第三步输出评估报告。", ("第二步", "第三步")),
    ("先解释概念，然后举一个反例，最后总结适用边界。", ("然后", "最后")),
]


def _sha_key(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()


def _clean_prompt(value: str) -> str:
    return " ".join(value.strip().split())


def _sample_source_prompts(frame: pd.DataFrame, needed: int) -> pd.DataFrame:
    mask = (
        frame["source_config"].isin(["personalized", "llmrouter_generic"])
        & frame["char_len_message"].between(15, 200)
        & (~frame["current_message"].fillna("").str.contains(CUE_PATTERN, na=False))
    )
    candidates = frame.loc[mask, ["sample_id", "source_config", "current_message"]].copy()
    candidates = candidates.drop_duplicates(subset=["current_message"])
    candidates["_hash"] = candidates["sample_id"].map(_sha_key)
    candidates = candidates.sort_values("_hash")
    if len(candidates) < needed:
        raise ValueError(f"not enough unique source prompts: {len(candidates)} < {needed}")
    return candidates.head(needed).drop(columns=["_hash"]).reset_index(drop=True)


def _direct_rows(source: pd.DataFrame, count: int, start: int) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for index in range(start, start + count):
        record = source.iloc[index]
        prompt = _clean_prompt(record["current_message"])
        rows.append(
            {
                "sample_id": f"DATAB600-D-{index + 1:04d}",
                "prompt": prompt,
                "should_split": 0,
                "expected_boundaries": "",
                "dependency_mode": "none",
                "global_constraints": "",
                "source_sample_ids": record["sample_id"],
                "label_source": "pooled_direct_silver",
                "family": "direct_normal",
            }
        )
    return rows


def _split_rows(
    source: pd.DataFrame,
    start: int,
    specs: Sequence[tuple[str, int, int, tuple[str, ...]]],
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    cursor = start
    sample_index = 1
    for family, count, task_count, connectors in specs:
        for _ in range(count):
            components = source.iloc[cursor : cursor + task_count]
            if len(components) != task_count:
                raise ValueError("not enough source prompts for split construction")
            prompts = [_clean_prompt(value) for value in components["current_message"]]
            prompt = prompts[0]
            for connector, task_prompt in zip(connectors, prompts[1:]):
                prompt += f"；{connector}{task_prompt}"
            rows.append(
                {
                    "sample_id": f"DATAB600-S-{sample_index:04d}",
                    "prompt": prompt,
                    "should_split": 1,
                    "expected_boundaries": "|".join(connectors),
                    "dependency_mode": "parallel" if "同时" in connectors else "sequential",
                    "global_constraints": "用中文回答" if sample_index % 5 == 0 else "",
                    "source_sample_ids": "|".join(components["sample_id"]),
                    "label_source": "pooled_composition_silver",
                    "family": family,
                }
            )
            cursor += task_count
            sample_index += 1
    return rows


def _chinese_split_rows() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for index, (prompt, boundaries) in enumerate(CHINESE_SPLIT_PROMPTS, start=1):
        rows.append(
            {
                "sample_id": f"DATAB600-CS-{index:04d}",
                "prompt": prompt,
                "should_split": 1,
                "expected_boundaries": "|".join(boundaries),
                "dependency_mode": "parallel" if "同时" in boundaries else "sequential",
                "global_constraints": "用中文回答" if index % 2 == 0 else "",
                "source_sample_ids": "",
                "label_source": "chinese_split_silver",
                "family": "split_chinese",
            }
        )
    return rows


def _assign_split(rows: List[Dict[str, Any]], seed: int) -> None:
    direct_indices = [index for index, row in enumerate(rows) if row["should_split"] == 0]
    split_indices = [index for index, row in enumerate(rows) if row["should_split"] == 1]
    rng = random.Random(seed)
    rng.shuffle(direct_indices)
    rng.shuffle(split_indices)

    def assign(indices: List[int]) -> None:
        train_end = int(len(indices) * 0.70)
        valid_end = train_end + int(len(indices) * 0.15)
        for position, index in enumerate(indices):
            if position < train_end:
                rows[index]["split"] = "train"
            elif position < valid_end:
                rows[index]["split"] = "valid"
            else:
                rows[index]["split"] = "test"

    assign(direct_indices)
    assign(split_indices)


def _stats(frame: pd.DataFrame, candidates: pd.DataFrame) -> Dict[str, Any]:
    return {
        "total_rows": int(len(frame)),
        "direct_rows": int((frame["should_split"] == 0).sum()),
        "split_rows": int((frame["should_split"] == 1).sum()),
        "chinese_split_rows": int((frame["family"] == "split_chinese").sum()),
        "candidate_rows": int(len(candidates)),
        "positive_boundary_rows": int(candidates["is_boundary"].sum()),
        "negative_boundary_rows": int((candidates["is_boundary"] == 0).sum()),
        "split_distribution": {
            name: int((frame["split"] == name).sum()) for name in ("train", "valid", "test")
        },
        "should_split_distribution": {
            name: {
                split_name: int(
                    ((frame["split"] == split_name) & (frame["should_split"] == value)).sum()
                )
                for split_name in ("train", "valid", "test")
            }
            for name, value in (("direct", 0), ("split", 1))
        },
        "duplicate_prompts": int(frame["prompt"].duplicated().sum()),
        "cross_split_prompt_overlap": int(
            len(
                set(frame.loc[frame["split"] == "train", "prompt"])
                & set(frame.loc[frame["split"] == "test", "prompt"])
            )
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pooled", default="ly/data/annotations/dataA_pooled.parquet")
    parser.add_argument("--out-csv", default="ly/data/annotations/dataB_600.csv")
    parser.add_argument("--out-parquet", default="ly/data/annotations/dataB_600.parquet")
    parser.add_argument("--candidates-csv", default="ly/data/annotations/dataB_candidates_600.csv")
    parser.add_argument("--candidates-parquet", default="ly/data/annotations/dataB_candidates_600.parquet")
    parser.add_argument("--stats", default="ly/data/annotations/dataB_600_stats.json")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    frame = pd.read_parquet(args.pooled)
    source = _sample_source_prompts(frame, needed=1100)

    rows: List[Dict[str, Any]] = []
    rows.extend(_direct_rows(source, count=300, start=0))
    rows.extend(
        _split_rows(
            source,
            start=300,
            specs=[
                ("split_2_sequential", 110, 2, ("然后",)),
                ("split_2_parallel", 30, 2, ("同时",)),
                ("split_3_sequential", 90, 3, ("然后", "最后")),
                ("split_4_sequential", 50, 4, ("然后", "接着", "最后")),
            ],
        )
    )
    rows.extend(_chinese_split_rows())
    _assign_split(rows, args.seed)

    output = pd.DataFrame(rows)
    output = output.sort_values("sample_id").reset_index(drop=True)

    candidate_rows: List[Dict[str, Any]] = []
    for row in output.to_dict("records"):
        expected = set(filter(None, row["expected_boundaries"].split("|")))
        for match in CUE_PATTERN.finditer(row["prompt"]):
            cue = match.group(0)
            start = max(0, match.start() - 40)
            end = min(len(row["prompt"]), match.end() + 40)
            candidate_rows.append(
                {
                    "candidate_id": f"{row['sample_id']}::{match.start()}",
                    "sample_id": row["sample_id"],
                    "prompt": row["prompt"],
                    "cue": cue,
                    "cue_start": int(match.start()),
                    "cue_end": int(match.end()),
                    "left_context": row["prompt"][start : match.start()],
                    "right_context": row["prompt"][match.end() : end],
                    "candidate_text": row["prompt"][start:end],
                    "is_boundary": int(row["should_split"] == 1 and cue in expected),
                    "should_split": row["should_split"],
                    "split": row["split"],
                }
            )

    candidates = pd.DataFrame(candidate_rows)

    for path in (args.out_csv, args.out_parquet, args.candidates_csv, args.candidates_parquet):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(args.out_csv, index=False, encoding="utf-8-sig")
    output.to_parquet(args.out_parquet, index=False)
    candidates.to_csv(args.candidates_csv, index=False, encoding="utf-8-sig")
    candidates.to_parquet(args.candidates_parquet, index=False)

    report = _stats(output, candidates)
    Path(args.stats).parent.mkdir(parents=True, exist_ok=True)
    Path(args.stats).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
