import json
from copy import deepcopy
from pathlib import Path
from threading import Lock
from time import perf_counter
from decimal import Decimal
from optimization.src.contracts import ContractError, require, validate_request, validate_models
from optimization.src.optimizer.costs import CostPolicy, validate_policy, overhead_feasible, usd
from optimization.src.optimizer.solver import assign_models, conservative_feasible
from optimization.src.optimizer.plan_selector import choose_execution_plan
from optimization.src.optimizer.routes import rank_routes
from optimization.src.workflow_runner.runner import execute_plan
from optimization.src.run_store import MemoryRunStore
from optimization.src.execution_view import metadata_tag
from optimization.src.course_execution import validate_course_execution


class RunService:
    """Inject LY/YJR/LLC functions; never chooses an alternate provider adapter."""
    def __init__(self, *, analyze, filter_candidates, predict_tokens, models, adapter,
                 build_messages, count_input_tokens, policy=None,
                 is_feasible=conservative_feasible, log_path=None, planner_receipts=None, run_store=None,
                 capture_pipeline=False, pipeline_source=None, course_execution=None):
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
        self.course_execution = course_execution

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
        if getattr(self, 'planning_only', False):
            from optimization.src.planning_allocator import build_planning_routes
            pool = getattr(self, 'reference_model_pool', None)
            require(bool(pool), 'Planning-only mode requires the YJR catalog',
                    'PLANNING_CATALOG_EMPTY')
            # Request the full DIRECT + DAG LLC baseline for the already
            # available tokenizer/model. This is LOCAL prediction only; never
            # filter by provider API availability and never call_llm().
            baseline_id = getattr(self, 'planning_baseline_model_id', None)
            matrix_ids = getattr(self, 'planning_model_ids', None)
            if matrix_ids is not None:
                require(isinstance(matrix_ids,list) and len(matrix_ids)==len(set(matrix_ids))
                        and set(matrix_ids)=={m['model_id'] for m in pool},
                        'Prediction identities must exactly match historical registry','PREDICTION_IDENTITY_MISMATCH')
            elif baseline_id is None:
                require(bool(self.models), 'No local token baseline model configured',
                        'PLANNING_BASELINE_MISSING')
                baseline_id = self.models[0]['model_id']
            require(matrix_ids is not None or (isinstance(baseline_id, str) and bool(baseline_id.strip())),
                    'Invalid local token baseline model', 'PLANNING_BASELINE_INVALID')
            token_candidates = dict(schema_version='1.0', request_id=request['request_id'],
                                    eligible_models={t['subtask_id']:list(matrix_ids) if matrix_ids is not None else [baseline_id]
                                        for t in [plan['direct_task'], *plan['subtasks']]},
                                    rejected=[])
            baseline = self.predict_tokens(deepcopy(plan), token_candidates,
                                           deepcopy(request['generation']))
            result = build_planning_routes(request, plan, baseline, pool,
                                           baseline_model_id=None if matrix_ids is not None else baseline_id)
            if matrix_ids is not None:
                result['prediction_diagnostics']=deepcopy(baseline.get('diagnostics') or {})
            diagnostics = getattr(self, 'planning_diagnostics', None)
            if callable(diagnostics):
                result['planning_diagnostics'] = diagnostics(request['request_id'])
            return result
        require(request['constraints']['budget_usd'] is not None and
                request['generation']['max_output_tokens'] is not None,
                'Automatic forecasts are supported by planning-only mode; paid execution requires explicit limits',
                'EXECUTION_LIMITS_REQUIRED')
        candidates = self.filter_candidates(deepcopy(plan))
        predictions = self.predict_tokens(deepcopy(plan), deepcopy(candidates), deepcopy(request['generation']))
        result = rank_routes(request, plan, candidates, predictions, models,
                             policy=policy, is_feasible=self.is_feasible)
        # Prices from a research catalogue are read-only metadata. The route
        # solver still uses only self.models with real adapters and predictions.
        if getattr(self, 'reference_model_pool', None):
            from optimization.src.reference_quotes import build_reference_quotes
            result['reference_model_pool'] = deepcopy(self.reference_model_pool)
            result['reference_quote_comparison'] = build_reference_quotes(
                result, self.reference_model_pool,
                budget_usd=request['constraints']['budget_usd'],
                generation_cap=request['generation']['max_output_tokens'])
        diagnostics = getattr(self, 'planning_diagnostics', None)
        if callable(diagnostics):
            result['planning_diagnostics'] = diagnostics(request['request_id'])
        return result

    def run(self, request):
        if getattr(self, 'planning_only', False):
            return dict(schema_version='1.0',
                        request_id=request.get('request_id') if isinstance(request, dict) else None,
                        status='failed',
                        error=dict(code='PLANNING_ONLY_NO_EXECUTION',
                                   message='This SmartToken service produces plans only',
                                   stage='policy'))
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
        # 展示来源在 claim 后、任何上游调用前固化；旧服务不推断为 Real。
        mode = getattr(self, 'execution_mode', 'unspecified')
        provenance = getattr(self, 'usage_provenance', 'unspecified')
        if self.course_execution is not None:
            mode, provenance = 'course_mock', 'estimated'
        audit(dict(schema_version='1.0', request_id=request['request_id'],
                   kind='execution_metadata', metadata_version='1.0',
                   mode=mode if mode in ('real_execution', 'course_mock', 'mock', 'simulation_only', 'unspecified') else 'unspecified',
                   source=dict(planner=metadata_tag(getattr(self, 'pipeline_source', None)),
                               usage_provenance=provenance if provenance in ('provider', 'mock', 'estimated', 'unavailable', 'unspecified') else 'unspecified')))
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
            if self.course_execution is not None:
                validate_course_execution(self.course_execution, self.adapter, policy)
                require(self.planner_receipts is None, '课程执行禁止 planner 回执回调')
        except ContractError as exc:
            error = dict(code=exc.code, message=str(exc), stage='configuration')
            return execute_plan(request, dict(request_id=request['request_id'], status='infeasible'),
                                task_plan=None, models=[], adapter=self.adapter,
                                build_messages=self.build_messages, count_input_tokens=self.count_input_tokens,
                                policy=CostPolicy(), audit=audit, preflight_error=error, planner_started=False,
                                course_execution=self.course_execution)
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
                diagnostics = getattr(self, 'planning_diagnostics', None)
                if callable(diagnostics):
                    audit(dict(schema_version='1.0',request_id=request['request_id'],
                               kind='planning_diagnostics', details=diagnostics(request['request_id'])))
            candidates = upstream(self.filter_candidates, 'NO_ELIGIBLE_MODEL', deepcopy(plan))
            if self.capture_pipeline:
                audit(dict(schema_version='1.0', request_id=request['request_id'],
                           kind='candidate_matrix', candidate_matrix=deepcopy(candidates)))
            predictions = upstream(self.predict_tokens, 'PREDICTOR_ERROR', deepcopy(plan), deepcopy(candidates), deepcopy(request['generation']))
            audit(dict(schema_version='1.0', request_id=request['request_id'],
                       kind='prediction_metadata', metadata_version='1.0',
                       predictor=metadata_tag(predictions.get('predictor_version') if isinstance(predictions, dict) else None)))
            if self.capture_pipeline:
                audit(dict(schema_version='1.0', request_id=request['request_id'],
                           kind='prediction_matrix', prediction_matrix=deepcopy(predictions)))
            allocations = assign_models(plan, candidates, predictions, request['constraints'], models,
                                        request=request, policy=policy, is_feasible=self.is_feasible)
            decision = choose_execution_plan(request, allocations, task_plan=plan)
            self.last_decision = decision
            audit(dict(kind='decision', **decision))
            result = execute_plan(request, decision, task_plan=plan, models=models, adapter=self.adapter,
                                  build_messages=self.build_messages, count_input_tokens=self.count_input_tokens,
                                  policy=policy, planner_receipts=receipts, audit=audit, predictions=predictions,
                                  planner_started=planner_started, course_execution=self.course_execution)
        except Exception as exc:
            error = dict(code=getattr(exc, 'code', 'INVALID_REQUEST'),
                         message=str(exc) if isinstance(exc, ContractError) else f'Pipeline raised {type(exc).__name__}', stage='pipeline')
            decision = dict(request_id=request['request_id'], status='infeasible')
            result = execute_plan(request, decision, task_plan=plan, models=models, adapter=self.adapter,
                                  build_messages=self.build_messages, count_input_tokens=self.count_input_tokens,
                                  policy=policy, planner_receipts=receipts, audit=audit, preflight_error=error,
                                  planner_started=planner_started, course_execution=self.course_execution)
        return result
