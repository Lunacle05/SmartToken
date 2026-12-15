from decimal import Decimal
from time import perf_counter
from optimization.src.contracts import ContractError, require, topological, validate_call, tokens
from optimization.src.optimizer.costs import usd, CostPolicy
from optimization.src.course_execution import validate_course_execution


def execute_plan(request, decision, *, task_plan, models, adapter, build_messages,
                 count_input_tokens, policy=None, planner_receipts=(), audit=None,
                 predictions=None, preflight_error=None, planner_started=None,
                 course_execution=None):
    """Sequential topological scheduling. All generation/prompt/counting is injected from LLC.

    audit receives every call, including planner and merge; overhead never appears
    again in execution_trace. 非课程模式的未知/估算 usage 立即停止消费。
    课程许可仅放行 estimated 回执，估算账与实际账始终隔离。
    """
    policy = policy or CostPolicy()
    # Standalone callers historically supply receipts for an already-run planner.
    # RunService explicitly distinguishes rejection before analyze from an attempt.
    if planner_started is None:
        planner_started = policy.planner is not None
    started = perf_counter()
    catalog = {m['model_id']: m for m in models}
    trace, overhead_rows, outputs = [], [], {}
    spent, overhead = Decimal(0), Decimal(0)
    course = course_execution is not None
    actual_known = not course
    estimated_spent = Decimal(0)
    estimated_input = estimated_output = 0
    error = None
    budget = Decimal(str(request['constraints']['budget_usd']))
    pending = []
    assignments = {}
    predicted = {(p['subtask_id'], p['model_id']): p for p in (predictions or {}).get('predictions', [])}
    merge_cap = getattr(adapter, 'merge_max_output_tokens', None)

    def emit(kind, **values):
        if audit:
            audit(dict(schema_version='1.0', request_id=request['request_id'], kind=kind, **values))

    def unknown_planner(message):
        record(dict(schema_version='1.0', request_id=request['request_id'], subtask_id='PLANNER',
                    model_id=policy.planner.model_id if policy.planner else 'unknown', text=None,
                    input_tokens=None, output_tokens=None, usage_source='unavailable', latency_ms=0,
                    status='failed', error=dict(code='USAGE_UNAVAILABLE', message=message)),
               'PLANNER', policy.planner.model_id if policy.planner else 'unknown', True)

    def record(result, sid, mid, extra=False, reservation=None, budget_guard=None):
        nonlocal spent, overhead, actual_known, estimated_spent, estimated_input, estimated_output
        validate_call(result, request['request_id'], sid, mid)
        known = not course and result['usage_source'] == 'provider' and tokens(result['input_tokens']) and tokens(result['output_tokens'])
        is_estimated = course and result['usage_source'] == 'estimated'
        cost = None
        if known or is_estimated:
            try:
                cost = usd(result['input_tokens'], result['output_tokens'], catalog[mid])
            except (ContractError, KeyError, TypeError, ValueError, ArithmeticError):
                # The call happened even if its price or reported usage cannot
                # be represented. Keep the receipt and stop with unknown cost.
                known = is_estimated = False
        row = dict(subtask_id=sid, model_id=mid, actual_input_tokens=result['input_tokens'] if known else None,
                   actual_output_tokens=result['output_tokens'] if known else None,
                   actual_cost_usd=float(cost) if known else None,
                   latency_ms=result['latency_ms'], status=result['status'], output=result['text'],
                   usage_source=result['usage_source'])
        if result['error']:
            row['error'] = result['error']
        if not known:
            row['reported_input_tokens'] = result['input_tokens']
            row['reported_output_tokens'] = result['output_tokens']
            actual_known = False
        (overhead_rows if extra else trace).append(row)
        if known:
            spent += cost
            if extra:
                overhead += cost
        if course:
            if is_estimated:
                estimated_spent += cost
                estimated_input += result['input_tokens']
                estimated_output += result['output_tokens']
            limits = course_execution.settle(
                reservation, result['input_tokens'] if is_estimated else None,
                result['output_tokens'] if is_estimated else None)
            emit('overhead' if extra else 'execution', **row)
            emit('course_usage', metadata_version='1.0', subtask_id=sid, model_id=mid,
                 usage_source=result['usage_source'], accepted=is_estimated, status=result['status'],
                 simulated_input_tokens=result['input_tokens'] if is_estimated else None,
                 simulated_output_tokens=result['output_tokens'] if is_estimated else None,
                 simulated_cost_usd=float(cost) if is_estimated else None,
                 simulated_cumulative_input_tokens=estimated_input,
                 simulated_cumulative_output_tokens=estimated_output,
                 simulated_cumulative_tokens=estimated_input + estimated_output,
                 simulated_cumulative_cost_usd=float(estimated_spent),
                 permit_cumulative=limits,
                 budget_guard=dict(budget_guard or {}, budget_usd=float(budget),
                                   simulated_spent_after_usd=float(estimated_spent),
                                   within_budget=estimated_spent <= budget))
            return is_estimated
        emit('overhead' if extra else 'execution', **row)
        return known

    def future_reserve(sid):
        reserve = Decimal(0)
        for task in pending:
            task_id = task['subtask_id']
            if task_id == sid:
                continue
            mid = assignments[task_id]
            prediction = predicted.get((task_id, mid))
            if prediction is None:
                # Legacy standalone runner has no predictor matrix; use the
                # selected decision's task estimate, while service always passes it.
                reserve += Decimal(str(next(a['estimated_task_cost_usd'] for a in decision['assignments'] if a['subtask_id'] == task_id)))
                continue
            n = prediction['input_tokens_est']
            if not policy.input_includes_context:
                n += sum(request['generation']['max_output_tokens'] for ref in task['input_refs'] if ref.endswith('.output'))
            reserve += usd(n, request['generation']['max_output_tokens'], catalog[mid])
        if decision.get('selected_plan') == 'split' and policy.merge and sid != 'MERGE':
            reserve += usd(policy.merge.input_tokens, merge_cap, catalog[policy.merge.model_id])
        return reserve

    def guard(sid, mid, messages):
        if course:
            validate_course_execution(course_execution, adapter, policy,
                                      planner_started=planner_started, planner_receipts=planner_receipts)
        require(catalog[mid]['callable'], 'Model became unavailable', 'MODEL_API_ERROR')
        n = count_input_tokens(mid, messages)
        require(tokens(n), 'LLC token counter must return a nonnegative integer')
        cap = merge_cap if sid == 'MERGE' else request['generation']['max_output_tokens']
        require(n + cap <= catalog[mid]['context_window_tokens'], 'Runtime context too large', 'CONTEXT_TOO_SMALL')
        reserve = future_reserve(sid)
        ledger = estimated_spent if course else spent
        call_cap_cost = usd(n, cap, catalog[mid])
        require(ledger + call_cap_cost + reserve <= budget, 'Insufficient budget for this call and pending steps', 'BUDGET_EXCEEDED')
        return n, cap, dict(simulated_spent_before_usd=float(ledger),
                            reserved_call_cost_usd=float(call_cap_cost),
                            future_reserve_usd=float(reserve))

    def call(sid, mid, messages, invoke, extra=False):
        for attempt in range(policy.max_retries + 1):
            n, cap, budget_guard = guard(sid, mid, messages)
            reservation = course_execution.reserve(adapter, policy, n, cap) if course else None
            emit('call_started', subtask_id=sid, model_id=mid, attempt=attempt + 1)
            try:
                result = invoke()
            except Exception as exc:
                # Delivery may have occurred: no assumption of zero billing.
                result = dict(schema_version='1.0', request_id=request['request_id'], subtask_id=sid,
                              model_id=mid, text=None, input_tokens=None, output_tokens=None,
                              usage_source='unavailable', latency_ms=0, status='failed',
                              error=dict(code='MODEL_API_ERROR', message=f'Adapter raised {type(exc).__name__}; usage unknown'))
            try:
                validate_call(result, request['request_id'], sid, mid)
            except (ContractError, KeyError, TypeError, AttributeError):
                # Malformed response cannot erase the attempted, potentially billed call.
                result = dict(schema_version='1.0', request_id=request['request_id'], subtask_id=sid,
                              model_id=mid, text=None, input_tokens=None, output_tokens=None,
                              usage_source='unavailable', latency_ms=0, status='failed',
                              error=dict(code='MODEL_API_ERROR', message='Invalid LLC response; usage unknown'))
            # Logging errors must not be interpreted as another billed call.
            known = record(result, sid, mid, extra, reservation, budget_guard)
            require(known, '课程回执必须为合法 estimated；生产回执必须为 provider', 'USAGE_UNAVAILABLE')
            require((estimated_spent if course else spent) <= budget, 'Usage exceeded remaining budget', 'BUDGET_EXCEEDED')
            if course:
                require(not course_execution._stopped, '课程累计 token 超过上限', 'BUDGET_EXCEEDED')
                require(result['output_tokens'] <= cap and
                        result['input_tokens'] + result['output_tokens'] <= catalog[mid]['context_window_tokens'],
                        '课程估算 usage 超过生成或上下文上限', 'CONTEXT_TOO_SMALL')
            if result['status'] == 'succeeded':
                return result['text']
            if attempt == policy.max_retries:
                raise ContractError(result['error']['message'], result['error']['code'])

    try:
        require(decision['request_id'] == request['request_id'], 'decision identity mismatch')
        if course:
            validate_course_execution(course_execution, adapter, policy,
                                      planner_started=planner_started, planner_receipts=planner_receipts)
        # Planner costs are sunk even if optimizer rejects the request.
        if not isinstance(planner_receipts, (list, tuple)):
            unknown_planner('Planner receipts must be a list')
            raise ContractError('Invalid planner receipts; actual cost unknown', 'USAGE_UNAVAILABLE')
        if len(planner_receipts) > 1:
            unknown_planner('Multiple planner receipts cannot be attributed to one configured call')
            raise ContractError('Ambiguous planner receipts; inspect LLC log', 'USAGE_UNAVAILABLE')
        if planner_started and not planner_receipts:
            unknown_planner('Planner usage receipt missing')
            raise ContractError('Planner usage receipt missing; actual cost unknown', 'USAGE_UNAVAILABLE')
        for receipt in planner_receipts:
            try:
                validate_call(receipt, request['request_id'], 'PLANNER', receipt['model_id'])
                require(receipt['model_id'] in catalog, 'Planner model missing from catalog')
            except (ContractError, KeyError, TypeError, AttributeError):
                unknown_planner('Invalid planner receipt; cost unknown')
                continue
            record(receipt, receipt['subtask_id'], receipt['model_id'], True)
        require(actual_known or course, 'Unknown planner usage', 'USAGE_UNAVAILABLE')
        require(bool(planner_receipts) == bool(planner_started), 'Planner execution and usage receipts must agree')
        require(not planner_receipts or policy.planner is not None, 'Planner configuration and usage receipts must agree')
        if planner_started:
            require(planner_receipts[0]['model_id'] == policy.planner.model_id, 'Planner model mismatch')
            require(planner_receipts[0]['status'] == 'succeeded', 'Planner call failed', 'MODEL_API_ERROR')
        require(spent <= budget, 'Planner already exceeded budget', 'BUDGET_EXCEEDED')
        if preflight_error:
            raise ContractError(preflight_error['message'], preflight_error['code'])
        require(decision['status'] == 'feasible', 'Optimizer rejected workflow', 'NO_FEASIBLE_PLAN')
        if decision.get('selected_plan') == 'split' and policy.merge:
            require(tokens(merge_cap) and merge_cap > 0, 'LLC must declare and enforce merge_max_output_tokens', 'INVALID_REQUEST')
            require(policy.merge.input_tokens + merge_cap <= catalog[policy.merge.model_id]['context_window_tokens'],
                    'Configured merge cannot fit model context', 'CONTEXT_TOO_SMALL')
        tasks = [task_plan['direct_task']] if decision['selected_plan'] == 'direct' else topological(task_plan['subtasks'])
        assignments = {a['subtask_id']: a['model_id'] for a in decision['assignments']}
        pending = list(tasks)
        require(len(assignments) == len(decision['assignments']) and set(assignments) == {t['subtask_id'] for t in tasks}, 'invalid decision assignments')
        for task in tasks:
            sid = task['subtask_id']
            mid = assignments[sid]
            context = {r: request['original_prompt'] if r == 'original_prompt' else outputs[r[:-7]] for r in task['input_refs']}
            messages = build_messages(task, context)
            outputs[sid] = call(sid, mid, messages, lambda: adapter.call_llm(
                model_id=mid, messages=messages, generation=request['generation'],
                request_id=request['request_id'], subtask_id=sid))
            pending.remove(task)
        if decision['selected_plan'] == 'split' and policy.merge:
            mid = policy.merge.model_id
            # LLC owns the merge prompt and its counting representation too.
            messages = adapter.build_merge_messages(outputs, request['original_prompt'])
            answer = call('MERGE', mid, messages, lambda: adapter.merge_with_llm(
                outputs=outputs, requirements=request['original_prompt'], model_id=mid,
                request_id=request['request_id']), True)
        else:
            depended = {d for t in tasks for d in t['depends_on']}
            answer = '\n\n'.join(outputs[t['subtask_id']] for t in tasks if t['subtask_id'] not in depended)
    except Exception as exc:
        error = dict(code=getattr(exc, 'code', 'MODEL_API_ERROR'),
                     message=str(exc) if isinstance(exc, ContractError) else f'Workflow raised {type(exc).__name__}', stage='runner')
        answer = None
    result = dict(schema_version='1.0', request_id=request['request_id'], status='failed' if error else 'completed',
                  selected_plan=decision.get('selected_plan'), final_answer=answer, execution_trace=trace,
                  actual_overhead_cost_usd=float(overhead) if all(r['actual_cost_usd'] is not None for r in overhead_rows) else None,
                  actual_total_cost_usd=float(spent) if actual_known else None,
                  total_latency_ms=round((perf_counter() - started) * 1000), quality_check_passed=None)
    if overhead_rows:
        result['overhead_trace'] = overhead_rows
    if error:
        result['error'] = error
    return result
