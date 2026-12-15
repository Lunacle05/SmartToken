"""Real four-team composition: LY planner -> YJR catalog -> LLC DL/adapter -> SYH runner.

The DL predictor retains its frozen artifacts. Optional local LLM semantic
planning is distinct from the ML classifier and only used in planning mode.
The local Ollama deployment name qwen3:8b maps to catalog/predictor qwen3-8b.
"""
from pathlib import Path
from threading import Lock
from importlib.util import module_from_spec, spec_from_file_location
import hashlib
import json
import os
import sys
import math
from time import perf_counter

from optimization.src.contracts import ContractError, require
from optimization.src.task_analysis_client import TaskAnalysisClient
from optimization.src.optimizer.costs import CostPolicy
from optimization.src.service import RunService
from optimization.src.planning_policy import upgrade_explicit_direct
from model_evaluation.src.model_catalog.catalog import Catalog
from model_evaluation.src.optimizer.constraints import is_feasible


def compose_service(*, ly_client, predictor, adapter, models, base_prompt,
                    messages_for_prompt, build_messages, policy=None, semantic_planner=None):
    """Injectable seam used by production AND four-team cross-module tests."""
    policy = policy if policy is not None else CostPolicy(
        input_includes_context=False, allow_unknown_quality=False)
    catalog = Catalog(models, minimum_quality=policy.minimum_quality,
                      allow_unknown_quality=policy.allow_unknown_quality)
    callable_ids = {m["model_id"] for m in models if m["callable"]}
    predicted_ids = set(predictor.model_ids)
    adapter_ids = {adapter.model_id}
    planning_requested = os.environ.get('SMARTTOKEN_WORKFLOW_MODE') == 'plan_only'
    if planning_requested:
        # Qwen is used for offline LLC token-baseline measurements only.
        # YJR's different, possibly uncallable, models are loaded separately
        # into the planning catalog and MUST NOT be rejected by this seam.
        if adapter.model_id not in predicted_ids or adapter.model_id not in {m['model_id'] for m in models}:
            raise ContractError('LLC planning token-baseline model is unavailable',
                                'PLAN_BASELINE_MODEL_MISMATCH')
    elif not callable_ids or not callable_ids <= predicted_ids or callable_ids != adapter_ids:
        raise ContractError(
            "Real callable model IDs must be supported by both LLC predictor and adapter",
            "MODEL_ID_MISMATCH"
        )
    lock = Lock()
    trace_lock = Lock()
    traces = {}

    def analyze(request):
        # First use LY's verified eight-head/Data B ML. Only a narrow explicit
        # sequence may be recovered by a transparent rule fallback.
        raw = ly_client.analyze(request)
        plan, trace = upgrade_explicit_direct(request, raw)
        if semantic_planner is not None and planning_requested:
            plan, semantic_trace = semantic_planner.upgrade(request, plan)
            if semantic_trace.get('planner_status') != 'not_needed':
                trace = dict(trace, **semantic_trace)
        if (os.environ.get('SMARTTOKEN_WORKFLOW_MODE') == 'plan_only'
                and plan.get('subtasks')):
            from optimization.src.subtask_classification import enrich_subtask_dimensions
            plan, class_trace = enrich_subtask_dimensions(request, plan, ly_client)
            trace = dict(trace, **class_trace)
        with trace_lock:
            traces[request['request_id']] = trace
            # Bounded metadata; no global active-request pointer / race.
            if len(traces) > 300:
                traces.pop(next(iter(traces)))
        return plan

    def planning_diagnostics(request_id):
        with trace_lock:
            return dict(traces.get(request_id, {'source': 'not_available'}))

    def predict(plan, candidates, generation):
        rows = [];started=perf_counter()
        historical=getattr(service,'historical_planning_models',None)
        original = plan["direct_task"]["instruction"]
        for task in [plan["direct_task"], *plan["subtasks"]]:
            sid = task["subtask_id"]
            mids = candidates["eligible_models"][sid]
            if not mids:
                continue
            # Do not infer parent outputs. SYH reserves max generation context,
            # then rerenders and recounts with actual parent outputs at runtime.
            text = base_prompt(task, original)
            with lock:
                estimates = predictor.predict(
                    text, mids, dimensions=task["dimensions"], label_source="ml")
            if not isinstance(estimates, dict) or set(estimates) != set(mids):
                raise ContractError("LLC predictor missing one or more model IDs",
                                    "PREDICTOR_ERROR")
            for mid in mids:
                estimate = estimates[mid]
                if type(estimate) is not int or estimate <= 0:
                    raise ContractError("LLC predictor returned invalid output tokens",
                                        "PREDICTOR_ERROR")
                if historical is not None:
                    model=historical[mid]
                    ratio=model.get('input_tokens_per_character')
                    if type(ratio) not in (int,float) or not math.isfinite(ratio) or ratio<=0:
                        raise ContractError('Missing model-specific training input estimator','PREDICTOR_ERROR')
                    input_tokens=math.ceil(len(text)*ratio)
                else:
                    input_tokens = adapter.count_input_tokens(mid, messages_for_prompt(text))
                if type(input_tokens) is not int or input_tokens < 0:
                    raise ContractError("LLC tokenizer returned invalid input tokens",
                                        "PREDICTOR_ERROR")
                rows.append(dict(subtask_id=sid, model_id=mid,
                                 input_tokens_est=input_tokens,
                                 output_tokens_est=estimate,
                                 input_token_basis='project_train_model_character_ratio_estimate' if historical is not None else 'qwen_tokenizer',
                                 output_token_basis='model_aware_v3_exact_model_head'))
        return dict(schema_version="1.0", request_id=plan["request_id"],
                    predictor_version=predictor.predictor_version
                                      + ":ly-eight-head-instruction-only-v1",
                    predictions=rows,prediction_basis='per_model' if historical is not None else 'legacy_baseline',
                    diagnostics=dict(elapsed_ms=round((perf_counter()-started)*1000,3),
                                     prediction_rows=len(rows),provider_calls=0,input_tokenizer_exact=historical is None))

    service = RunService(
        analyze=analyze, filter_candidates=catalog.filter_candidates,
        predict_tokens=predict, models=models, adapter=adapter,
        build_messages=build_messages,
        count_input_tokens=adapter.count_input_tokens,
        policy=policy, is_feasible=is_feasible,
        capture_pipeline=True, pipeline_source="ly_eight_head_ml"
    )
    # The formal adapter contract is provider-returned Usage; course_mock is
    # the only mode allowed to replace it with explicitly estimated receipts.
    service.planning_diagnostics = planning_diagnostics
    service.execution_mode = "real_execution"
    service.usage_provenance = "provider"
    return service


