"""Offline test doubles, NOT LY/LLC implementations or real model results."""
from copy import deepcopy
import json
from pathlib import Path
from optimization.src.optimizer.costs import CostPolicy
from optimization.src.service import RunService

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures'


def load(prefix):
    return json.loads(next(FIXTURES.glob(prefix + '*.json')).read_text(encoding='utf-8'))


class MockAdapter:
    merge_max_output_tokens = 1024  # Internal limit contract; actual LLC must enforce it.
    def __init__(self, responses=()):
        self.responses, self.calls = list(responses), []

    def call_llm(self, **kwargs):
        self.calls.append(deepcopy(kwargs))
        result = deepcopy(self.responses.pop(0)) if self.responses else load('07_')
        result.update(request_id=kwargs['request_id'], subtask_id=kwargs['subtask_id'], model_id=kwargs['model_id'])
        return result

    def build_merge_messages(self, outputs, requirements):
        return [{'role': 'user', 'content': json.dumps(outputs, ensure_ascii=False)}]

    def merge_with_llm(self, *, outputs, requirements, model_id, request_id):
        return self.call_llm(model_id=model_id, messages=self.build_merge_messages(outputs, requirements),
                             generation={}, request_id=request_id, subtask_id='MERGE')


def mock_messages(task, context):
    return [{'role': 'user', 'content': task['instruction'] + '\n' + json.dumps(context, ensure_ascii=False)}]


def mock_counter(mid, messages):
    # Deliberately conservative synthetic counter; no claim of actual tokenization.
    return len(json.dumps(messages, ensure_ascii=False).encode('utf-8'))


def mock_service(log_path=None):
    def attach(obj, rid):
        obj['request_id'] = rid
        return obj
    return RunService(analyze=lambda r: attach(load('02_'), r['request_id']),
                      filter_candidates=lambda p: attach(load('04_'), p['request_id']),
                      predict_tokens=lambda p, c, g: attach(load('05_'), p['request_id']),
                      models=load('03_'), adapter=MockAdapter(), build_messages=mock_messages,
                      count_input_tokens=mock_counter, policy=CostPolicy(allow_unknown_quality=True), log_path=log_path)
