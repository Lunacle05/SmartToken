"""Offline frozen-model file integrity check. Never adjusts thresholds or loads encoders."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPECT = {
    "official_v5": ("ly/models/v5/model_bundle.joblib", "e044c01f98a796ea6a1c0fee3f0ddfdacc57ebd336b4d90b8526a143129b23e7"),
    "candidate_c": ("ly/experiments/shadow_candidates_v3/candidate_c_selective_ab.joblib", "ad75434baac6922657bbf58f3c0a495e88d2b7e1042dc79e6d26faee675d4733"),
    "candidate_b_vectorizer": ("ly/experiments/shadow_candidates_v3/candidate_b_e5_char_tfidf.joblib", "72cb3104ecc16d1c51fe7838469d2eefd97fdcf004eeb66eb4ec5af0ce57ec8c"),
    "best8_v14_headbank": ("ly/experiments/best8_v14_v5/research_head_bank_RESEARCH_ONLY.joblib", "fd6fd5fb5299a1e2610747512cc8846dba09da7d74239501fddc4260dd69f7cf"),
    "best8_v5_bundle": ("ly/experiments/best8_v14_v5/v5_model_bundle.joblib", "e044c01f98a796ea6a1c0fee3f0ddfdacc57ebd336b4d90b8526a143129b23e7"),
}

def inspect(root=ROOT):
    result = {}
    for name, (relative, expected) in EXPECT.items():
        path = Path(root) / relative
        h = hashlib.sha256()
        if path.is_file():
            with path.open("rb") as fp:
                for part in iter(lambda: fp.read(1024 * 1024), b""):
                    h.update(part)
            actual = h.hexdigest()
        else:
            actual = None
        result[name] = {"path": relative, "present": actual is not None, "sha256": actual,
                        "expected_sha256": expected, "hash_match": actual == expected}
    return result

if __name__ == "__main__":
    r = inspect()
    print(json.dumps(r, ensure_ascii=False, indent=2))
    raise SystemExit(0 if all(item["hash_match"] for item in r.values()) else 2)
