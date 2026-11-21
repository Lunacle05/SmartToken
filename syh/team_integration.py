"""Real four-team composition: LY planner -> YJR catalog -> LLC DL/adapter -> SYH runner.

The LLC prediction model can load its legacy research artifacts for encoder
parity, but pipeline.planner is NEVER called in Real. LY is the only planner.
The local Ollama deployment name qwen3:8b maps to catalog/predictor qwen3-8b.
"""
from pathlib import Path
from threading import Lock
import hashlib
import json
import os
import sys

from syh.src.contracts import ContractError, require
from syh.src.ly_client import LYPlannerClient
from syh.src.optimizer.costs import CostPolicy
from syh.src.service import RunService
from yjr.src.model_catalog.catalog import Catalog
from yjr.src.optimizer.constraints import is_feasible


def compose_service(*, ly_client, predictor, adapter, models, base_prompt,
                    messages_for_prompt, build_messages, policy=None):
    """Injectable seam used by production AND four-team cross-module tests."""
    policy = policy if policy is not None else CostPolicy(
        input_includes_context=False, allow_unknown_quality=False)
    catalog = Catalog(models, minimum_quality=policy.minimum_quality,
                      allow_unknown_quality=policy.allow_unknown_quality)
    callable_ids = {m["model_id"] for m in models if m["callable"]}
    predicted_ids = set(predictor.model_ids)
    adapter_ids = {adapter.model_id}
    if not callable_ids or not callable_ids <= predicted_ids or callable_ids != adapter_ids:
        raise ContractError(
            "Real callable model IDs must be supported by both LLC predictor and adapter",
            "MODEL_ID_MISMATCH"
        )
    lock = Lock()

    def predict(plan, candidates, generation):
        rows = []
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
                input_tokens = adapter.count_input_tokens(mid, messages_for_prompt(text))
                if type(input_tokens) is not int or input_tokens < 0:
                    raise ContractError("LLC tokenizer returned invalid input tokens",
                                        "PREDICTOR_ERROR")
                rows.append(dict(subtask_id=sid, model_id=mid,
                                 input_tokens_est=input_tokens,
                                 output_tokens_est=estimate))
        return dict(schema_version="1.0", request_id=plan["request_id"],
                    predictor_version=predictor.predictor_version
                                      + ":ly-eight-head-instruction-only-v1",
                    predictions=rows)

    return RunService(
        analyze=ly_client.analyze, filter_candidates=catalog.filter_candidates,
        predict_tokens=predict, models=models, adapter=adapter,
        build_messages=build_messages,
        count_input_tokens=adapter.count_input_tokens,
        policy=policy, is_feasible=is_feasible,
        capture_pipeline=True, pipeline_source="ly_eight_head_ml"
    )


def create_service():
    """Production factory, called by syh.server AFTER local deployment is configured."""
    root = Path(__file__).resolve().parents[1]
    llc_root = Path(os.environ.get("SMARTTOKEN_LLC_ROOT", str(root / "llc"))).resolve()
    if not (llc_root / "pipeline.py").is_file():
        raise ValueError("SMARTTOKEN_LLC_ROOT must point to LLC project directory")
    # IMPORTANT: LLC now vendors a different syh/ and yjr/; never prepend it.
    # Root syh/ and yjr/ are the only official Real implementations.
    if str(llc_root) not in sys.path:
        sys.path.append(str(llc_root))
    ly_client = LYPlannerClient.from_env()
    from pipeline import PredictionPipeline
    from llm.adapter import OllamaAdapter, base_prompt, build_messages, messages_for_prompt
    from transformers import AutoTokenizer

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
        encoder_path=os.environ.get("SMARTTOKEN_ENCODER_PATH")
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
    return compose_service(
        ly_client=ly_client, predictor=pipeline.predictor, adapter=adapter,
        models=models, policy=policy, base_prompt=base_prompt,
        messages_for_prompt=messages_for_prompt, build_messages=build_messages
    )
