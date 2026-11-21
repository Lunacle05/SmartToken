import json
from copy import deepcopy
from pathlib import Path
from threading import Lock
from time import perf_counter
from decimal import Decimal
from syh.src.contracts import ContractError, require, validate_request, validate_models
from syh.src.optimizer.costs import CostPolicy, validate_policy, overhead_feasible, usd
from syh.src.optimizer.solver import assign_models, conservative_feasible
from syh.src.optimizer.plan_selector import choose_execution_plan
from syh.src.optimizer.routes import rank_routes
from syh.src.workflow_runner.runner import execute_plan
from syh.src.run_store import MemoryRunStore


class RunService:
    """Inject LY/YJR/LLC functions; never chooses an alternate provider adapter."""
    def __init__(self, *, analyze, filter_candidates, predict_tokens, models, adapter,
                 build_messages, count_input_tokens, policy=None,
                 is_feasible=conservative_feasible, log_path=None, planner_receipts=None, run_store=None,
                 capture_pipeline=False, pipeline_source=None):
        self.analyze, self.filter_candidates, self.predict_tokens = analyze, filter_candidates, predict_tokens
        self.models, self.adapter = models, adapter
        self.build_messages, self.count_input_tokens = build_messages, count_input_tokens
        self.policy, self.is_feasible = policy or CostPolicy(), is_feasible
        self.log_path, self.planner_receipts = log_path, planner_receipts
        self.lock = Lock()
        self.last_decision = None
        self.run_store = run_store if run_store is not None else MemoryRunStore()
        self.capture_pipeline = bool(capture_pipeline)
        self.pipeline_source = pipeline_source if capture_pipeline else None

    def audit(self, row):
        if self.log_path:
            path = Path(self.log_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            with self.lock, path.open('a', encoding='utf-8') as f:
                f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')

    def preview_routes(self, request):
        """Read-only local ML/DL preview. Never starts a paid planner or runner."""
        validate_request(request)
        request, models, policy = deepcopy(request), deepcopy(self.models), deepcopy(self.policy)
        validate_models(models)
        validate_policy(policy, models)
        require(policy.planner is None, 'Paid planner requires audited run; preview is disabled',
                'PREVIEW_REQUIRES_LOCAL_PLANNER')
        plan = self.analyze(deepcopy(request))
        candidates = self.filter_candidates(deepcopy(plan))
        predictions = self.predict_tokens(deepcopy(plan), deepcopy(candidates), deepcopy(request['generation']))
        return rank_routes(request, plan, candidates, predictions, models,
                           policy=policy, is_feasible=self.is_feasible)

    def run(self, request):
        try:
            validate_request(request)
            request = deepcopy(request)
            cached = self.run_store.claim(request)
            if cached is not None:
                return cached
        except ContractError as exc:
            return dict(schema_version='1.0', request_id=request.get('request_id') if isinstance(request, dict) else None,
                        status='failed', error=dict(code=exc.code, message=str(exc), stage='request'))
        audit_error = None
        def audit(row):
            nonlocal audit_error
            if audit_error is not None:
                raise audit_error
            try:
                self.run_store.append(request['request_id'], row)
                self.audit(row)
            except Exception as exc:
                # Runner catches ordinary pipeline errors to retain receipts.
                # A journal failure must still escape run(): a later successful
                # final write cannot repair a missing event or certify the run.
                audit_error = exc
                raise
        started = perf_counter()
        result = self._execute(request, audit)
        if audit_error is not None:
            raise audit_error
        result['total_latency_ms'] = round((perf_counter() - started) * 1000)
        audit(dict(kind='result', **result))
        # A failed persistence write leaves the claim active. Never repeat a call
        # merely because its HTTP response or final database write was lost.
        self.run_store.finish(request['request_id'], result)
        return result

    def _execute(self, request, audit):
        plan, receipts = None, ()
        models, policy = deepcopy(self.models), deepcopy(self.policy)
        planner_started = False
        # Reject invalid configuration before analyze(), which can itself incur
        # a planner bill. There are no receipts or charges on this path.
        try:
            validate_models(models)
            validate_policy(policy, models)
        except ContractError as exc:
            error = dict(code=exc.code, message=str(exc), stage='configuration')
            return execute_plan(request, dict(request_id=request['request_id'], status='infeasible'),
                                task_plan=None, models=[], adapter=self.adapter,
                                build_messages=self.build_messages, count_input_tokens=self.count_input_tokens,
                                policy=CostPolicy(), audit=audit, preflight_error=error, planner_started=False)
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
                if policy.planner:
                    catalog = {m['model_id']: m for m in models}
                    require(overhead_feasible(policy.planner, catalog), 'Planner unavailable or exceeds model context', 'NO_FEASIBLE_PLAN')
                    require(usd(policy.planner.input_tokens, policy.planner.output_tokens, catalog[policy.planner.model_id]) <=
                            Decimal(str(request['constraints']['budget_usd'])), 'Insufficient budget for planner', 'BUDGET_EXCEEDED')
                    audit(dict(schema_version='1.0', request_id=request['request_id'], kind='call_started',
                               subtask_id='PLANNER', model_id=policy.planner.model_id, attempt=1))
                    planner_started = True
                plan = upstream(self.analyze, 'INVALID_DAG', deepcopy(request))
            finally:
                if self.planner_receipts and (planner_started or policy.planner is None):
                    receipts = self.planner_receipts(deepcopy(request))
            if self.capture_pipeline:
                audit(dict(schema_version='1.0', request_id=request['request_id'],
                           kind='task_plan', task_plan=deepcopy(plan)))
            candidates = upstream(self.filter_candidates, 'NO_ELIGIBLE_MODEL', deepcopy(plan))
            if self.capture_pipeline:
                audit(dict(schema_version='1.0', request_id=request['request_id'],
                           kind='candidate_matrix', candidate_matrix=deepcopy(candidates)))
            predictions = upstream(self.predict_tokens, 'PREDICTOR_ERROR', deepcopy(plan), deepcopy(candidates), deepcopy(request['generation']))
            if self.capture_pipeline:
                audit(dict(schema_version='1.0', request_id=request['request_id'],
                           kind='prediction_matrix', prediction_matrix=deepcopy(predictions)))
            allocations = assign_models(plan, candidates, predictions, request['constraints'], models,
                                        request=request, policy=policy, is_feasible=self.is_feasible)
            decision = choose_execution_plan(request, allocations)
            self.last_decision = decision
            audit(dict(kind='decision', **decision))
            result = execute_plan(request, decision, task_plan=plan, models=models, adapter=self.adapter,
                                  build_messages=self.build_messages, count_input_tokens=self.count_input_tokens,
                                  policy=policy, planner_receipts=receipts, audit=audit, predictions=predictions,
                                  planner_started=planner_started)
        except Exception as exc:
            error = dict(code=getattr(exc, 'code', 'INVALID_REQUEST'),
                         message=str(exc) if isinstance(exc, ContractError) else f'Pipeline raised {type(exc).__name__}', stage='pipeline')
            decision = dict(request_id=request['request_id'], status='infeasible')
            result = execute_plan(request, decision, task_plan=plan, models=models, adapter=self.adapter,
                                  build_messages=self.build_messages, count_input_tokens=self.count_input_tokens,
                                  policy=policy, planner_receipts=receipts, audit=audit, preflight_error=error,
                                  planner_started=planner_started)
        return result
