"""Frozen, auditable eight-head selector over the four existing model backends.

Selection is done **once per label** from historical validation F1; not per
prompt using incomparable classifier confidence scales. No model retraining.
Research-only selection: Best8 tokenizer parity has not been independently
verified, and the v0.5.1 labels are AI-assisted.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

from .schema import DIMENSIONS

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SELECTION_MANIFEST_PATH = PROJECT_ROOT / "machine_learning/configs/best_per_dimension_selection_v1.json"
ALLOWED_BACKENDS = frozenset(("v5", "candidate_c", "best8", "hybrid_h1"))


def select_from_validation(metrics: dict[str, Any],
                           tie_break: list[str]) -> dict[str, str]:
    if set(tie_break) != ALLOWED_BACKENDS or len(tie_break) != 4:
        raise ValueError("tie-break must contain exactly the four registered classifier backends")
    models = metrics.get("models")
    if not isinstance(models, dict) or not ALLOWED_BACKENDS.issubset(models):
        raise ValueError("four-model validation metrics are missing")
    chosen: dict[str, str] = {}
    for dimension in DIMENSIONS:
        scores: dict[str, float] = {}
        for backend in tie_break:
            try:
                row = models[backend]["dimensions"][dimension]
                f1 = float(row["f1"])
                support = int(row["positive_support"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"missing metrics for {backend}/{dimension}") from exc
            if not math.isfinite(f1) or not 0 <= f1 <= 1 or support < 1:
                raise ValueError(f"invalid or no-positive-support metrics for {backend}/{dimension}")
            scores[backend] = f1
        # Python max is stable; tie_break deterministically settles exact ties.
        chosen[dimension] = max(tie_break, key=lambda key: scores[key])
    return chosen


def load_frozen_selection(path: str | Path = SELECTION_MANIFEST_PATH) -> dict[str, Any]:
    path = Path(path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("schema") != "smarttoken.eight_head_selection.v1":
        raise ValueError("unexpected head selection schema")
    selected = manifest.get("selected_backend_by_dimension")
    if not isinstance(selected, dict) or set(selected) != set(DIMENSIONS):
        raise ValueError("selection must contain exactly the eight frozen dimensions")
    if any(source not in ALLOWED_BACKENDS for source in selected.values()):
        raise ValueError("selection contains an unknown backend")
    metric_rel = manifest.get("selection_data")
    if isinstance(metric_rel, str) and metric_rel.startswith("ly/"):
        metric_rel = "machine_learning/" + metric_rel[3:]
    if not isinstance(metric_rel, str) or not metric_rel.startswith("machine_learning/"):
        raise ValueError("metric path is not an allowed repository-relative LY path")
    metric_path = (PROJECT_ROOT / metric_rel).resolve()
    if not metric_path.is_relative_to((PROJECT_ROOT / "machine_learning").resolve()):
        raise ValueError("metric file must remain inside LY")
    metrics_bytes = metric_path.read_bytes()
    actual_hash = hashlib.sha256(metrics_bytes).hexdigest()
    if actual_hash != manifest.get("selection_data_sha256"):
        raise ValueError("frozen selector verification failed: validation source changed")
    metrics = json.loads(metrics_bytes)
    expected = select_from_validation(metrics, manifest["tie_break_preference"])
    if selected != expected:
        raise ValueError("selection manifest deviates from frozen four-backend validation rankings")
    return manifest
