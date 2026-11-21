"""Bind the deployed LLC ML/DL and local Ollama to the existing SYH service."""
from pathlib import Path
from threading import Lock
import hashlib
import json
import os
import sys

from syh.src.contracts import ContractError
from syh.src.optimizer.costs import CostPolicy
from syh.src.service import RunService
from yjr.src.model_catalog.catalog import Catalog
from yjr.src.optimizer.constraints import is_feasible


def create_service():
    root = Path(__file__).resolve().parents[1]
    llc_root = Path(os.environ.get('SMARTTOKEN_LLC_ROOT',
                    str(root if (root/'pipeline.py').is_file() else root/'llc'))).resolve()
    if str(llc_root) not in sys.path:
        sys.path.insert(0, str(llc_root))
    from pipeline import PredictionPipeline
    from llm.adapter import OllamaAdapter, base_prompt, build_messages, messages_for_prompt
    from transformers import AutoTokenizer

    tokenizer_path = os.environ['SMARTTOKEN_QWEN_TOKENIZER']
    if os.environ.get('LLM_MODEL', 'qwen3:8b') != 'qwen3:8b':
        raise ValueError('Review prediction/deployment ID mapping for this model first')
    manifest = json.loads((llc_root/'artifacts/qwen-tokenizer-manifest.json').read_text(encoding='utf-8'))
    for name, expected in manifest['files'].items():
        if hashlib.sha256((Path(tokenizer_path)/name).read_bytes()).hexdigest() != expected:
            raise ValueError('Qwen tokenizer hash mismatch')
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    adapter = OllamaAdapter(os.environ.get('SMARTTOKEN_OLLAMA_URL', 'http://127.0.0.1:11434'),
                            os.environ.get('LLM_MODEL', 'qwen3:8b'), tokenizer)
    pipeline = PredictionPipeline.load(mode='ml', device='cpu',
                                       encoder_path=os.environ.get('SMARTTOKEN_ENCODER_PATH'))
    if adapter.model_id not in pipeline.model_ids:
        raise ValueError('Deployed model has no trained output-token predictor')
    allow_unknown = os.environ.get('SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY', '0')
    if allow_unknown not in ('0', '1'):
        raise ValueError('Invalid integration quality flag')
    # Local Ollama has no per-token API invoice. GPU rental is a separate cost.
    models = [dict(model_id=adapter.model_id, provider='local_ollama', callable=True,
                   input_modalities=['text'], context_window_tokens=8192, supports_tools=False,
                   pricing=dict(input_usd_per_1m=0, output_usd_per_1m=0),
                   quality_scores={}, quality_source=None, price_date='2026-11-18')]
    policy = CostPolicy(input_includes_context=False, allow_unknown_quality=allow_unknown == '1')
    catalog = Catalog(models, allow_unknown_quality=policy.allow_unknown_quality)
    lock = Lock()

    def analyze(request):
        with lock:
            analysis = pipeline.planner.analyze(request)
        if analysis['audit']['status'] != 'ok' or analysis['audit'].get('llm_calls'):
            raise ContractError('ML plan needs review', 'REVIEW_REQUIRED')
        return analysis['plan']

    def predict(plan, candidates, generation):
        rows = []
        original = plan['direct_task']['instruction']
        for task in [plan['direct_task']] + plan['subtasks']:
            sid = task['subtask_id']
            mids = candidates['eligible_models'][sid]
            if not mids:
                continue
            # Forecast from the available instruction. Future output is unknown.
            # SYH adds dependency-token estimates for optimization and reserves
            # each parent's generation cap before execution.
            text = base_prompt(task, original)
            with lock:
                estimates = pipeline.predictor.predict(text, mids,
                            dimensions=task['dimensions'], label_source='ml')
            for mid in mids:
                rows.append(dict(subtask_id=sid, model_id=mid,
                                 input_tokens_est=adapter.count_input_tokens(mid, messages_for_prompt(text)),
                                 output_tokens_est=estimates[mid]))
        return dict(schema_version='1.0', request_id=plan['request_id'],
                    predictor_version=pipeline.predictor.predictor_version + ':instruction-only-context-forecast-v1',
                    predictions=rows)

    return RunService(analyze=analyze, filter_candidates=catalog.filter_candidates,
                      predict_tokens=predict, models=models, adapter=adapter,
                      build_messages=build_messages, count_input_tokens=adapter.count_input_tokens,
                      policy=policy, is_feasible=is_feasible)
