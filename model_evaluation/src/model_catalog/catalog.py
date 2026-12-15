"""Explicit catalog binding: pass Catalog.filter_candidates directly to RunService."""
import json
from copy import deepcopy
from pathlib import Path
from optimization.src.contracts import DIMENSIONS, number, validate_models, require, tokens
from model_evaluation.src.plan_validation import validate_plan
from model_evaluation.src.optimizer.constraints import is_feasible


class Catalog:
    def __init__(self, models, *, minimum_quality=None, allow_unknown_quality=False,
                 token_reservations=None):
        validate_models(models)
        self.models = deepcopy(models)
        self.policy = dict(minimum_quality=deepcopy({} if minimum_quality is None else minimum_quality),
                           allow_unknown_quality=allow_unknown_quality)
        # Internal per (task, model) complete-input/output-cap reservation, supplied
        # by LLC/integrator. No token heuristic or new TaskPlan fields.
        self.reservations = deepcopy({} if token_reservations is None else token_reservations)
        require(isinstance(self.reservations, dict), 'token reservations must be a mapping')
        require(all(isinstance(k, tuple) and len(k) == 2 and isinstance(v, (tuple, list))
                    and len(v) == 2 and all(tokens(n) for n in v)
                    for k, v in self.reservations.items()), 'invalid token reservations')
        # Validate policy even for empty plans/catalogs.
        require(type(allow_unknown_quality) is bool, 'invalid unknown quality flag')
        require(isinstance(self.policy['minimum_quality'], dict)
                and set(self.policy['minimum_quality']) <= DIMENSIONS
                and all(number(v) for v in self.policy['minimum_quality'].values()), 'invalid quality thresholds')

    @classmethod
    def load(cls, path, **kwargs):
        return cls(json.loads(Path(path).read_text(encoding='utf-8')), **kwargs)

    def filter_candidates(self, task_plan):
        validate_plan(task_plan)
        eligible, rejected = {}, []
        for task in [task_plan['direct_task']] + task_plan['subtasks']:
            sid = task['subtask_id']
            eligible[sid] = []
            for model in self.models:
                mid = model['model_id']
                ok, reason = self.is_feasible(task, model, self.policy)
                reserve = self.reservations.get((sid, mid))
                if ok and (model['context_window_tokens'] == 0 or
                           (reserve is not None and sum(reserve) > model['context_window_tokens'])):
                    ok, reason = False, 'CONTEXT_TOO_SMALL'
                if ok:
                    eligible[sid].append(mid)
                else:
                    rejected.append(dict(subtask_id=sid, model_id=mid, reason_code=reason))
        return dict(schema_version='1.0', request_id=task_plan['request_id'],
                    eligible_models=eligible, rejected=rejected)

    def is_feasible(self, subtask, model, constraints):
        return is_feasible(subtask, model, constraints)


def filter_candidates(task_plan, *, catalog=None):
    """Default to reviewed real data; explicit Catalog injection remains supported."""
    if catalog is None:
        from model_evaluation.src.model_catalog.real_catalog import RealCatalog
        catalog = RealCatalog()
    return catalog.filter_candidates(task_plan)
