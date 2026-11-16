"""Unified active-learning workflow entrypoint.

Subcommands:
  select    choose high-uncertainty rows from the active pool
  prefill   pre-label a worklist with the current model
  finalize  freeze a human-reviewed worklist as gold
  merge     append a reviewed gold set to the training split
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PYTHON = sys.executable


def _run(command: list[str]) -> None:
    subprocess.run(
        [PYTHON, "-X", "utf8", *command],
        cwd=ROOT,
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    select_parser = subparsers.add_parser("select")
    select_parser.add_argument("--out", required=True)
    select_parser.add_argument("--review-prefix", required=True)
    select_parser.add_argument("--agents-count", type=int, default=150)
    select_parser.add_argument("--if-count", type=int, default=75)
    select_parser.add_argument("--entropy-count", type=int, default=25)
    select_parser.add_argument("--exclude", default="")

    prefill_parser = subparsers.add_parser("prefill")
    prefill_parser.add_argument("--worklist", required=True)
    prefill_parser.add_argument("--out-csv", required=True)
    prefill_parser.add_argument("--out-xlsx", required=True)

    finalize_parser = subparsers.add_parser("finalize")
    finalize_parser.add_argument("--review", required=True)
    finalize_parser.add_argument("--out-dir", required=True)
    finalize_parser.add_argument("--version", required=True)

    merge_parser = subparsers.add_parser("merge")
    merge_parser.add_argument("--source-dir", required=True)
    merge_parser.add_argument("--gold", required=True)
    merge_parser.add_argument("--out-dir", required=True)

    args = parser.parse_args()

    if args.command == "select":
        command = [
            "ly/scripts/select_active_learning_samples.py",
            "--out",
            args.out,
            "--review-prefix",
            args.review_prefix,
            "--agents-count",
            str(args.agents_count),
            "--if-count",
            str(args.if_count),
            "--entropy-count",
            str(args.entropy_count),
        ]
        if args.exclude:
            command.extend(["--exclude", args.exclude])
        _run(command)
    elif args.command == "prefill":
        _run(
            [
                "ly/scripts/prefill_active_learning_worklist.py",
                "--worklist",
                args.worklist,
                "--out-csv",
                args.out_csv,
                "--out-xlsx",
                args.out_xlsx,
            ]
        )
    elif args.command == "finalize":
        _run(
            [
                "ly/scripts/finalize_active_learning_worklist.py",
                "--review",
                args.review,
                "--out-dir",
                args.out_dir,
                "--version",
                args.version,
            ]
        )
    elif args.command == "merge":
        _run(
            [
                "ly/scripts/merge_active_learning_gold.py",
                "--source-dir",
                args.source_dir,
                "--gold",
                args.gold,
                "--out-dir",
                args.out_dir,
            ]
        )


if __name__ == "__main__":
    main()
