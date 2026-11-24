"""Cross-member contract regressions: deterministic fixture is NOT a trained ML model."""
import json
import os
from pathlib import Path
import pytest

from ly.src.task_decomposer.demo_classifier import DemoRuleClassifier
from ly.src.task_decomposer.adapter import llc_request_to_run_request, task_plan_to_task_plans, AdapterError
from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.validator import validate_plan_for_request
from ly.integration.bridge import PlannerBridge, ConfigurationBlocked


def request(prompt, *, allow_split=True,max_subtasks=4):
    return {'schema_version':'1.0','request_id':'audit-20261116','original_prompt':prompt,
            'constraints':{'budget_usd':10.0,'quality_priority':'quality_first',
                           'max_subtasks':max_subtasks,'allow_split':allow_split},
            'generation':{'temperature':1.1,'max_output_tokens':2048}}


def test_preserves_explicit_budget_quality_generation_and_split_policy():
    body={'prompt_id':'req1','original_prompt':'写中文总结',
        'constraints':{'budget_usd':10.0,'quality_priority':'quality_first','allow_split':False,'max_subtasks':1},
        'generation':{'temperature':1.1,'max_output_tokens':2048}}
    canonical=llc_request_to_run_request(body)
    assert canonical['constraints']==body['constraints']
    assert canonical['generation']==body['generation']
    plan=TaskDecomposer(DemoRuleClassifier()).analyze(canonical)
    assert not plan['subtasks']
    assert plan['direct_task']['subtask_id']=='DIRECT'


def test_invalid_user_constraints_do_not_silently_default():
    with pytest.raises(AdapterError):
        llc_request_to_run_request({'prompt_id':'x','original_prompt':'Hi',
                                   'constraints':{'budget_usd':-1}})
    with pytest.raises(AdapterError):
        llc_request_to_run_request({'prompt_id':'x','request_id':'different','original_prompt':'Hi'})


def test_parallel_objects_default_semantics():
    req=request('同时总结A文档和B文档，分别输出三个要点。')
    plan=TaskDecomposer(DemoRuleClassifier()).analyze(req)
    validate_plan_for_request(plan,req)
    assert [t['instruction'] for t in plan['subtasks']] == ['总结A文档，输出三个要点','总结B文档，输出三个要点']
    assert [t['depends_on'] for t in plan['subtasks']]==[[],[]]


def test_mixed_fork_join_default_semantics():
    req=request('先识别收据，然后同时翻译内容和计算税额，最后汇总成中文表格。')
    plan=TaskDecomposer(DemoRuleClassifier()).analyze(req)
    validate_plan_for_request(plan,req)
    assert [t['depends_on'] for t in plan['subtasks']]==[[],['T1'],['T1'],['T2','T3']]
    assert plan['subtasks'][-1]['input_refs'] == ['original_prompt','T2.output','T3.output']


def test_confusing_mixed_dependencies_fall_back_direct_not_false_dag():
    req=request('先读取数据，接着同时检索和校验，再分析原因，最终生成说明。',max_subtasks=3)
    planner=TaskDecomposer(DemoRuleClassifier())
    plan=planner.analyze(req)
    assert plan['subtasks']==[]
    assert planner.last_fallback_reason=='mixed_dependencies_not_confident'


def test_direct_remains_available_in_legacy_sidecar():
    req=request('先识别收据，然后同时翻译内容和计算税额，最后汇总成中文表格。')
    plan=TaskDecomposer(DemoRuleClassifier()).analyze(req)
    legacy=task_plan_to_task_plans(plan,req['original_prompt'])
    assert legacy['canonical_task_plan']['direct_task']==plan['direct_task']
    assert len(legacy['plans'][0]['subtasks'])==4


def test_ml_splitter_fails_closed_when_training_bundles_missing(monkeypatch, tmp_path):
    # Deliberately simulate a missing model; real originals are restored now.
    import ly.integration.bridge as bridge_module
    monkeypatch.setattr(bridge_module, "DATA_B_SHOULD_SPLIT", tmp_path / "not_found_should.joblib")
    monkeypatch.setattr(bridge_module, "DATA_B_BOUNDARY", tmp_path / "not_found_boundary.joblib")
    with pytest.raises(ConfigurationBlocked):
        PlannerBridge(classifier=DemoRuleClassifier(), splitter_mode='ml')
    bridge = PlannerBridge(classifier=DemoRuleClassifier(), splitter_mode='auto')
    assert bridge.splitter_name == 'rule'
    assert 'fallback' in bridge.splitter_evidence


def test_demo_backend_explicit_only():
    with pytest.raises(ConfigurationBlocked):PlannerBridge(backend='demo_mock')
    bridge=PlannerBridge(backend='demo_mock',allow_demo_mock=True)
    assert bridge.backend=='demo_mock'
    assert bridge.analyze(request('解释数学'))['schema_version']=='1.0'


def test_bridge_legacy_includes_original_run_request_and_direct():
    bridge=PlannerBridge(classifier=DemoRuleClassifier())
    raw={'prompt_id':'P-META','original_prompt':'先写代码，然后解释结果',
         'constraints':{'budget_usd':10.0,'quality_priority':'quality_first','allow_split':True,'max_subtasks':2}}
    out=bridge.llc_plans(raw)
    assert out['run_request_v1']['constraints']['budget_usd']==10.0
    assert out['canonical_task_plan']['direct_task']['subtask_id']=='DIRECT'


def test_offline_installer_rejects_wrong_weight(tmp_path):
    from zipfile import ZipFile
    from ly.scripts.install_uploaded_model import install_model
    fake = tmp_path / 'model.zip'
    destination = tmp_path / 'encoder.safetensors'
    with ZipFile(fake,'w') as archive:
        archive.writestr('model.safetensors',b'not the original model')
    with pytest.raises(ValueError,match='size mismatch'):
        install_model(fake,destination=destination)
    assert not destination.exists()
