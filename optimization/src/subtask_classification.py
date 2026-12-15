"""Re-classify each planned subtask with LY's existing eight-head classifier.

A rule-created DAG has no classifier labels by construction. Planning needs
real per-step labels; never copy whole-prompt labels or infer from keywords.
This calls the local LY service only, NOT a model Provider API.
"""
from copy import deepcopy


def enrich_subtask_dimensions(request, plan, ly_client):
    revised = deepcopy(plan)
    diagnostics = {'classification_source':'ly_eight_head_per_subtask',
                   'classified_subtasks':[], 'unclassified_subtasks':[]}
    for task in revised.get('subtasks', []):
        child_request = deepcopy(request)
        child_request['request_id'] = (request['request_id'][:64] + '-ly-' + task['subtask_id'])
        child_request['original_prompt'] = task['instruction']
        child_request['constraints']['allow_split'] = False
        child_request['constraints']['max_subtasks'] = 1
        try:
            child = ly_client.analyze(child_request)['direct_task']
            dims = child['dimensions']
            conf = child.get('dimension_confidence', {})
            if not isinstance(dims, list) or not isinstance(conf, dict):
                raise ValueError('invalid LY dimension output')
            task['dimensions'] = list(dims)
            task['dimension_confidence'] = deepcopy(conf)
            diagnostics['classified_subtasks'].append(task['subtask_id'])
        except Exception:
            # No invented labels or fallbacks; result remains explicitly
            # unclassified and routing quality is provisional.
            task['dimensions'] = []
            task['dimension_confidence'] = {}
            diagnostics['unclassified_subtasks'].append(task['subtask_id'])
    return revised, diagnostics
