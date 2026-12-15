"""Executable candidate filtering and theoretical comparison from a reviewed catalog."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from decimal import Decimal
from optimization.src.contracts import require
from optimization.src.optimizer.costs import CostPolicy
from optimization.src.optimizer.dimension_policy import quality_dimensions
from model_evaluation.src.model_catalog.catalog import Catalog
from model_evaluation.src.optimizer.constraints import is_feasible as base_feasible
from model_evaluation.src.plan_validation import validate_plan

ROOT = Path(__file__).resolve().parents[2]


class RealCatalog(Catalog):
    def __init__(self, root=ROOT):
        root = Path(root)
        self.rules = json.loads((root/'configs/quality_policy.json').read_text(encoding='utf-8'))
        self.sources = json.loads((root/'configs/model_sources.json').read_text(encoding='utf-8'))
        require(self.rules.get('routing_nonblocking_dimensions') == ['instruction_following'],
                'nonblocking routing policy must match shared quality dimension policy')
        raw_snapshot = (root/'data/catalog/lmspeed.snapshot.json').read_bytes()
        expected = self.rules['evidence_snapshot_sha256']
        self.snapshot_verified_by_eol_reconstruction = False
        if hashlib.sha256(raw_snapshot).hexdigest() != expected:
            # CRLF-normalized frozen artifact was checked out with LF endings.
            # Only exact SHA256 recovery of the recorded bytes is accepted;
            # changed scores/metadata are still rejected.
            require(b'\r' not in raw_snapshot, 'quality snapshot hash mismatch')
            canonical = raw_snapshot.replace(b'\n', b'\r\n')
            require(canonical != raw_snapshot and hashlib.sha256(canonical).hexdigest() == expected,
                    'quality snapshot hash mismatch')
            self.snapshot_verified_by_eol_reconstruction = True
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

    def _quality_issues(self, task, model):
        for dimension in quality_dimensions(task):
            score = model['quality_scores'].get(dimension)
            threshold = self.policy['minimum_quality'].get(dimension)
            if score is None or threshold is None:
                yield dimension, 'QUALITY_UNKNOWN'
            elif score < threshold:
                yield dimension, 'QUALITY_RULE_FAILED'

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
                reasons = [f'{dimension}:{reason}' for dimension, reason in self._quality_issues(task, model)]
                if reasons:
                    excluded.append(dict(subtask_id=sid, model_id=model['model_id'], reasons=reasons))
                else:
                    qualified[sid].append(model['model_id'])
        return dict(request_id=task_plan['request_id'], purpose='offline_quality_reference_only',
                    not_for_execution=True, source_id=self.rules['source_id'],
                    qualified_by_quality=qualified, excluded=excluded)

    def theoretical_candidate_matrix(self, task_plan):
        """Compare declared capabilities and evidence independently of runtime access."""
        validate_plan(task_plan)
        tasks = {}
        for task in [task_plan['direct_task']] + task_plan['subtasks']:
            dimensions = task['dimensions']
            rows = []
            for model in self.models:
                excluded, pending = [], []
                modalities = set(model['input_modalities'])
                if 'text' not in modalities:
                    excluded.append('UNSUPPORTED_TEXT_INPUT')
                if 'multimodal' in dimensions:
                    if modalities - {'text'}:
                        pending.append('MODALITY_REQUIREMENT_UNSPECIFIED')
                    else:
                        excluded.append('UNSUPPORTED_MODALITY')
                if 'agents' in dimensions and not model['supports_tools']:
                    excluded.append('UNSUPPORTED_TOOLS')
                if model['context_window_tokens'] == 0:
                    excluded.append('CONTEXT_TOO_SMALL')
                for dimension, reason in self._quality_issues(task, model):
                    if reason == 'QUALITY_UNKNOWN':
                        pending.append(f'{dimension}:{reason}')
                    else:
                        excluded.append(f'{dimension}:{reason}')
                status = 'qualified'
                if excluded:
                    status = 'excluded'
                elif pending:
                    status = 'provisional'
                rows.append(dict(model_id=model['model_id'], status=status,
                                 exclusion_reasons=excluded, pending_reasons=pending,
                                 quality_scores={d: model['quality_scores'].get(d) for d in dimensions},
                                 context_window_tokens=model['context_window_tokens'],
                                 pricing=model['pricing'].copy(), price_date=model['price_date']))
            tasks[task['subtask_id']] = dict(required_dimensions=dimensions.copy(), models=rows)
        return dict(request_id=task_plan['request_id'], purpose='theoretical_candidate_analysis',
                    source_id=self.rules['source_id'], minimum_quality=self.policy['minimum_quality'].copy(),
                    context_assessment='catalog_window_only', tasks=tasks)


def filter_candidates(task_plan):
    """Unary signature directly injectable into the existing SYH service."""
    return RealCatalog().filter_candidates(task_plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task-plan', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--theoretical', action='store_true', help='Write the theoretical comparison matrix')
    args = parser.parse_args()
    plan = json.loads(Path(args.task_plan).read_text(encoding='utf-8'))
    catalog = RealCatalog()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    if args.theoretical:
        matrix = catalog.theoretical_candidate_matrix(plan)
        (output/'CandidateMatrix.theoretical.json').write_text(
            json.dumps(matrix, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        print('Wrote CandidateMatrix.theoretical.json.')
        return
    for name, data in [('CandidateMatrix.json', catalog.filter_candidates(plan)),
                       ('offline_quality_report.json', catalog.offline_quality_report(plan))]:
        (output/name).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('Wrote real-catalog CandidateMatrix and offline quality report; no inference calls.')


if __name__ == '__main__':
    main()
