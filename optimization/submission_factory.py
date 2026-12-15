"""Assemble local pretrained inference and planning without a generation service."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def verify_files(manifest_path, directory):
    manifest = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
    files = manifest['files']
    entries = files if isinstance(files, dict) else {item['path']: item for item in files}
    directory = Path(directory).resolve()
    for name, expected in entries.items():
        file = (directory / name).resolve()
        if not file.is_relative_to(directory):
            raise ValueError('Manifest member escapes its asset directory')
        digest = expected if isinstance(expected, str) else expected['sha256']
        size = None if isinstance(expected, str) else expected.get('size')
        if (not file.is_file() or (size is not None and file.stat().st_size != size)
                or sha256(file) != digest):
            raise ValueError('Runtime asset integrity check failed: ' + name)


def load_predictor(encoder_path, predictor_path, *, device='cpu'):
    from sentence_transformers import SentenceTransformer
    from deep_learning.dl.predictor_v3 import TokenPredictorV3
    verify_files(ROOT / 'deep_learning/artifacts/encoder-manifest.json', encoder_path)
    encoder = SentenceTransformer(str(encoder_path), local_files_only=True, trust_remote_code=False)
    encoder.to(device)
    return TokenPredictorV3.load(predictor_path, device=device, encoder=encoder)


def create_service():
    from transformers import AutoTokenizer
    from deep_learning.llm.adapter import OllamaAdapter, base_prompt, build_messages, messages_for_prompt
    from optimization.src.task_analysis_client import TaskAnalysisClient
    from optimization.src.optimizer.costs import CostPolicy
    from optimization.team_integration import compose_service, configure_historical_planning
    from optimization.src.semantic_planner import SemanticPlanner

    if os.environ.get('SMARTTOKEN_WORKFLOW_MODE') != 'plan_only':
        raise ValueError('This submission factory requires planning-only mode')
    tokenizer_path = Path(os.environ['SMARTTOKEN_QWEN_TOKENIZER']).resolve()
    encoder_path = Path(os.environ['SMARTTOKEN_ENCODER_PATH']).resolve()
    predictor_path = Path(os.environ['SMARTTOKEN_PREDICTOR_DIR']).resolve()
    for directory in (tokenizer_path, encoder_path, predictor_path):
        if not directory.is_relative_to(ROOT):
            raise ValueError('Runtime assets must be inside the submission directory')
    verify_files(ROOT / 'deep_learning/artifacts/qwen-tokenizer-manifest.json', tokenizer_path)
    tokenizer = AutoTokenizer.from_pretrained(str(tokenizer_path), local_files_only=True)
    adapter = OllamaAdapter('http://127.0.0.1:11434', 'qwen3:8b', tokenizer, model_id='qwen3-8b')
    predictor = load_predictor(encoder_path, predictor_path)
    models = [dict(model_id='qwen3-8b', provider='local_ollama', callable=True,
                   input_modalities=['text'], context_window_tokens=8192, supports_tools=False,
                   pricing=dict(input_usd_per_1m=0, output_usd_per_1m=0),
                   quality_scores={}, quality_source=None, price_date='2026-11-18')]
    service = compose_service(ly_client=TaskAnalysisClient.from_env(), predictor=predictor,
                              adapter=adapter, models=models, base_prompt=base_prompt,
                              messages_for_prompt=messages_for_prompt, build_messages=build_messages,
                              policy=CostPolicy(input_includes_context=False, allow_unknown_quality=True),
                              semantic_planner=SemanticPlanner.from_env())
    service.planning_only = True
    service.planning_baseline_model_id = adapter.model_id
    if not configure_historical_planning(service, predictor, ROOT):
        raise ValueError('The frozen historical model registry must be configured')
    return service
