"""V1.0 validation. Catalog remains the specified bare list, not a new envelope."""
import math

DIMENSIONS = {'agents', 'coding', 'reasoning', 'knowledge', 'math',
              'multilingual', 'multimodal', 'instruction_following'}


class ContractError(ValueError):
    def __init__(self, message, code='INVALID_REQUEST'):
        super().__init__(message)
        self.code = code


def require(condition, message, code='INVALID_REQUEST'):
    if not condition:
        raise ContractError(message, code)


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def tokens(value):
    return type(value) is int and value >= 0


def envelope(obj, request_id):
    require(isinstance(obj, dict), 'expected JSON object')
    require(obj.get('schema_version') == '1.0', 'schema_version must be 1.0')
    require(obj.get('request_id') == request_id, 'request_id mismatch')


def validate_request(request):
    require(isinstance(request, dict), 'request must be an object')
    require(isinstance(request.get('request_id'), str) and bool(request['request_id']), 'missing request_id')
    envelope(request, request['request_id'])
    require(isinstance(request.get('original_prompt'), str) and bool(request['original_prompt'].strip()), 'empty prompt')
    c, g = request.get('constraints', {}), request.get('generation', {})
    require(isinstance(c, dict) and isinstance(g, dict), 'constraints and generation must be objects')
    require(number(c.get('budget_usd')), 'invalid budget')
    require(c.get('quality_priority') in ('cost_first', 'balanced', 'quality_first'), 'invalid quality_priority')
    require(type(c.get('max_subtasks')) is int and 1 <= c['max_subtasks'] <= 4, 'max_subtasks must be 1..4')
    require(type(c.get('allow_split')) is bool, 'allow_split must be bool')
    require(number(g.get('temperature')), 'invalid temperature')
    require(tokens(g.get('max_output_tokens')) and g['max_output_tokens'] > 0, 'invalid max_output_tokens')


def topological(tasks):
    remaining = {t['subtask_id']: t for t in tasks}
    require(len(remaining) == len(tasks), 'duplicate task IDs', 'INVALID_DAG')
    done, ordered = set(), []
    while remaining:
        ready = sorted(k for k, t in remaining.items() if set(t['depends_on']) <= done)
        require(bool(ready), 'cyclic DAG or missing dependency', 'INVALID_DAG')
        for key in ready:
            ordered.append(remaining.pop(key))
            done.add(key)
    return ordered


def _validate_inputs(request, plan, candidates, predictions, models):
    validate_request(request)
    for obj in (plan, candidates, predictions):
        envelope(obj, request['request_id'])
    tasks = plan['subtasks']
    require(isinstance(tasks, list) and len(tasks) <= 4, 'invalid subtasks')
    ids = [t['subtask_id'] for t in tasks]
    require(all(isinstance(s, str) and s.startswith('T') and s[1:].isdigit() for s in ids), 'invalid subtask ID')
    require(plan['direct_task']['subtask_id'] == 'DIRECT', 'DIRECT missing')
    for task in tasks + [plan['direct_task']]:
        require(isinstance(task['instruction'], str) and bool(task['instruction']), 'missing instruction')
        require(bool(task['dimensions']) and set(task['dimensions']) <= DIMENSIONS, 'invalid dimensions')
        require(task['output_type'] == 'text', 'V1 runner supports text outputs only')
        confidence = task.get('dimension_confidence', {})
        require(set(confidence) <= set(task['dimensions']) and all(number(x) and x <= 1 for x in confidence.values()), 'invalid confidence')
        deps = task['depends_on']
        require(isinstance(deps, list) and len(deps) == len(set(deps)) and set(deps) <= set(ids) and task['subtask_id'] not in deps, 'invalid dependencies', 'INVALID_DAG')
        require(all(ref == 'original_prompt' or (ref.endswith('.output') and ref[:-7] in deps) for ref in task['input_refs']), 'invalid input_refs', 'INVALID_DAG')
    require(not plan['direct_task']['depends_on'], 'DIRECT cannot have dependencies', 'INVALID_DAG')
    topological(tasks)
    model_map = {m['model_id']: m for m in models}
    require(len(model_map) == len(models), 'duplicate model IDs')
    for m in models:
        require(type(m['callable']) is bool and tokens(m['context_window_tokens']), 'invalid model')
        require(all(number(m['pricing'][k]) for k in ('input_usd_per_1m', 'output_usd_per_1m')), 'invalid prices')
        require(isinstance(m['quality_scores'], dict) and all(v is None or number(v) for v in m['quality_scores'].values()), 'invalid quality scores')
    eligible = candidates['eligible_models']
    require(set(eligible) == set(ids) | {'DIRECT'}, 'candidate task coverage mismatch')
    for mids in eligible.values():
        require(len(mids) == len(set(mids)) and set(mids) <= set(model_map), 'invalid candidate model IDs')
    expected = {(s, m) for s, mids in eligible.items() for m in mids}
    rows = predictions['predictions']
    keys = [(p['subtask_id'], p['model_id']) for p in rows]
    require(len(keys) == len(set(keys)) and set(keys) == expected, 'prediction coverage mismatch')
    require(bool(predictions['predictor_version']), 'missing predictor_version')
    require(all(tokens(p[k]) for p in rows for k in ('input_tokens_est', 'output_tokens_est')), 'invalid predicted tokens')


def validate_inputs(request, plan, candidates, predictions, models):
    try:
        _validate_inputs(request, plan, candidates, predictions, models)
    except ContractError:
        raise
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise ContractError(f'Missing field or invalid JSON shape ({type(exc).__name__})') from exc


def validate_call(result, request_id, subtask_id, model_id):
    envelope(result, request_id)
    require(result['subtask_id'] == subtask_id and result['model_id'] == model_id, 'LLC response identity mismatch')
    require(result['status'] in ('succeeded', 'failed'), 'invalid call status')
    require(result['usage_source'] in ('provider', 'estimated', 'unavailable'), 'invalid usage source')
    require(number(result['latency_ms']), 'invalid latency')
    for k in ('input_tokens', 'output_tokens'):
        require(result[k] is None or tokens(result[k]), 'invalid usage')
    if result['usage_source'] != 'unavailable':
        require(tokens(result['input_tokens']) and tokens(result['output_tokens']), 'missing usage')
    else:
        require(result['input_tokens'] is None and result['output_tokens'] is None, 'unavailable usage must use null tokens')
    if result['status'] == 'succeeded':
        require(isinstance(result['text'], str) and result['error'] is None, 'invalid successful call')
    else:
        require(isinstance(result['error'], dict) and bool(result['error'].get('code')) and bool(result['error'].get('message')), 'missing call error')
