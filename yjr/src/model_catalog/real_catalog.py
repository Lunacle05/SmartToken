"""Frozen online CandidateMatrix plus explicitly separate offline quality audit."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from decimal import Decimal
from syh.src.contracts import require
from syh.src.optimizer.costs import CostPolicy
from yjr.src.model_catalog.catalog import Catalog
from yjr.src.optimizer.constraints import is_feasible as base_feasible
from yjr.src.plan_validation import validate_plan

ROOT = Path(__file__).resolve().parents[2]


class RealCatalog(Catalog):
    def __init__(self, root=ROOT):
        root = Path(root)
        self.rules = json.loads((root/'configs/quality_policy.json').read_text(encoding='utf-8'))
        self.sources = json.loads((root/'configs/model_sources.json').read_text(encoding='utf-8'))
        raw_snapshot = (root/'data/catalog/lmspeed.snapshot.json').read_bytes()
        require(hashlib.sha256(raw_snapshot).hexdigest() == self.rules['evidence_snapshot_sha256'], 'quality snapshot hash mismatch')
        models = json.loads((root/'configs/models.json').read_text(encoding='utf-8'))
        snapshot_map = {s['dimension']: s for s in json.loads(raw_snapshot)}
        require(self.rules['allow_unknown_quality'] is False and self.rules['rated_only'] is True, 'real quality policy must fail closed')
        super().__init__(models, minimum_quality=self.rules['minimum_quality'], allow_unknown_quality=False)
        require(set(self.sources) == {m['model_id'] for m in models}, 'source coverage mismatch')
        for model in models:
            source = self.sources[model['model_id']]
            require(model['quality_source'] == self.rules['source_id'], 'quality source mismatch')
            require(model['callable'] is False, 'unverified catalog cannot enable execution')
            require(source['availability']['status'] == 'unverified', 'availability evidence mismatch')
            for dim, score in model['quality_scores'].items():
                observation = snapshot_map[dim]['records'].get(source['benchmark_slug'])
                require(source['dimensions'][dim]['observation'] == observation, 'quality observation evidence mismatch')
                expected = None
                if observation and observation['rating'] == '正式评级' and observation['score'] is not None and observation['uncertainty_80'] is not None:
                    expected = float(max(Decimal(0), Decimal(str(observation['score']))-Decimal(str(observation['uncertainty_80']))))
                require(score == source['dimensions'][dim]['decision_score'] == expected, 'quality score evidence mismatch')

    def cost_policy(self):
        return CostPolicy(minimum_quality=deepcopy(self.policy['minimum_quality']), allow_unknown_quality=False)

    def is_feasible(self, subtask, model, constraints):
        if model.get('quality_source') != self.rules['source_id']:
            return False, 'QUALITY_SOURCE_MISMATCH'
        require(constraints.get('allow_unknown_quality', False) is False, 'real catalog disallows unknown quality bypass')
        require(constraints.get('minimum_quality', self.policy['minimum_quality']) == self.policy['minimum_quality'], 'quality policy mismatch')
        return base_feasible(subtask, model, dict(constraints, **self.policy))

    def offline_quality_report(self, task_plan):
        """Do not mark a model callable to perform offline scoring.

        This audit is not a CandidateMatrix and is never sent to the online solver.
        Only observed per-dimension quality is tested, without pretending to have
        per-prompt replay records, context counts or executable model access.
        """
        validate_plan(task_plan)
        qualified, excluded = {}, []
        for task in [task_plan['direct_task']] + task_plan['subtasks']:
            sid = task['subtask_id']
            qualified[sid] = []
            for model in self.models:
                reasons = []
                for dim in task['dimensions']:
                    value = model['quality_scores'].get(dim)
                    if value is None:
                        reasons.append(f'{dim}:QUALITY_UNKNOWN')
                    elif value < self.policy['minimum_quality'][dim]:
                        reasons.append(f'{dim}:QUALITY_RULE_FAILED')
                if reasons:
                    excluded.append(dict(subtask_id=sid, model_id=model['model_id'], reasons=reasons))
                else:
                    qualified[sid].append(model['model_id'])
        return dict(request_id=task_plan['request_id'], purpose='offline_quality_reference_only',
                    not_for_execution=True, source_id=self.rules['source_id'],
                    qualified_by_quality=qualified, excluded=excluded)


def filter_candidates(task_plan):
    """Unary signature directly injectable into the existing SYH service."""
    return RealCatalog().filter_candidates(task_plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task-plan', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    plan = json.loads(Path(args.task_plan).read_text(encoding='utf-8'))
    catalog = RealCatalog()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    for name, data in [('CandidateMatrix.json', catalog.filter_candidates(plan)),
                       ('offline_quality_report.json', catalog.offline_quality_report(plan))]:
        (output/name).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('Wrote real-catalog CandidateMatrix and offline quality report; no inference calls.')


if __name__ == '__main__':
    main()
