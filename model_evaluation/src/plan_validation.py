"""Reuse SYH's V1.0 contract; no second TaskPlan protocol."""
from optimization.src.contracts import validate_inputs, require, topological


def validate_plan(plan):
    require(isinstance(plan, dict), 'TaskPlan 必须是 JSON 对象', 'INVALID_DAG')
    rid = plan.get('request_id')
    require(isinstance(rid, str) and bool(rid.strip()), '缺少 request_id', 'INVALID_DAG')
    # Empty matrices isolate the existing TaskPlan checks without prediction/model work.
    request = dict(schema_version='1.0', request_id=rid, original_prompt='validation only',
                   constraints=dict(budget_usd=0, quality_priority='balanced', max_subtasks=4, allow_split=True),
                   generation=dict(temperature=0, max_output_tokens=1))
    ids = [t.get('subtask_id') for t in plan.get('subtasks', []) if isinstance(t, dict)]
    candidates = dict(schema_version='1.0', request_id=rid,
                      eligible_models={sid: [] for sid in ids + ['DIRECT']}, rejected=[])
    predictions = dict(schema_version='1.0', request_id=rid, predictor_version='validation-only', predictions=[])
    validate_inputs(request, plan, candidates, predictions, [])
    return topological(plan['subtasks'])
