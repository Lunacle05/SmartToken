import json
from copy import deepcopy
from pathlib import Path
from threading import Lock
from time import perf_counter
from syh.src.contracts import ContractError, validate_request
from syh.src.optimizer.costs import CostPolicy
from syh.src.optimizer.solver import assign_models, conservative_feasible
from syh.src.optimizer.plan_selector import choose_execution_plan
from syh.src.workflow_runner.runner import execute_plan
from syh.src.run_store import MemoryRunStore


class RunService:
    """Inject LY/YJR/LLC functions; never chooses an alternate provider adapter."""
    def __init__(self, *, analyze, filter_candidates, predict_tokens, models, adapter,
                 build_messages, count_input_tokens, policy=None,
                 is_feasible=conservative_feasible, log_path=None, planner_receipts=None, run_store=None):
        self.analyze, self.filter_candidates, self.predict_tokens = analyze, filter_candidates, predict_tokens
        self.models, self.adapter = models, adapter
        self.build_messages, self.count_input_tokens = build_messages, count_input_tokens
        self.policy, self.is_feasible = policy or CostPolicy(), is_feasible
        self.log_path, self.planner_receipts = log_path, planner_receipts
        self.lock = Lock()
        self.last_decision = None
        self.run_store = run_store if run_store is not None else MemoryRunStore()

    def audit(self, row):
        if self.log_path:
            path = Path(self.log_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            with self.lock, path.open('a', encoding='utf-8') as f:
                f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')

    def run(self, request):
        try:
            validate_request(request)
            cached = self.run_store.claim(request)
            if cached is not None:
                return cached
        except ContractError as exc:
            return dict(schema_version='1.0', request_id=request.get('request_id') if isinstance(request, dict) else None,
                        status='failed', error=dict(code=exc.code, message=str(exc), stage='request'))
        def audit(row):
            self.run_store.append(request['request_id'], row)
            self.audit(row)
        started = perf_counter()
        result = self._execute(request, audit)
        result['total_latency_ms'] = round((perf_counter() - started) * 1000)
        audit(dict(kind='result', **result))
        # A failed persistence write leaves the claim active. Never repeat a call
        # merely because its HTTP response or final database write was lost.
        self.run_store.finish(request['request_id'], result)
        return result

    def _execute(self, request, audit):
        plan, receipts = None, ()
        models, policy = deepcopy(self.models), deepcopy(self.policy)
        try:
            audit(dict(schema_version='1.0', request_id=request['request_id'], kind='catalog_snapshot', models=models))
            def upstream(fn, code, *args):
                try:
                    return fn(*args)
                except ContractError:
                    raise
                except Exception as exc:
                    raise ContractError(f'Upstream raised {type(exc).__name__}', code) from exc
            try:
                plan = upstream(self.analyze, 'INVALID_DAG', request)
            finally:
                if self.planner_receipts:
                    receipts = self.planner_receipts(request)
            candidates = upstream(self.filter_candidates, 'NO_ELIGIBLE_MODEL', plan)
            predictions = upstream(self.predict_tokens, 'PREDICTOR_ERROR', plan, candidates, request['generation'])
            allocations = assign_models(plan, candidates, predictions, request['constraints'], models,
                                        request=request, policy=policy, is_feasible=self.is_feasible)
            decision = choose_execution_plan(request, allocations)
            self.last_decision = decision
            audit(dict(kind='decision', **decision))
            result = execute_plan(request, decision, task_plan=plan, models=models, adapter=self.adapter,
                                  build_messages=self.build_messages, count_input_tokens=self.count_input_tokens,
                                  policy=policy, planner_receipts=receipts, audit=audit, predictions=predictions)
        except Exception as exc:
            error = dict(code=getattr(exc, 'code', 'INVALID_REQUEST'),
                         message=str(exc) if isinstance(exc, ContractError) else f'Pipeline raised {type(exc).__name__}', stage='pipeline')
            decision = dict(request_id=request['request_id'], status='infeasible')
            result = execute_plan(request, decision, task_plan=plan, models=models, adapter=self.adapter,
                                  build_messages=self.build_messages, count_input_tokens=self.count_input_tokens,
                                  policy=policy, planner_receipts=receipts, audit=audit, preflight_error=error)
        return result