def configure_historical_planning(service,predictor,root):
    """Opt-in audited historical pool; provider adapter stays execution-disabled."""
    registry_path=os.environ.get('SMARTTOKEN_HISTORICAL_REGISTRY')
    if not registry_path:return False
    if not service.planning_only:
        raise ValueError('Historical 50-model registry requires planning-only mode')
    from optimization.src.historical_registry import load_historical_registry
    catalog=Path(os.environ.get('SMARTTOKEN_HISTORICAL_CATALOG',str(root/'deep_learning'/'data'/'dl'/'catalog.json')))
    models=load_historical_registry(registry_path,catalog_path=catalog,
                                   expected_sha256=os.environ.get('SMARTTOKEN_HISTORICAL_REGISTRY_SHA256'))
    ids=[m['model_id'] for m in models]
    if len(predictor.model_ids)!=len(ids) or set(predictor.model_ids)!=set(ids):
        raise ContractError('Predictor heads differ from historical registry','PREDICTION_IDENTITY_MISMATCH')
    from optimization.src.planning_scores import load_planning_score_models
    evidence_path=Path(os.environ.get('SMARTTOKEN_PLANNING_SCORE_EVIDENCE',str(root/'model_evaluation/data/catalog/historical50_web_evidence.json')))
    models=load_planning_score_models(models,evidence_path)
    service.reference_model_pool=models
    service.historical_planning_models={m['model_id']:m for m in models}
    service.planning_model_ids=ids
    service.planning_baseline_model_id=None
    return True


