"""Adapt LLC delivery output to the frozen SYH solver inputs."""
from copy import deepcopy

from optimization.src.contracts import require, tokens, validate_inputs
from optimization.src.optimizer.solver import assign_models
from optimization.src.optimizer.plan_selector import choose_execution_plan


def prepare_prediction(result, catalog, count_input_tokens):
    """Count complete provider input via callback(model_id, rendered_prompt).

    The callback must apply the same system prompt, message wrapping and tokenizer
    as the execution Adapter. Returned predictions include that complete context.
    This function performs no provider calls.
    """
    require(isinstance(result, dict), 'Missing LLC prediction result')
    require(result.get('ready_for_optimization') is True and result.get('status') == 'ok'
            and result.get('pending_predictions') == [], 'LLC prediction needs review or upstream context',
            'PREDICTOR_ERROR')
    audit = result.get('planning_audit')
    require(isinstance(audit, dict) and audit.get('status') == 'ok',
            'Missing approved planning audit', 'PREDICTOR_ERROR')
    require(audit.get('llm_calls') == [],
            'Planner calls need normalized receipts and catalog pricing before optimization',
            'USAGE_UNAVAILABLE')
    request = deepcopy(result['run_request'])
    plan = deepcopy(result['task_plan'])
    rid = request['request_id']
    require(result.get('request_id') == rid, 'LLC request ID mismatch')
    candidates = catalog.filter_candidates(deepcopy(plan))
    matrix = result['prediction_matrix']
    require(matrix.get('schema_version') == '1.0' and matrix.get('request_id') == rid,
            'LLC prediction matrix identity mismatch')
    rows = {}
    for row in matrix['predictions']:
        key = row['subtask_id'], row['model_id']
        require(key not in rows, 'Duplicate LLC prediction')
        require(tokens(row.get('output_tokens_est')), 'Invalid LLC output estimate')
        rows[key] = row
    rendered = {}
    for task in result.get('rendered_tasks', []):
        sid = task['subtask_id']
        require(sid not in rendered and isinstance(task.get('prompt'), str) and task['prompt'].strip(),
                'Invalid rendered task')
        rendered[sid] = task['prompt']
    predictions = []
    for sid, model_ids in candidates['eligible_models'].items():
        for mid in model_ids:
            require((sid, mid) in rows, f'Missing trained prediction for {sid}/{mid}',
                    'PREDICTOR_ERROR')
            require(sid in rendered, f'Missing complete rendered prompt for {sid}',
                    'PREDICTOR_ERROR')
            require(callable(count_input_tokens), 'LLC complete-input counter required',
                    'PREDICTOR_ERROR')
            n = count_input_tokens(mid, rendered[sid])
            require(tokens(n) and n > 0, 'Invalid complete-input token count', 'PREDICTOR_ERROR')
            predictions.append(dict(subtask_id=sid, model_id=mid, input_tokens_est=n,
                                    output_tokens_est=rows[sid, mid]['output_tokens_est']))
    frozen = dict(schema_version='1.0', request_id=rid,
                  predictor_version=matrix['predictor_version'], predictions=predictions)
    validate_inputs(request, plan, candidates, frozen, catalog.models)
    return dict(request=request, task_plan=plan, candidates=candidates, predictions=frozen)


def optimize_prediction(result, catalog, count_input_tokens):
    """Use the existing optimizer with the catalog's matching quality policy."""
    inputs = prepare_prediction(result, catalog, count_input_tokens)
    policy = catalog.cost_policy()
    require(policy.input_includes_context, 'LLC rendered input already includes context')
    allocations = assign_models(inputs['task_plan'], inputs['candidates'], inputs['predictions'],
                                inputs['request']['constraints'], catalog.models,
                                request=inputs['request'], policy=policy,
                                is_feasible=catalog.is_feasible)
    return choose_execution_plan(inputs['request'], allocations)
