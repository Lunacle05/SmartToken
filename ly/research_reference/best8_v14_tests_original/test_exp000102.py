"""Read-only safety and statistics regression tests for the V14 experiment package."""
from __future__ import annotations
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/"src"))
from ly_exp_common import (
    LABELS,fixed_group_folds,paired_group_bootstrap,threshold_for_inner,
    metrics_per_label,load_verified,
)

def test_label_order_exactly_matches_frozen_protocol():
    c=json.loads((BASE/"frozen_experiment_protocol.json").read_text(encoding="utf-8"))
    assert c["label_order"]==list(LABELS)
    assert c["validation"]["outer"]["n_splits"]==5
    assert c["validation"]["inner"]["n_splits"]==3
    assert c["data"]["historical_holdout_can_select_models"] is False

def test_fixed_groupcv_no_leak_and_exact_coverage():
    groups=np.repeat(np.arange(15),np.arange(1,16))
    folds=fixed_group_folds(groups,5)
    seen=[]
    for tr,te in folds:
        assert not(set(groups[tr])&set(groups[te]))
        seen.extend(te.tolist())
    assert sorted(seen)==list(range(len(groups)))

def test_low_support_multimodal_uses_fixed_050():
    y=np.array([1]*25+[0]*90,dtype=int)
    p=np.linspace(.01,.99,len(y))
    t,reason=threshold_for_inner("multimodal",y,p)
    assert t==0.5 and reason=="FIXED_LOW_SUPPORT"

def test_no_calibration_for_too_few_positive_examples():
    y=np.array([0]*50+[1]*3,dtype=int)
    p=np.linspace(.01,.99,len(y))
    t,reason=threshold_for_inner("agents",y,p)
    assert t==0.5 and reason=="FIXED_LOW_SUPPORT"

def test_threshold_deterministic_and_bounded():
    y=np.array([1,1,0,0,1,0]*7)
    p=np.array([.65,.4,.2,.9,.8,.1]*7)
    result1=threshold_for_inner("reasoning",y,p)
    result2=threshold_for_inner("reasoning",y,p)
    assert result1==result2
    assert .2<=result1[0]<=.8

def test_paired_bootstrap_detects_large_known_improvement():
    y=np.array([1,0]*60)
    a=np.zeros(len(y),dtype=int)
    b=y.copy()
    group=np.repeat(np.arange(30),4)
    ci=paired_group_bootstrap(y,a,b,group,repeats=200)
    assert ci["diff_f1"]>0.95
    assert ci["ci95"][0]>0.90

def test_metrics_classification_counts():
    y=np.array([1,0,1,0,1,0])
    pred=np.array([1,1,0,0,1,0])
    m=metrics_per_label(y,pred,pred.astype(float))
    assert (m["tp"],m["fp"],m["fn"],m["tn"])==(2,1,1,2)
    assert abs(m["f1"]-2/3)<1e-12

def test_exp00_has_fail_closed_production_gate():
    p=BASE/"results"/"reports"/"exp00_tokenizer_parity_audit.json"
    assert p.exists()
    report=json.loads(p.read_text(encoding="utf-8"))
    assert report["original_tokenizer_matches_v5_and_manifest"] is True
    assert report["original_weights_match_v5_and_manifest"] is True
    assert report["production_head_mixing_allowed"] is False
    assert report["fast_token_id_parity_status"] in ("PASS","FAIL","BLOCKED","ERROR")

def test_registry_never_auto_overwrites_production_if_exists():
    p=BASE/"results"/"reports"/"exp0102_champion_registry.json"
    if not p.exists():
        pytest.skip("Registry not yet finalized")
    reg=json.loads(p.read_text(encoding="utf-8"))
    assert reg["production_active"]["status"]=="PROTECTED_KEEP_NO_AUTOMATIC_REPLACEMENT"
    assert not reg["production_active"]["in_current_oof_comparison"]
    assert reg["release_eligibility"].startswith("BLOCKED")
    assert all(not h["v5_production_override_allowed"] for h in reg["research_champions"].values())

def test_oof_coverage_when_all_five_folds_exist():
    folder=BASE/"results"/"folds"
    paths=[folder/f"fold_{k:02d}.npz" for k in range(5)]
    if not all(p.exists() for p in paths):
        pytest.skip("OOF experiment still running")
    idx=np.concatenate([np.load(p,allow_pickle=False)["eval_index_dev"] for p in paths])
    assert len(idx)==3037 and len(np.unique(idx))==3037
    assert int(idx.min())==0 and int(idx.max())==3036
    for p in paths:
        arrays=np.load(p,allow_pickle=False)
        assert arrays["y"].shape[1]==8
        assert arrays["p_selected"].shape==arrays["y"].shape
        assert (arrays["t_selected"]>=0.2).all()
        assert (arrays["t_selected"]<=0.8).all()

def test_research_head_bank_when_fitted():
    m=BASE/"results"/"models"/"research_head_bank_RESEARCH_ONLY.joblib"
    if not m.exists():
        pytest.skip("Research model not yet fit")
    import joblib
    bundle=joblib.load(m)
    assert len(bundle["heads"])==8
    assert bundle["production_ready"] is False
    assert bundle["historical_test_used_for_fit"] is False
    assert bundle["training_rows"]==3037


def test_final_head_bank_matches_registry_and_does_not_use_historical_test():
    model=BASE/"results/models/research_head_bank_RESEARCH_ONLY.joblib"
    registry_path=BASE/"results/reports/exp0102_champion_registry.json"
    import joblib
    import hashlib
    b=joblib.load(model)
    reg=json.loads(registry_path.read_text(encoding="utf-8"))
    h=hashlib.sha256(model.read_bytes()).hexdigest()
    assert h==reg["research_head_bank_sha256"]
    assert b["frozen_encoder_training_exposure_unknown"] is True
    assert b["historical_test_used_for_fit"] is False
    assert not b["production_ready"]
    for name,head in b["heads"].items():
        r=reg["research_champions"][name]
        assert head["family"]==r["family"]
        assert abs(head["threshold"]-r["final_fit_threshold"])<1e-9

def test_oof_is_head_only_and_not_mistaken_for_full_encoder_cv():
    reg=json.loads((BASE/"results/reports/exp0102_champion_registry.json").read_text())
    assert reg["frozen_encoder_label_exposure_unknown"] is True
    assert reg["oof_scope"]=="HEAD_ONLY_OOF_WITH_FROZEN_SHARED_ENCODER"
    assert not reg["selection_policy"]["historical_research_holdout_used_for_selection"]

def test_bundle_predict_smoke_on_aligned_cached_embeddings_if_root_available():
    import os
    root=os.environ.get("LY_V12_ROOT")
    if not root:
        pytest.skip("Set LY_V12_ROOT for aligned V12 encoder/labels smoke test")
    d=load_verified(Path(root))
    import joblib
    from fit_research_heads import predict_from_embedding
    b=joblib.load(BASE/"results/models/research_head_bank_RESEARCH_ONLY.joblib")
    p1,pred1=predict_from_embedding(b,d.texts[:7],d.E[:7])
    p2,pred2=predict_from_embedding(b,d.texts[:7],d.E[:7])
    assert p1.shape==(7,8) and pred1.shape==(7,8)
    assert np.allclose(p1,p2,atol=0,rtol=0)
    assert np.array_equal(pred1,pred2)
    assert np.isfinite(p1).all() and np.isin(pred1,[0,1]).all()