def create_service():
    """Production factory, called by optimization.server AFTER local deployment is configured."""
    root = Path(__file__).resolve().parents[1]
    llc_root = Path(os.environ.get("SMARTTOKEN_LLC_ROOT", str(root / "deep_learning"))).resolve()
    if not (llc_root / "deep_learning.pipeline.py").is_file():
        raise ValueError("SMARTTOKEN_LLC_ROOT must point to LLC project directory")
    # IMPORTANT: LLC now vendors a different syh/ and yjr/; never prepend it.
    # Root syh/ and yjr/ are the only official Real implementations.
    if str(llc_root) not in sys.path:
        sys.path.append(str(llc_root))
    ly_client = TaskAnalysisClient.from_env()
    from deep_learning.pipeline import PredictionPipeline
    from deep_learning.llm.adapter import OllamaAdapter, base_prompt, build_messages, messages_for_prompt
    from transformers import AutoTokenizer
    from optimization.src.semantic_planner import SemanticPlanner

    tokenizer_path = Path(os.environ["SMARTTOKEN_QWEN_TOKENIZER"]).resolve()
    manifest = json.loads((llc_root / "artifacts/qwen-tokenizer-manifest.json").read_text(encoding="utf-8"))
    for filename, expected in manifest["files"].items():
        if hashlib.sha256((tokenizer_path / filename).read_bytes()).hexdigest() != expected:
            raise ValueError("Qwen tokenizer hash mismatch")
    tokenizer = AutoTokenizer.from_pretrained(str(tokenizer_path), local_files_only=True)
    deployment = os.environ.get("LLM_MODEL", "qwen3:8b")
    if deployment != "qwen3:8b":
        raise ValueError("This integration is verified only for qwen3:8b; map and audit new models first")
    adapter = OllamaAdapter(
        os.environ.get("SMARTTOKEN_OLLAMA_URL", "http://127.0.0.1:11434"),
        deployment, tokenizer, model_id="qwen3-8b"
    )
    pipeline = PredictionPipeline.load(
        mode="ml", device="cpu",
        encoder_path=os.environ.get("SMARTTOKEN_ENCODER_PATH"),
        predictor_dir=os.environ.get('SMARTTOKEN_PREDICTOR_DIR')
    )
    allow_unknown = os.environ.get("SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY", "0")
    if allow_unknown not in ("0", "1"):
        raise ValueError("Invalid integration quality flag")
    # This is local compute, not a zero-cost hosted model; GPU electricity/rental
    # must be reported separately. No historical quality score is fabricated.
    models = [dict(
        model_id=adapter.model_id, provider="local_ollama", callable=True,
        input_modalities=["text"], context_window_tokens=8192,
        supports_tools=False,
        pricing=dict(input_usd_per_1m=0, output_usd_per_1m=0),
        quality_scores={}, quality_source=None, price_date="2026-11-18"
    )]
    policy = CostPolicy(input_includes_context=False,
                        allow_unknown_quality=allow_unknown == "1")
    service = compose_service(
        ly_client=ly_client, predictor=deep_learning.pipeline.predictor, adapter=adapter,
        models=models, policy=policy, base_prompt=base_prompt,
        messages_for_prompt=messages_for_prompt, build_messages=build_messages,
        semantic_planner=SemanticPlanner.from_env()
    )
    from optimization.src.reference_model_pool import load_reference_model_pool
    # Load the team's YJR price catalogue automatically when present.
    # It is read-only; this never increases the executable model pool.
    yjr_reference = root / 'model_evaluation' / 'configs' / 'models.json'
    reference_path = os.environ.get('SMARTTOKEN_YJR_REFERENCE_CATALOG') or (
        str(yjr_reference) if yjr_reference.is_file() else None)
    service.reference_model_pool = load_reference_model_pool(reference_path)
    # Legacy execution remains opt-in. Offline planning does not treat API
    # availability as an eligibility requirement for theoretical candidates.
    workflow_mode = os.environ.get('SMARTTOKEN_WORKFLOW_MODE', 'execute')
    if workflow_mode not in ('execute', 'plan_only'):
        raise ValueError('Invalid SMARTTOKEN_WORKFLOW_MODE')
    service.planning_only = workflow_mode == 'plan_only'
    service.planning_baseline_model_id = adapter.model_id
    configure_historical_planning(service,deep_learning.pipeline.predictor,root)
    return service
