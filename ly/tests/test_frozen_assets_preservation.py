"""Focused immutable model and evaluation correctness tests.

No E5 download, no training and no synthetic score masquerading as real predictions.
"""
from __future__ import annotations
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from ly.scripts.verify_frozen_assets import inspect
from ly.scripts.evaluate_frozen_backends import _f1_counts, evaluate_predictions
from ly.src.task_decomposer.research_backends import HYBRID_H1_SOURCE


def test_all_five_frozen_artifacts_have_original_bytes():
    status=inspect(ROOT)
    assert len(status)==5 and all(x['hash_match'] for x in status.values())


def test_fixed_hybrid_mapping_has_all_and_only_eight_dimensions():
    assert set(HYBRID_H1_SOURCE)=={'coding','math','reasoning','knowledge','multimodal','multilingual','agents','instruction_following'}
    assert {k for k,v in HYBRID_H1_SOURCE.items() if v=='candidate_c'}=={'coding','reasoning'}


def test_positive_f1_is_not_accuracy():
    m=_f1_counts([1,1,0,0],[1,0,1,0])
    assert (m['tp'],m['fp'],m['fn'],m['tn'])==(1,1,1,1)
    assert m['precision']==0.5 and m['recall']==0.5 and m['f1']==0.5


def test_metric_evaluator_rejects_non_matching_gold():
    import pytest
    pred={'sample_id':'A','source':'s', **{f'pred_{d}':0 for d in HYBRID_H1_SOURCE}}
    with pytest.raises(ValueError,match='match exactly'):
        evaluate_predictions([pred],{'B':{d:0 for d in HYBRID_H1_SOURCE}})
