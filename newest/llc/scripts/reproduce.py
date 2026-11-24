#!/usr/bin/env python3
"""Run one explicit reproduction step; --help/--dry-run need only the stdlib.

No implicit training chain, downloads, or LLM requests. Paths are anchored to
this llc directory. Existing training/evaluation commands retain their refusal
to overwrite artifacts and evidence; the driver never clears output folders.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
STEPS = ("restore-data", "train-ml", "train-coverage", "evaluate-ml", "prepare-dl",
         "train-dl", "evaluate-dl", "calibrate", "verify")
OFFLINE_ENV = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}


def resolved_path(value):
    path = Path(value).expanduser()
    return (path if path.is_absolute() else ROOT / path).resolve()


def build_command(args):
    output = resolved_path(args.output_root)
    data = resolved_path(args.data_dir) if args.data_dir is not None else output / "data"
    encoder = resolved_path(args.encoder_path)
    variant = "labels" if args.labels else "no-labels"
    # Resolving a virtualenv symlink selects the base interpreter and loses its packages.
    python = sys.executable
    reviewed = ROOT / "data/ml/reviewed_train_validation.jsonl"
    dataset = ROOT / "data/ml/v051_320"
    base = ROOT / "artifacts/planner"
    if args.step == "restore-data":
        command = [python, ROOT / "scripts/restore_training_data.py", "--output-dir", data]
    elif args.step == "train-ml":
        command = [python, "-m", "ml.hybrid.cli", "train", "--data", reviewed,
                   "--encoder-path", encoder, "--outdir", output / "planner-seed"]
    elif args.step == "train-coverage":
        command = [python, "-m", "ml.hybrid.cli", "train-coverage", "--base-artifact", base,
                   "--dataset-dir", dataset, "--reviewed-data", reviewed, "--encoder-path", encoder,
                   "--outdir", output / "planner-coverage", "--acknowledge-ai-research",
                   "--threshold-policy", "equivalent-midpoint"]
    elif args.step == "evaluate-ml":
        command = [python, "-m", "ml.hybrid.cli", "compare-coverage", "--base-artifact", base,
                   "--candidate-artifact", ROOT / "artifacts/planner-coverage-midpoint",
                   "--dataset-dir", dataset, "--reviewed-data", reviewed, "--encoder-path", encoder,
                   "--output", output / "ml-validation.json"]
    elif args.step in {"prepare-dl", "train-dl", "evaluate-dl"}:
        command = [python, "-m", "dl.train_v3", "--data-dir", data,
                   "--cache-dir", output / "features", "--output-dir", output / variant,
                   "--encoder-path", encoder, "--device", args.device]
        if not args.labels:
            command.append("--no-label-features")
        if args.step == "prepare-dl":
            command.append("--prepare-only")
        elif args.step == "evaluate-dl":
            command += ["--evaluate-only", "--batch-size", "1024"]
        else:
            command += ["--epochs", "20", "--patience", "4", "--lr", "0.001",
                        "--hidden-dim", "128", "--raw-loss-weight", "0.2",
                        "--seed", "42", "--batch-size", "1024"]
    elif args.step == "calibrate":
        command = [python, "-m", "syh.calibrate_forecasts", "--records", data / "records.parquet",
                   "--llc-root", ROOT, "--predictor-dir", ROOT / "artifacts/token_predictor/no-labels",
                   "--encoder-path", encoder, "--output", output / "calibration/empirical.json",
                   "--report", output / "calibration/report.json"]
    elif args.step == "verify":
        command = [python, ROOT / "scripts/verify.py"]
    else:
        raise ValueError("Unknown reproduction step")
    return [str(item) for item in command]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=STEPS, help="execute only this step; prerequisites must already exist")
    parser.add_argument("--output-root", type=Path, default=Path("outputs/reproduction"))
    parser.add_argument("--encoder-path", type=Path, default=Path("artifacts/encoder"),
                        help="local frozen encoder; no downloads")
    parser.add_argument("--data-dir", type=Path,
                        help="DL restored-data directory (default: OUTPUT_ROOT/data); also restore-data target")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu",
                        help="DL execution device; calibration retains its current CPU implementation")
    parser.add_argument("--labels", action="store_true", help="select labels DL variant; default is no-labels")
    parser.add_argument("--dry-run", action="store_true", help="print exact argv/cwd/offline environment without running or writing")
    args = parser.parse_args(argv)
    if args.labels and args.step not in {"prepare-dl", "train-dl", "evaluate-dl"}:
        parser.error("--labels applies only to prepare-dl, train-dl, and evaluate-dl")
    command = build_command(args)
    print(json.dumps({"step": args.step, "cwd": str(ROOT), "argv": command,
                      "environment": OFFLINE_ENV}, ensure_ascii=False, indent=2), flush=True)
    if args.dry_run:
        return 0
    environment = dict(os.environ)
    environment.update(OFFLINE_ENV)
    return subprocess.run(command, cwd=ROOT, env=environment, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
