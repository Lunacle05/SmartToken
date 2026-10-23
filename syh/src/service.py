import json
from pathlib import Path
from threading import Lock
from syh.src.contracts import ContractError, validate_request
from syh.src.optimizer.costs import CostPolicy
from syh.src.optimizer.solver import assign_models, conservative_feasible
from syh.src.optimizer.plan_selector import choose_execution_plan
from syh.src.workflow_runner.runner import execute_plan


class RunService:
    """Inject LY/YJR/LLC functions; never chooses an alternate provider adapter."""
    def __init__(self, *, analyze, filter_candidates, predict_tokens, models, adapter,
                 build_messages, count_input_tokens, policy=None,
                 is_feasible=conservative_feasible, log_path=None, planner_receipts=None):
        self.analyze, self.filter_candidates, self.predict_tokens = analyze, filter_candidates, predict_tokens
        self.models, self.adapter = models, adapter
        self.build_messages, self.count_input_tokens = build_messages, count_input_tokens
        self.policy, self.is_feasible = policy or CostPolicy(), is_feasible
        self.log_path, self.planner_receipts = log_path, planner_receipts
        self.lock = Lock()
        self.last_decision = None

    def audit(self, row):
        if self.log_path:
            path = Path(self.log_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            with self.lock, path.open('a', encoding='utf-8') as f:
                f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')

    def run(self, request):
        try:
            validate_request(request)
            def upstream(fn, code, *args):
                try:
                    return fn(*args)
                except ContractError:
                    raise
                except Exception as exc:
                    raise ContractError(f'Upstream raised {type(exc).__name__}', code) from exc
            plan = upstream(self.analyze, 'INVALID_DAG', request)
            candidates = upstream(self.filter_candidates, 'NO_ELIGIBLE_MODEL', plan)
            predictions = upstream(self.predict_tokens, 'PREDICTOR_ERROR', plan, candidates, request['generation'])
            allocations = assign_models(plan, candidates, predictions, request['constraints'], self.models,
                                        request=request, policy=self.policy, is_feasible=self.is_feasible)
            decision = choose_execution_plan(request, allocations)
            self.last_decision = decision
            self.audit(dict(kind='decision', **decision))
            result = execute_plan(request, decision, task_plan=plan, models=self.models, adapter=self.adapter,
                                  build_messages=self.build_messages, count_input_tokens=self.count_input_tokens,
                                  policy=self.policy, planner_receipts=self.planner_receipts(request) if self.planner_receipts else (), audit=self.audit)
        except (ContractError, KeyError, TypeError, AttributeError) as exc:
            result = dict(schema_version='1.0', request_id=request.get('request_id') if isinstance(request, dict) else None, status='failed',
                          error=dict(code=getattr(exc, 'code', 'INVALID_REQUEST'), message=str(exc), stage='pipeline'))
        self.audit(dict(kind='result', **result))
        return result
