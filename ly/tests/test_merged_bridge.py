"""Focused merged-repository acceptance. No fabricated production inference."""
from __future__ import annotations

import json
from pathlib import Path
import pytest

from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.validator import validate_plan_for_request
from ly.src.task_decomposer.adapter import AdapterError
from ly.src.task_decomposer.research_backends import (
    BEST8_V14_LABELS, BEST8_V5_LABELS, HYBRID_H1_SOURCE, LABEL_COLS
)
from ly.integration.bridge import PlannerBridge, artifact_status, ConfigurationBlocked
from ly.integration.service_factory import create_service


class FixedTestClassifier:
    """Explicit deterministic fixture, NOT a claimed model prediction."""
    def classify(self, text, context=''):
        return {'dimensions':['knowledge'], 'dimension_confidence':{'knowledge':0.9}}


def request(text, allow_split=True, max_subtasks=4):
    return dict(schema_version='1.0',request_id='merged-acceptance',original_prompt=text,
                constraints=dict(budget_usd=1.0,quality_priority='balanced',
                                 max_subtasks=max_subtasks,allow_split=allow_split),
                generation=dict(temperature=0.2,max_output_tokens=256))


def test_parallel_objects_real_decomposer():
    d=TaskDecomposer(FixedTestClassifier(), enable_explicit_parallel_objects=True)
    req=request('同时总结A文档和B文档，分别输出三个要点。')
    plan=d.analyze(req)
    validate_plan_for_request(plan,req)
    assert [t['instruction'] for t in plan['subtasks']] == ['总结A文档，输出三个要点','总结B文档，输出三个要点']
    assert all(t['depends_on']==[] for t in plan['subtasks'])
    assert d.last_plan_strategy == 'explicit_parallel_objects'


def test_compare_relationship_is_not_broken_into_fake_parallel_items():
    d=TaskDecomposer(FixedTestClassifier(), enable_explicit_parallel_objects=True)
    req=request('同时比较A方案和B方案，分别列出优缺点。')
    plan=d.analyze(req)
    assert d.last_plan_strategy != 'explicit_parallel_objects'


def test_mixed_explicit_fork_join_and_refs():
    d=TaskDecomposer(FixedTestClassifier(),enable_explicit_mixed=True)
    req=request('先识别收据，然后同时翻译内容和计算税额，最后汇总成中文表格。')
    plan=d.analyze(req)
    validate_plan_for_request(plan,req)
    tasks=plan['subtasks']
    assert [t['depends_on'] for t in tasks]==[[],['T1'],['T1'],['T2','T3']]
    assert tasks[-1]['input_refs']==['original_prompt','T2.output','T3.output']
    assert d.last_plan_strategy == 'explicit_mixed_fork_join'


def test_planner_defaults_enable_tested_explicit_grammar():
    d=TaskDecomposer(FixedTestClassifier())
    assert d.enable_explicit_mixed is True and d.enable_explicit_parallel_objects is True
    p=d.analyze(request('同时总结A文档和B文档，分别输出三个要点。'))
    assert len(p['subtasks']) == 2 and not any(t['depends_on'] for t in p['subtasks'])


def test_llc_returns_real_ly_plan_schema():
    bridge=PlannerBridge(classifier=FixedTestClassifier())
    result=bridge.llc_plans(dict(prompt_id='P0001',original_prompt='解释微积分。'))
    assert result['schema_version']=='1.0'
    assert result['plans'][0]['subtasks'][0]['dimensions']==['knowledge']


def test_all_zero_is_general_direct_and_does_not_become_if():
    class AllZero:
        def classify(self, text, context=''):
            return {'dimensions': [], 'dimension_confidence': {}}
    bridge=PlannerBridge(classifier=AllZero())
    response=bridge.llc_plans(dict(prompt_id='P0002',original_prompt='请回答问题。'))
    assert response['plans'][0]['subtasks'][0]['dimensions']==[]
    assert response['canonical_task_plan']['direct_task']['dimensions']==[]


def test_model_mapping_frozen_without_loading_model_weights():
    assert BEST8_V14_LABELS | BEST8_V5_LABELS==set(LABEL_COLS)
    assert not(BEST8_V14_LABELS & BEST8_V5_LABELS)
    assert {d for d,v in HYBRID_H1_SOURCE.items() if v=='candidate_c'}=={'coding','reasoning'}
    statuses=artifact_status()
    assert statuses['v5_official']['hash_verified']
    assert statuses['best8_v14_headbank']['hash_verified']
    assert statuses['candidate_c']['present']
    assert statuses['candidate_c']['hash_verified']
    assert statuses['candidate_c_feature_partner']['hash_verified']


def test_missing_provider_callbacks_must_not_be_faked(monkeypatch):
    for n in ['SMARTTOKEN_TOKEN_PREDICTOR','SMARTTOKEN_EXECUTION_ADAPTER',
              'SMARTTOKEN_BUILD_MESSAGES','SMARTTOKEN_COUNT_INPUT_TOKENS']:
        monkeypatch.delenv(n,raising=False)
    with pytest.raises(ConfigurationBlocked): create_service()


def test_planner_http_uses_bridge_and_no_demo_data(monkeypatch):
    from fastapi.testclient import TestClient
    from ly.integration import ml_api
    monkeypatch.setattr(ml_api, '_bridge', PlannerBridge(classifier=FixedTestClassifier()))
    cli=TestClient(ml_api.app)
    resp=cli.post('/plans',json=dict(prompt_id='P002',original_prompt='解释机器学习。'))
    assert resp.status_code==200
    assert resp.json()['plans'][0]['subtasks'][0]['dimensions']==['knowledge']
