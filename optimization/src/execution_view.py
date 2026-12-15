"""只读、最小披露的展示投影；不修改 RunResult、账本或冻结协议。"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
import re

from optimization.src.contracts import ContractError, DIMENSIONS, number, tokens, topological, validate_models
from optimization.src.optimizer.costs import usd


_TAG = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:+-]{0,159}\Z')
_MODEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:/+-]{0,159}\Z')
_CREDENTIAL = re.compile(r'(?:sk-|gh[pousr]_|github_pat_|AKIA|ASIA|Bearer:)', re.IGNORECASE)
_STEP = re.compile(r'(?:DIRECT|T[0-9]+|PLANNER|MERGE)\Z')
_MODES = {'real_execution', 'course_mock', 'mock', 'simulation_only', 'unspecified'}
_PROVENANCE = {'provider', 'mock', 'estimated', 'unavailable', 'unspecified'}


def metadata_tag(value):
    """元数据只接受短标识，不接受任意文本、路径描述或模型内容。"""
    return value if (isinstance(value, str) and _TAG.fullmatch(value) and
                     not re.match(r'[A-Za-z]:', value) and not _CREDENTIAL.match(value)) else 'unspecified'


def _model_id(value):
    # provider/model 与 Ollama 的 model:version 是模型标识，不是来源元数据。
    return (isinstance(value, str) and bool(_MODEL.fullmatch(value)) and
            not re.match(r'[A-Za-z]:', value) and not _CREDENTIAL.match(value) and
            all(part not in ('', '.', '..') for part in value.split('/')))


def _check(condition):
    if not condition:
        raise ContractError('Invalid execution journal', 'INVALID_JOURNAL')


def _identity(obj, request_id, *, required=True):
    _check(isinstance(obj, dict))
    if required or 'request_id' in obj:
        _check(obj.get('request_id') == request_id)
    if 'schema_version' in obj:
        _check(obj['schema_version'] == '1.0')


def _key(row):
    sid, mid = row['subtask_id'], row['model_id']
    _check(isinstance(sid, str) and _STEP.fullmatch(sid))
    _check(_model_id(mid))
    return sid, mid


def _amount(value):
    _check(value is None or number(value))
    return value


def _error(value):
    if value is None:
        return None
    _check(isinstance(value, dict))
    code = value.get('code')
    safe = code if isinstance(code, str) and re.fullmatch(r'[A-Z][A-Z0-9_]{0,63}', code) else 'UNSPECIFIED_ERROR'
    stage = value.get('stage')
    return dict(code=safe, stage=stage if stage in ('request', 'configuration', 'pipeline', 'runner') else 'unspecified')


def _receipt(row, request_id):
    _identity(row, request_id, required=False)
    _key(row)
    _check(row.get('status') in ('succeeded', 'failed'))
    _check(row.get('usage_source', 'unavailable') in ('provider', 'estimated', 'unavailable', 'mock'))
    for field in ('actual_input_tokens', 'actual_output_tokens', 'reported_input_tokens', 'reported_output_tokens'):
        _check(row.get(field) is None or tokens(row[field]))
    _amount(row.get('actual_cost_usd'))
    _amount(row.get('latency_ms'))
    _error(row.get('error'))


def _sum(rows):
    values = [r.get('actual_cost_usd') for r in rows]
    if any(v is None for v in values):
        return None
    total = sum((Decimal(str(v)) for v in values), Decimal(0))
    _check(number(float(total)))
    return total


def _equal(value, expected):
    return value is None and expected is None or (
        value is not None and expected is not None and abs(Decimal(str(value)) - expected) <= Decimal('1e-12'))


def _view(record, request_id):
    _check(isinstance(record, dict))
    _check(record.get('state') in ('running', 'finished'))
    if record['state'] != 'finished':
        raise ContractError('Run is not finished', 'RUN_IN_PROGRESS')
    result, events = record['result'], record['events']
    _identity(result, request_id)
    _check(result.get('schema_version') == '1.0')
    _check(result.get('status') in ('completed', 'failed'))
    _check(result.get('selected_plan') in (None, 'direct', 'split'))
    _check(isinstance(events, list))
    trace, overhead = result['execution_trace'], result.get('overhead_trace', [])
    _check(isinstance(trace, list) and isinstance(overhead, list))
    for rows in (trace, overhead):
        for row in rows:
            _receipt(row, request_id)
    for field in ('actual_total_cost_usd', 'actual_overhead_cost_usd', 'total_latency_ms'):
        _amount(result.get(field))
    error = _error(result.get('error'))

    singleton, pending, counts = {}, {}, defaultdict(int)
    receipts, journal_tasks, journal_overhead = [], [], []
    for index, event in enumerate(events):
        _identity(event, request_id)
        kind = event.get('kind')
        _check(isinstance(kind, str) and bool(kind))
        if kind in ('task_plan', 'candidate_matrix', 'prediction_matrix', 'decision', 'catalog_snapshot'):
            _check(event.get('schema_version') == '1.0')
        if kind in ('execution_metadata', 'prediction_metadata', 'task_plan', 'candidate_matrix',
                    'prediction_matrix', 'decision', 'catalog_snapshot', 'result'):
            _check(kind not in singleton)
            singleton[kind] = event
        if kind == 'call_started':
            key = _key(event)
            attempt = event['attempt']
            _check(key not in pending and type(attempt) is int and attempt == counts[key] + 1)
            counts[key] = attempt
            pending[key] = attempt
        elif kind in ('execution', 'overhead'):
            row = {k: v for k, v in event.items() if k not in ('schema_version', 'request_id', 'kind')}
            _receipt(row, request_id)
            key = _key(row)
            attempt = pending.pop(key, None)
            origin = 'call_started' if attempt is not None else 'receipt_order'
            if attempt is None:
                counts[key] += 1
                attempt = counts[key]
            if 'attempt' in row:
                _check(type(row['attempt']) is int and row['attempt'] == attempt)
            receipts.append((row, kind == 'overhead', attempt, origin))
            (journal_overhead if kind == 'overhead' else journal_tasks).append(row)
        elif kind == 'result':
            _check(index == len(events) - 1)
            _check({k: v for k, v in event.items() if k != 'kind'} == result)
    _check(not pending)
    has_receipts = bool(receipts) or 'result' in singleton
    verified = 'result' in singleton and all(origin == 'call_started' for _, _, _, origin in receipts)
    if has_receipts:
        _check(journal_tasks == trace and journal_overhead == overhead)
    else:
        # 旧日志只有最终 trace 时，按出现顺序保留每次调用，不假造 call_started 证据。
        for rows, extra in ((trace, False), (overhead, True)):
            for row in rows:
                key = _key(row)
                counts[key] += 1
                attempt = row.get('attempt', counts[key])
                _check(type(attempt) is int and attempt == counts[key])
                receipts.append((row, extra, attempt, 'trace_order'))

    meta = singleton.get('execution_metadata')
    mode, source = 'unspecified', dict(planner='unspecified', predictor='unspecified', usage_provenance='unspecified')
    if meta is not None:
        _check(meta.get('metadata_version') == '1.0' and meta.get('mode') in _MODES)
        _check(isinstance(meta.get('source'), dict))
        mode = meta['mode']
        source['planner'] = metadata_tag(meta['source'].get('planner'))
        provenance = meta['source'].get('usage_provenance', 'unspecified')
        _check(provenance in _PROVENANCE)
        source['usage_provenance'] = provenance
    pmeta = singleton.get('prediction_metadata')
    if pmeta is not None:
        _check(pmeta.get('metadata_version') == '1.0')
        source['predictor'] = metadata_tag(pmeta.get('predictor'))

    tasks, eligible, predictions, assignments, prices = {}, {}, {}, {}, {}
    plan_event = singleton.get('task_plan')
    if plan_event is not None:
        plan = plan_event['task_plan']
        _identity(plan, request_id)
        _check(plan.get('schema_version') == '1.0')
        _check(isinstance(plan['subtasks'], list) and len(plan['subtasks']) <= 4 and isinstance(plan['direct_task'], dict))
        _check(plan['direct_task'].get('subtask_id') == 'DIRECT')
        for task in [plan['direct_task'], *plan['subtasks']]:
            _check(isinstance(task, dict))
            sid = task['subtask_id']
            _check(isinstance(sid, str) and re.fullmatch(r'DIRECT|T[0-9]+', sid) and sid not in tasks)
            dims, deps = task['dimensions'], task['depends_on']
            _check(isinstance(dims, list) and all(isinstance(d, str) and d in DIMENSIONS for d in dims) and len(dims) == len(set(dims)))
            _check(isinstance(deps, list) and all(isinstance(d, str) and re.fullmatch(r'T[0-9]+', d) for d in deps) and len(deps) == len(set(deps)))
            _check(isinstance(task['instruction'], str) and bool(task['instruction']) and task['output_type'] == 'text')
            confidence = task.get('dimension_confidence', {})
            _check(isinstance(confidence, dict) and set(confidence) <= set(dims) and all(number(v) and v <= 1 for v in confidence.values()))
            refs = task['input_refs']
            _check(isinstance(refs, list) and all(isinstance(ref, str) for ref in refs) and len(refs) == len(set(refs)))
            _check(all(ref == 'original_prompt' or ref.endswith('.output') and ref[:-7] in deps for ref in refs))
            tasks[sid] = dict(subtask_id=sid, dimensions=list(dims), depends_on=list(deps))
        _check(not tasks['DIRECT']['depends_on'])
        topological([task for sid, task in tasks.items() if sid != 'DIRECT'])
    candidate_event = singleton.get('candidate_matrix')
    if candidate_event is not None:
        matrix = candidate_event['candidate_matrix']
        _identity(matrix, request_id)
        _check(matrix.get('schema_version') == '1.0')
        _check(isinstance(matrix['eligible_models'], dict))
        eligible = matrix['eligible_models']
        for sid, mids in eligible.items():
            _check(isinstance(sid, str) and re.fullmatch(r'DIRECT|T[0-9]+', sid))
            _check(isinstance(mids, list) and all(_model_id(mid) for mid in mids) and len(mids) == len(set(mids)))
        if plan_event is not None:
            _check(set(eligible) == set(tasks))
    pred_event = singleton.get('prediction_matrix')
    if pred_event is not None:
        matrix = pred_event['prediction_matrix']
        _identity(matrix, request_id)
        _check(matrix.get('schema_version') == '1.0')
        _check(isinstance(matrix['predictions'], list))
        _check(isinstance(matrix.get('predictor_version'), str) and bool(matrix['predictor_version']))
        if pmeta is None:
            source['predictor'] = metadata_tag(matrix['predictor_version'])
        for row in matrix['predictions']:
            _check(isinstance(row, dict))
            key = _key(row)
            _check(key[0] not in ('PLANNER', 'MERGE'))
            _check(key not in predictions and tokens(row['input_tokens_est']) and tokens(row['output_tokens_est']))
            if plan_event is not None:
                _check(key[0] in tasks)
            predictions[key] = row
        if candidate_event is not None:
            _check(set(predictions) == {(sid, mid) for sid, mids in eligible.items() for mid in mids})
    decision = singleton.get('decision', {})
    if decision:
        _check(decision.get('schema_version') == '1.0' and decision.get('status') in ('feasible', 'infeasible'))
        _check(isinstance(decision.get('assignments'), list))
        _amount(decision.get('estimated_total_cost_usd'))
        _amount(decision.get('overhead_cost_est_usd'))
        _check(decision.get('selected_plan') == result.get('selected_plan'))
        for selection in decision['assignments']:
            _check(isinstance(selection, dict))
            sid, mid = _key(selection)
            _check(sid not in assignments)
            _amount(selection.get('estimated_task_cost_usd'))
            assignments[sid] = selection
    catalog = singleton.get('catalog_snapshot')
    if catalog is not None:
        validate_models(catalog['models'])
        _check(isinstance(catalog['models'], list))
        for model in catalog['models']:
            _check(isinstance(model, dict))
            mid = model['model_id']
            _key(dict(subtask_id='DIRECT', model_id=mid))
            _check(mid not in prices and isinstance(model.get('pricing'), dict))
            pricing = model['pricing']
            _check(all(number(pricing.get(k)) for k in ('input_usd_per_1m', 'output_usd_per_1m')))
            prices[mid] = dict(pricing={k: pricing[k] for k in ('input_usd_per_1m', 'output_usd_per_1m')},
                               price_date=metadata_tag(model.get('price_date')))

    if catalog is not None:
        _check(all(set(mids) <= set(prices) for mids in eligible.values()))
        _check(all(mid in prices for _, mid in predictions))
    task_ids = set(tasks) if plan_event is not None else set(eligible) if candidate_event is not None else None
    selected_ids = None
    if result.get('selected_plan') is not None:
        if result['selected_plan'] == 'direct':
            selected_ids = {'DIRECT'}
        elif task_ids is not None:
            selected_ids = task_ids - {'DIRECT'}
    if decision:
        if decision['status'] == 'feasible':
            _check(result.get('selected_plan') in ('direct', 'split') and bool(assignments))
            if selected_ids is not None:
                _check(set(assignments) == selected_ids)
        else:
            _check(not assignments and result['status'] == 'failed')
        for sid, selection in assignments.items():
            mid = selection['model_id']
            _check(sid not in ('PLANNER', 'MERGE'))
            if task_ids is not None:
                _check(sid in task_ids)
            if candidate_event is not None:
                _check(mid in eligible.get(sid, []))
            if pred_event is not None:
                _check((sid, mid) in predictions)
            if catalog is not None:
                _check(mid in prices)
        if selected_ids is None and decision['status'] == 'feasible':
            selected_ids = set(assignments)
    last_status, succeeded = {}, set()
    for row, extra, _, _ in receipts:
        sid = row['subtask_id']
        if not extra:
            if selected_ids is not None:
                _check(sid in selected_ids)
            if plan_event is not None:
                _check(sid in tasks and set(tasks[sid]['depends_on']) <= succeeded)
            if row['status'] == 'succeeded':
                succeeded.add(sid)
        last_status[(sid, extra)] = row['status']
    if result['status'] == 'completed':
        _check(result.get('selected_plan') in ('direct', 'split'))
        _check(all(status == 'succeeded' for status in last_status.values()))
        if selected_ids is not None:
            _check(bool(selected_ids) and selected_ids == {sid for sid, extra in last_status if not extra})

    mock = mode in ('course_mock', 'mock', 'simulation_only') or source['usage_provenance'] == 'mock'
    provider = not mock and source['usage_provenance'] == 'provider'
    steps, covered, costs_match = [], set(), True
    for row, extra, attempt, origin in receipts:
        sid, mid = _key(row)
        prediction = predictions.get((sid, mid), {})
        selection = assignments.get(sid, {})
        raw_source = row.get('usage_source', 'unavailable')
        known = (provider and raw_source == 'provider' and tokens(row.get('actual_input_tokens')) and
                 tokens(row.get('actual_output_tokens')) and number(row.get('actual_cost_usd')))
        price = prices.get(mid)
        price_match = None
        if raw_source == 'provider' and price and all(tokens(row.get(k)) for k in ('actual_input_tokens', 'actual_output_tokens')) and row.get('actual_cost_usd') is not None:
            price_match = _equal(row['actual_cost_usd'], usd(row['actual_input_tokens'], row['actual_output_tokens'], price))
            costs_match = costs_match and price_match
        usage_source = 'mock' if mock or raw_source == 'mock' else raw_source if known or raw_source == 'estimated' else 'unavailable'
        steps.append(dict(
            subtask_id=sid, display_name=sid, model_id=mid, planned_model_id=selection.get('model_id'),
            step_kind='planner' if extra and sid == 'PLANNER' else 'merge' if extra and sid == 'MERGE' else 'overhead' if extra else 'task',
            is_overhead=extra, attempt=attempt, attempt_source=origin,
            dimensions=tasks.get(sid, {}).get('dimensions', []), depends_on=tasks.get(sid, {}).get('depends_on', []),
            input_tokens_est=prediction.get('input_tokens_est'), output_tokens_est=prediction.get('output_tokens_est'),
            estimated_task_cost_usd=selection.get('estimated_task_cost_usd') if selection.get('model_id') == mid else None,
            actual_input_tokens=row.get('actual_input_tokens') if known else None,
            actual_output_tokens=row.get('actual_output_tokens') if known else None,
            actual_cost_usd=row.get('actual_cost_usd') if known else None,
            reported_input_tokens=row.get('reported_input_tokens', row.get('actual_input_tokens')),
            reported_output_tokens=row.get('reported_output_tokens', row.get('actual_output_tokens')),
            usage_source=usage_source, reported_usage_source=raw_source, usage_provenance=source['usage_provenance'],
            execution_status=row['status'], latency_ms=row.get('latency_ms'), error=_error(row.get('error')),
            ledger_cost_usd=row.get('actual_cost_usd'), pricing=price, cost_matches_catalog=price_match))
        if not extra:
            covered.add(sid)
    for sid, selection in assignments.items():
        if sid not in covered:
            mid = selection['model_id']
            prediction = predictions.get((sid, mid), {})
            steps.append(dict(subtask_id=sid, display_name=sid, model_id=mid, planned_model_id=mid,
                              step_kind='task', is_overhead=False, attempt=None, attempt_source='not_executed',
                              dimensions=tasks.get(sid, {}).get('dimensions', []), depends_on=tasks.get(sid, {}).get('depends_on', []),
                              input_tokens_est=prediction.get('input_tokens_est'), output_tokens_est=prediction.get('output_tokens_est'),
                              estimated_task_cost_usd=selection.get('estimated_task_cost_usd'),
                              actual_input_tokens=None, actual_output_tokens=None, actual_cost_usd=None,
                              usage_source='unavailable', usage_provenance=source['usage_provenance'],
                              execution_status='not_executed', latency_ms=None, error=None, ledger_cost_usd=None))

    task_sum, overhead_sum = _sum(trace), _sum(overhead)
    total_sum = task_sum + overhead_sum if task_sum is not None and overhead_sum is not None else None
    accounting = (_equal(result.get('actual_total_cost_usd'), total_sum) and
                  _equal(result.get('actual_overhead_cost_usd'), overhead_sum) and costs_match)
    executed = [s for s in steps if s['attempt'] is not None]
    prices_verified = bool(executed) and all(s['cost_matches_catalog'] is True for s in executed)
    complete = bool(executed) and verified and accounting and prices_verified and all(s['usage_source'] == 'provider' for s in executed)
    overhead_complete = provider and verified and accounting and all(
        s['usage_source'] == 'provider' and s['cost_matches_catalog'] is True for s in executed if s['is_overhead'])
    return dict(
        execution_view_version='1.1', request_id=request_id, mode=mode, source=source,
        status=result['status'], selected_plan=result.get('selected_plan'), error=error,
        steps=steps, attempt_count=len(executed), overhead_attempt_count=sum(s['is_overhead'] for s in executed),
        estimated_total_cost_usd=decision.get('estimated_total_cost_usd'),
        overhead_cost_est_usd=decision.get('overhead_cost_est_usd'),
        actual_total_cost_usd=result.get('actual_total_cost_usd') if complete else None,
        actual_overhead_cost_usd=result.get('actual_overhead_cost_usd') if overhead_complete else None,
        actual_usage_complete=complete, total_latency_ms=result.get('total_latency_ms'),
        accounting=dict(journal_receipts_verified=verified, catalog_prices_verified=prices_verified,
                        ledger_accounting_consistent=accounting,
                        ledger_total_cost_usd=result.get('actual_total_cost_usd'),
                        ledger_overhead_cost_usd=result.get('actual_overhead_cost_usd'),
                        trace_task_cost_usd=float(task_sum) if task_sum is not None else None,
                        trace_overhead_cost_usd=float(overhead_sum) if overhead_sum is not None else None))


def execution_view(service, request_id):
    if service is None:
        raise ContractError('Execution service is not configured', 'UPSTREAM_NOT_CONFIGURED')
    try:
        record = service.run_store.inspect(request_id)
        if record is None:
            raise ContractError('No run with this request ID', 'RUN_NOT_FOUND')
        return _view(record, request_id)
    except ContractError as exc:
        if exc.code in ('RUN_NOT_FOUND', 'RUN_IN_PROGRESS', 'INVALID_JOURNAL'):
            raise
        raise ContractError('Invalid execution journal', 'INVALID_JOURNAL') from exc
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError, RecursionError) as exc:
        raise ContractError('Invalid execution journal', 'INVALID_JOURNAL') from exc
