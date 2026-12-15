"""Opt-in precision guard for the reasoning label; never boosts weak ML scores.

Strong causal/comparison/conditional intent is exempt from suppression.
The narrow simple-retrieval negative guard exists only for diagnostics and must
be ablated on existing evidence before activation. There is no forced reasoning
classification merely because text contains "analysis" or "recommend".
"""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CALIBRATION_PATH = PROJECT_ROOT / "machine_learning/configs/reasoning_calibration_v051.json"

# A single cue is never enough to force a positive. These protect true reasoning
# requests from a high-precision negative guard.
_STRONG_REASONING = re.compile(
    r"为什么|因果|解释.{0,10}原因|比较.{0,45}(?:理由|依据|权衡|优缺点)|"
    r"权衡|推断|论证|反事实|假设.{0,50}(?:会怎样|结果)|"
    r"\b(?:why|because|trade[ -]?offs?|causal|infer|inference|reasoned? comparison)\b",
    re.I
)
# Anchored to an uncomplicated recollection request. Not a generic "what" or
# "recommend" keyword rule, and do not inspect training/test sample IDs.
_PLAIN_RETRIEVAL = re.compile(
    r"^(?:who (?:did|was|is|were)|when (?:did|was|is)|where (?:did|was|is)|"
    r"what year|what kind of|can you remind me (?:who|when|where)|"
    r"谁(?:是|曾)|什么时间|哪一年|在哪里|何时|哪个年份)",
    re.I
)


def load_calibration(path: str | Path = CALIBRATION_PATH) -> dict:
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    if cfg.get("schema") != "smarttoken.reasoning_calibration.v1":
        raise ValueError("unrecognized reasoning calibration")
    if cfg.get("head_backend") != "candidate_c" or cfg.get("label") != "reasoning":
        raise ValueError("unexpected reasoning calibration head")
    for file_key, hash_key in (("validation_predictions", "validation_predictions_sha256"),
                               ("validation_labels", "validation_labels_sha256")):
        path = (PROJECT_ROOT / cfg[file_key]).resolve()
        if not path.is_relative_to((PROJECT_ROOT / "machine_learning").resolve()):
            raise ValueError("calibration sources must stay within LY")
        if hashlib.sha256(path.read_bytes()).hexdigest() != cfg[hash_key]:
            raise ValueError("reasoning calibration input changed")
    old = float(cfg["original_threshold"])
    new = float(cfg["candidate_threshold"])
    if not (0 < old < new < 1):
        raise ValueError("unsupported or unsafe reasoning threshold range")
    return cfg


def suppress_plain_retrieval_reasoning(text: str, raw_score: float,
                                       decision_threshold: float) -> bool:
    """May veto an ML positive, never infer a positive from a keyword."""
    if raw_score < decision_threshold or raw_score >= 0.9:
        return False
    cleaned = re.sub(r"^\s*(?:question|task)\s*:\s*", "", text.strip(), flags=re.I)
    if _STRONG_REASONING.search(cleaned):
        return False
    # Multiple explicit requests are not a plain single-fact lookup.
    if re.search(r"(?:然后|并且|最后|同时|\\b(?:and then|after that|finally)\\b)", cleaned, re.I):
        return False
    return bool(_PLAIN_RETRIEVAL.search(cleaned))
