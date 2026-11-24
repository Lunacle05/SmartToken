"""Regression for opt-in reasoning calibration & negative-only rule safeguards."""
import json
import pytest
from ly.src.task_decomposer.reasoning_policy import (
    load_calibration,suppress_plain_retrieval_reasoning
)
from ly.src.task_decomposer import research_backends as rb
from ly.scripts.audit_reasoning_release import report

def test_frozen_validation_support_and_nonblind_limits():
    cal = load_calibration()
    assert cal['candidate_threshold'] == 0.8
    r = report()
    assert r['validation']['current']['fp'] == 19
    assert r['validation']['candidate']['fp'] == 2
    assert r['validation']['current']['f1'] < r['validation']['candidate']['f1']
    assert r['existing_research_test_READ_ONLY']['candidate']['f1'] >            r['existing_research_test_READ_ONLY']['current']['f1']
    assert r['threshold_selected_using_research_test'] is False
    assert r['not_a_new_blind_test']

def test_negative_rule_never_promotes_a_positive():
    assert not suppress_plain_retrieval_reasoning('为什么价格上涨？', 0.4, 0.8)
    assert not suppress_plain_retrieval_reasoning('比较 A/B 并给出理由',0.85,0.8)
    assert suppress_plain_retrieval_reasoning('Who did I have a conversation with about destiny?',0.84,0.8)
    assert not suppress_plain_retrieval_reasoning('Who is responsible and why?',0.84,0.8)

def test_research_head_calibration_is_opt_in_and_auditable(monkeypatch):
    class FakeV5:
        model_sha256 = 'fake-v5'
        thresholds = {d:0.5 for d in rb.LABEL_COLS}
        def __init__(self): pass
    class FakeC:
        model_sha256 = 'fake-c'
        def __init__(self, **kwargs):
            self.thresholds = {d:0.5 for d in rb.LABEL_COLS}
            self.thresholds['reasoning'] = 0.45
        def predict_all_dimensions(self,text,context=''):
            return {d:(0.84 if d=='reasoning' else 0.03) for d in rb.LABEL_COLS}
    class FakeBest:
        model_sha256 = 'fake-best'
        def __init__(self, **kwargs):
            self.thresholds = {d:0.5 for d in rb.LABEL_COLS}
        def predict_all_dimensions(self,text,context=''):
            return {d:0.03 for d in rb.LABEL_COLS}
    monkeypatch.setattr(rb,'V5Classifier',FakeV5)
    monkeypatch.setattr(rb,'CandidateCClassifier',FakeC)
    monkeypatch.setattr(rb,'Best8Classifier',FakeBest)
    monkeypatch.delenv('SMARTTOKEN_REASONING_CALIBRATION',raising=False)
    monkeypatch.delenv('SMARTTOKEN_REASONING_GUARD',raising=False)
    baseline = rb.BestPerDimensionClassifier(accept_unverified_encoder=True)
    assert baseline.thresholds['reasoning'] == 0.45
    assert 'reasoning' in baseline.classify('Who did I have a conversation with about destiny?')['dimensions']
    monkeypatch.setenv('SMARTTOKEN_REASONING_CALIBRATION','v051')
    improved = rb.BestPerDimensionClassifier(accept_unverified_encoder=True)
    assert improved.thresholds['reasoning'] == 0.8
    assert 'reasoning' in improved.classify('Who did I have a conversation with about destiny?')['dimensions']
    assert improved.model_mapping()['reasoning']['threshold_policy'] == 'v051'
    monkeypatch.setenv('SMARTTOKEN_REASONING_GUARD','on')
    guarded = rb.BestPerDimensionClassifier(accept_unverified_encoder=True)
    assert 'reasoning' not in guarded.classify('Who did I have a conversation with about destiny?')['dimensions']
    assert guarded.model_mapping()['reasoning']['negative_precision_guard'] is True
    assert 'reasoning' in guarded.classify('比较三种供应方案并解释原因')['dimensions']
