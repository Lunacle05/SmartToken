"""ML-first TaskPlan safeguard for unambiguous Chinese multi-step instructions.

Only a narrow, fully specified order is expanded when LY returned DIRECT.
This is a *rule fallback*, never an ML prediction or a new eight-dimensional label.
The original LY TaskPlan V1.0 envelope and Direct option are preserved.
"""
from __future__ import annotations

from copy import deepcopy
import re
from optimization.src.contracts import topological


_START = re.compile(r'^\s*(?:请|请你)?先(?P<first>[^,，;；。]{2,240})[,，;；]\s*(?P<middle>.+)$', re.S)
_END = re.compile(r'^(?P<middle>.+?)[,，;；]\s*(?:最后|最终)(?P<last>[^,，;；。]{2,300})[。.!！\s]*$', re.S)
_MIDDLE = re.compile(r'^(?:再|然后)(?:分别)?(?P<actions>[^。]+)$', re.S)
_BRANCH = re.compile(r'[、]|\s+和\s+')


def explicit_workflow_parts(prompt: str):
    """Return verified (first, middle actions, last), or None; no loose keywords."""
    if not isinstance(prompt, str) or len(prompt) > 4000:
        return None
    start = _START.fullmatch(prompt.strip())
    if not start:
        return None
    end = _END.fullmatch(start.group('middle'))
    if not end:
        return None
    raw_mid = end.group('middle').strip()
    matched = _MIDDLE.fullmatch(raw_mid)
    if not matched:
        return None
    raw_actions = matched.group('actions').strip()
    # Commas inside the middle portion are ambiguous; never guess their DAG.
    if any(p in raw_actions for p in ',，;；'):
        return None
    actions = [p.strip() for p in _BRANCH.split(raw_actions)]
    if not 1 <= len(actions) <= 2 or any(not 2 <= len(s) <= 240 for s in actions):
        return None
    first, last = start.group('first').strip(), end.group('last').strip()
    if not (first and last) or len({first, *actions, last}) != len(actions) + 2:
        return None
    return first, actions, last


def use_explicit_split(request, plan):
    return (bool(plan.get('subtasks')) and request['constraints'].get('allow_split') is True
            and explicit_workflow_parts(request.get('original_prompt', '')) is not None)


def upgrade_explicit_direct(request, ml_plan):
    """Run *after* LY health/check/schema validation, before YJR and LLC.

    Returns (plan, diagnostics), with unchanged frozen task fields, no invented
    per-step classifier labels, and no changes if ML has already split.
    """
    info = {'source': 'ly_ml', 'rule_fallback_applied': False, 'reason': 'LY result preserved'}
    if ml_plan.get('subtasks'):
        return ml_plan, info
    if not request['constraints'].get('allow_split'):
        return ml_plan, info
    parts = explicit_workflow_parts(request.get('original_prompt', ''))
    if parts is None:
        return ml_plan, info
    first, actions, last = parts
    count = 2 + len(actions)
    limit = request['constraints'].get('max_subtasks', 0)
    if limit is not None and limit < count:
        return ml_plan, info
    instructions = [first, *actions, last]
    def node(index, instruction, deps):
        return {'subtask_id': f'T{index+1}', 'instruction': instruction,
                'dimensions': [], 'dimension_confidence': {},
                'depends_on': deps,
                'input_refs': ['original_prompt'] + [f'{d}.output' for d in deps],
                'output_type': 'text'}
    tasks = [node(0, first, [])]
    tasks.extend(node(i+1, text, ['T1']) for i, text in enumerate(actions))
    parents = [f'T{i+2}' for i in range(len(actions))]
    tasks.append(node(len(actions)+1, last, parents))
    topological(tasks)
    out = deepcopy(ml_plan)
    out['subtasks'] = tasks
    return out, {'source': 'ml_first_explicit_rule_fallback',
                 'rule_fallback_applied': True,
                 'reason': 'LY returned Direct; explicit first/parallel/final structure recovered',
                 'task_count': count,
                 'quality_note': 'Rule-generated steps are not individually eight-head classified'}
