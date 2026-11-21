"""Eight-head selection acceptance without attempting to load 470MB E5 weight."""
from __future__ import annotations

import json
import math
from pathlib import Path
from types import SimpleNamespace
import pytest

from ly.src.task_decomposer.head_selector import (
    PROJECT_ROOT, SELECTION_MANIFEST_PATH, load_frozen_selection,
    select_from_validation,
)
from ly.src.task_decomposer import research_backends as backends

LABELS = set(backends.LABEL_COLS)


def test_selection_is_derived_from_all_four_models_not_hardcoded_v5():
    manifest = load_frozen_selection()
    metrics = json.loads((PROJECT_ROOT / manifest["selection_data"]).read_text(encoding="utf-8"))
    actual = select_from_validation(metrics, manifest["tie_break_preference"])
    assert actual == manifest["selected_backend_by_dimension"]
    assert set(actual) == LABELS
    assert set(metrics["models"]) >= {"v5", "candidate_c", "best8", "hybrid_h1"}
    assert actual["coding"] == "best8"
    assert actual["math"] == "candidate_c"
    assert actual["knowledge"] == "best8"
    assert actual["instruction_following"] == "best8"
    assert "v5" not in actual.values()
    assert not manifest["selection_is_independent_generalization_proof"]


def test_selector_rejects_missing_dimension_or_wrong_source_hash(tmp_path):
    data = json.loads(SELECTION_MANIFEST_PATH.read_text(encoding="utf-8"))
    del data["selected_backend_by_dimension"]["math"]
    manifest = tmp_path / "bad.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="exactly the eight"):
        load_frozen_selection(manifest)
    data["selected_backend_by_dimension"]["math"] = "candidate_c"
    data["selection_data_sha256"] = "0" * 64
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="source changed"):
        load_frozen_selection(manifest)


def test_best_per_dimension_retains_unverified_research_safeguard():
    with pytest.raises(PermissionError, match="acknowledge-research"):
        backends.BestPerDimensionClassifier()


class FakeBackend:
    def __init__(self, source, probabilities):
        self.source = source
        self.thresholds = {d: 0.5 for d in backends.LABEL_COLS}
        self.model_sha256 = "fake_sha_" + source
        self._probabilities = probabilities

    def predict_all_dimensions(self, text, context=""):
        return dict(self._probabilities)


def test_eight_independent_heads_use_selected_backend_thresholds(monkeypatch):
    from ly.src.task_decomposer import research_backends as rb

    source_c = {d: 0.3 for d in rb.LABEL_COLS}
    source_b = {d: 0.8 for d in rb.LABEL_COLS}
    fake_c = FakeBackend("candidate_c", source_c)
    fake_b = FakeBackend("best8", source_b)
    fake_c.thresholds["math"] = 0.2
    fake_b.thresholds["instruction_following"] = 0.9
    created = []
    class FakeV5:
        model_sha256 = "fake_v5_sha"
        thresholds = {d: 0.5 for d in rb.LABEL_COLS}
        def __init__(self):
            created.append("v5")
    monkeypatch.setattr(rb, "V5Classifier", FakeV5)
    monkeypatch.setattr(rb, "CandidateCClassifier", lambda **kw: fake_c)
    monkeypatch.setattr(rb, "Best8Classifier", lambda **kw: fake_b)
    obj = rb.BestPerDimensionClassifier(accept_unverified_encoder=True)
    assert created == ["v5"]  # shared encoder loaded once, not twice
    scores = obj.predict_all_dimensions("你好")
    mapping = obj.model_mapping()
    assert scores["coding"] == 0.8  # Best8
    assert scores["knowledge"] == 0.8
    assert scores["math"] == 0.3  # Candidate C
    assert scores["agents"] == 0.3
    assert mapping["coding"]["selected_backend"] == "best8"
    assert mapping["math"]["selected_backend"] == "candidate_c"
    assert obj.thresholds["math"] == 0.2
    assert obj.thresholds["instruction_following"] == 0.9
    result = obj.classify("我要吃三种口味的冰淇淋")
    assert "math" in result["dimensions"]
    assert "coding" in result["dimensions"]
    assert "instruction_following" not in result["dimensions"]
    assert set(result["dimension_confidence"]) == set(result["dimensions"])


def test_frozen_research_test_report_uses_validation_selected_head_mapping():
    from ly.scripts.report_best_per_dimension import report
    result = report()
    assert set(result["research_test_by_dimension"]) == LABELS
    assert result["research_test_selected_macro_f1"] > 0.77
    assert result["research_test_selected_exact_match"] >= 0.2
    assert result["independent_new_blind_test"] is False
    assert result["runtime_best8_tokenizer_parity_verified"] is False
