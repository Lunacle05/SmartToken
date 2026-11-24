"""Regression for auxiliary instruction_following quality routing."""
from copy import deepcopy
from syh.src.mocks import load
from syh.src.contracts import validate_inputs
from syh.src.optimizer.dimension_policy import quality_dimensions
from syh.src.optimizer.solver import conservative_feasible
from syh.src.optimizer.objectives import task_quality
from syh.src.optimizer.costs import CostPolicy
from syh.src.optimizer.routes import rank_routes
from yjr.src.optimizer.constraints import is_feasible as yjr_feasible

def test_if_only_is_not_a_quality_hard_gate_but_remains_in_taskplan():
    model = deepcopy(load('03_')[0])
    assert model['callable'] and 'text' in model['input_modalities']
    model['quality_scores'] = {'instruction_following': 0.0}
    model['quality_source'] = 'fixed-demo'
    task = deepcopy(load('02_')['direct_task'])
    task['dimensions'] = ['instruction_following']
    task['dimension_confidence'] = {'instruction_following': 0.9}
    policy = {'minimum_quality': {'instruction_following': 0.9},
              'allow_unknown_quality': False}
    assert quality_dimensions(task) == []
    assert conservative_feasible(task, model, policy)[0]
    assert yjr_feasible(task, model, policy)[0]
    assert task_quality(task, model, CostPolicy(
        quality_mode='bottleneck_0_1', quality_source='fixed-demo')) is None
    assert task['dimensions'] == ['instruction_following']  # schema is not deleted

def test_other_labels_remain_hard_routing_requirements():
    model = deepcopy(load('03_')[0])
    model['quality_scores'] = {'reasoning': 0.4, 'instruction_following': 0}
    model['quality_source'] = 'fixed-demo'
    task = deepcopy(load('02_')['direct_task'])
    task['dimensions'] = ['reasoning', 'instruction_following']
    policy = {'minimum_quality': {'reasoning': 0.5, 'instruction_following': 0.9},
              'allow_unknown_quality': False}
    assert quality_dimensions(task) == ['reasoning']
    assert conservative_feasible(task, model, policy)[1] == 'QUALITY_RULE_FAILED'
    assert yjr_feasible(task, model, policy)[1] == 'QUALITY_RULE_FAILED'

def test_if_only_route_is_cost_only_and_explains_auxiliary_provenance():
    request, plan, models, candidates, predictions = [
        load(x) for x in ('01_', '02_', '03_', '04_', '05_')]
    plan = deepcopy(plan)
    plan['subtasks'] = []
    plan['direct_task']['dimensions'] = ['instruction_following']
    plan['direct_task']['dimension_confidence'] = {'instruction_following': 0.78}
    candidates['eligible_models'] = {'DIRECT': candidates['eligible_models']['DIRECT']}
    predictions['predictions'] = [p for p in predictions['predictions'] if p['subtask_id'] == 'DIRECT']
    validate_inputs(request,plan,candidates,predictions,models)
    policy = CostPolicy(quality_mode='bottleneck_0_1',
                        quality_source='fixed-demo', allow_unknown_quality=False,
                        minimum_quality={'instruction_following': 0.8})
    view = rank_routes(request,plan,candidates,predictions,models,policy=policy)
    assert view['status'] == 'ready'
    assert not view['quality_priority_differentiated']
    assert view['routes'][0]['estimated_quality'] is None
    step = view['routes'][0]['steps'][0]
    assert step['dimensions'] == ['instruction_following']
    assert step['quality_unscored']
    assert step['quality_evidence'][0]['used_for_routing'] is False
