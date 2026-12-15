"""Read V1.7's exact file names, without executing received scripts or renaming JSON."""
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
from optimization.src.contracts import ContractError, require, validate_inputs, validate_call
from optimization.src.optimizer.costs import CostPolicy
from optimization.src.optimizer.solver import assign_models, conservative_feasible
from optimization.src.optimizer.plan_selector import choose_execution_plan
from optimization.src.service import RunService

FILES = {
    'request': '01_run_request.json',
    'plan': '02_task_plan_LY.json',
    'models': '03_models_YJR.json',
    'candidates': '04_candidate_matrix_YJR.json',
    'predictions': '05_prediction_matrix_LLC.json',
    'call_input': '06_call_llm_input_SYH.json',
    'success': '07_llm_call_result_success_LLC.json',
    'failure': '08_llm_call_result_failed_LLC.json',
}


def read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, f'{path.name}: duplicate JSON key {key}')
            result[key] = value
        return result
    def nonfinite(value):
        raise ContractError(f'{path.name}: non-finite JSON number {value}')
    def finite_float(value):
        number = float(value)
        require(math.isfinite(number), f'{path.name}: non-finite JSON number')
        return number
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=pairs,
                          parse_constant=nonfinite, parse_float=finite_float)
    except ContractError:
        raise
    except (OSError, UnicodeError, ValueError, OverflowError) as exc:
        raise ContractError(f'{path.name}: cannot read valid UTF-8 JSON ({type(exc).__name__})') from exc


@dataclass
class Handoff:
    data: dict
    hashes: dict

    @classmethod
    def load(cls, directory):
        directory = Path(directory)
        data, hashes = {}, {}
        for key, filename in FILES.items():
            path = directory / filename
            data[key] = read_json(path)
            hashes[filename] = hashlib.sha256(path.read_bytes()).hexdigest()
        bundle = cls(data, hashes)
        bundle.validate()
        return bundle

    def validate(self):
        d = self.data
        try:
            validate_inputs(d['request'], d['plan'], d['candidates'], d['predictions'], d['models'])
            call = d['call_input']
            require(call['request_id'] == d['request']['request_id'], 'call input request_id mismatch')
            expected = {(s, m) for s, mids in d['candidates']['eligible_models'].items() for m in mids}
            require((call['subtask_id'], call['model_id']) in expected, 'call input not an eligible pair')
            require(isinstance(call['messages'], list) and bool(call['messages']), 'messages must be a nonempty list')
            for message in call['messages']:
                require(message['role'] in ('system', 'user', 'assistant', 'tool') and isinstance(message['content'], str), 'invalid call message')
            require(call['generation'] == d['request']['generation'], 'generation mismatch in call sample')
            for key, status in [('success', 'succeeded'), ('failure', 'failed')]:
                response = d[key]
                validate_call(response, call['request_id'], call['subtask_id'], call['model_id'])
                require(response['status'] == status, f'{key} example has incorrect status')
        except ContractError:
            raise
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise ContractError(f'Missing field or invalid handoff shape ({type(exc).__name__})') from exc

    def optimize(self, *, policy=None, is_feasible=conservative_feasible):
        self.validate()
        d = self.data
        return choose_execution_plan(d['request'], assign_models(
            d['plan'], d['candidates'], d['predictions'], d['request']['constraints'], d['models'],
            request=d['request'], policy=policy or CostPolicy(), is_feasible=is_feasible))

    def service(self, *, adapter, build_messages, count_input_tokens, policy=None,
                is_feasible=conservative_feasible, log_path=None):
        # Static handoff replay is deliberately bound to ONE exact RunRequest.
        # Production free-form prompts must use LY.analyze, not this replay entry.
        snapshot = deepcopy(self.data)
        def analyze(request):
            require(request == snapshot['request'], 'Handoff replay requires its exact RunRequest; use LY.analyze for new prompts')
            return deepcopy(snapshot['plan'])
        def candidates(plan):
            require(plan == snapshot['plan'], 'TaskPlan changed after handoff validation')
            return deepcopy(snapshot['candidates'])
        def predict(plan, candidates, settings):
            require(plan == snapshot['plan'] and candidates == snapshot['candidates'] and settings == snapshot['request']['generation'], 'Predictor replay input mismatch')
            return deepcopy(snapshot['predictions'])
        self.validate()
        return RunService(analyze=analyze, filter_candidates=candidates, predict_tokens=predict,
                          models=deepcopy(snapshot['models']), adapter=adapter, build_messages=build_messages,
                          count_input_tokens=count_input_tokens, policy=policy or CostPolicy(),
                          is_feasible=is_feasible, log_path=log_path)
