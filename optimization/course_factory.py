"""Course composition: real algorithms, explicitly estimated generation only."""
from __future__ import annotations

from pathlib import Path
import hashlib
import json
import os
import sys

from transformers import AutoTokenizer

from optimization.src.course_execution import create_course_service
from optimization.src.task_analysis_client import TaskAnalysisClient
from optimization.src.optimizer.costs import CostPolicy
from optimization.team_integration import compose_service, configure_historical_planning


class CourseMockAdapter:
    """Final-generation test double; token counting still uses Qwen tokenizer."""
    model_id = "qwen3-8b"
    merge_max_output_tokens = 64

    def __init__(self, tokenizer):
        self.tokenizer = tokenizer

    def count_input_tokens(self, model_id, messages):
        if model_id != self.model_id:
            raise ValueError("Unknown course model ID")
        return len(self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True,
            enable_thinking=False, return_dict=False))

    def call_llm(self, *, model_id, messages, generation, request_id, subtask_id):
        if model_id != self.model_id:
            raise ValueError("Unknown course model ID")
        input_tokens = self.count_input_tokens(model_id, messages)
        output_tokens = min(int(generation.get("max_output_tokens", 64)), 64)
        text = (
            "[COURSE_MOCK] 这一步是课程演示的合成生成结果；"
            "LY/YJR/LLC/SYH 的规划、筛选、预测与求解均为真实执行。"
        )
        return dict(
            schema_version="1.0", request_id=request_id, subtask_id=subtask_id,
            model_id=model_id, text=text,
            input_tokens=input_tokens, output_tokens=output_tokens,
            usage_source="estimated", latency_ms=1,
            status="succeeded", error=None,
        )

    def build_merge_messages(self, outputs, requirements):
        return [{
            "role": "user",
            "content": "合并以下子任务输出：\n" + json.dumps(outputs, ensure_ascii=False),
        }]

    def merge_with_llm(self, *, outputs, requirements, model_id, request_id):
        return self.call_llm(
            model_id=model_id,
            messages=self.build_merge_messages(outputs, requirements),
            generation={"temperature": 0.2, "max_output_tokens": 64},
            request_id=request_id,
            subtask_id="MERGE",
        )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _verify_files(manifest_path: Path, directory: Path) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files", {})
    rows = files if isinstance(files, dict) else {row["path"]: row for row in files}
    for name, expected in rows.items():
        path = directory / name
        expected_hash = expected if isinstance(expected, str) else expected["sha256"]
        expected_size = None if isinstance(expected, str) else expected["size"]
        if not path.is_file() or (expected_size is not None and path.stat().st_size != expected_size) or _sha256(path) != expected_hash:
            raise ValueError(f"Course asset hash mismatch: {name}")


def create_service():
    """Compose the real four-team pipeline, then authorize course Mock generation."""
    root = Path(__file__).resolve().parents[1]
    llc_root = Path(os.environ.get("SMARTTOKEN_LLC_ROOT", str(root / "deep_learning"))).resolve()
    if not (llc_root / "deep_learning.pipeline.py").is_file():
        raise ValueError("SMARTTOKEN_LLC_ROOT must point to the LLC project directory")
    if str(llc_root) not in sys.path:
        sys.path.append(str(llc_root))

    encoder_path = Path(os.environ["SMARTTOKEN_ENCODER_PATH"]).resolve()
    tokenizer_path = Path(os.environ["SMARTTOKEN_QWEN_TOKENIZER"]).resolve()
    _verify_files(llc_root / "artifacts/encoder-manifest.json", encoder_path)
    _verify_files(llc_root / "artifacts/qwen-tokenizer-manifest.json", tokenizer_path)

    allow_unknown = os.environ.get("SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY", "0")
    if allow_unknown not in ("0", "1"):
        raise ValueError("Invalid integration quality flag")

    tokenizer = AutoTokenizer.from_pretrained(str(tokenizer_path), local_files_only=True)
    adapter = CourseMockAdapter(tokenizer)

    from deep_learning.pipeline import PredictionPipeline
    from deep_learning.llm.adapter import base_prompt, build_messages, messages_for_prompt

    pipeline = PredictionPipeline.load(mode="ml", device="cpu", encoder_path=encoder_path,
                                       predictor_dir=os.environ.get('SMARTTOKEN_PREDICTOR_DIR'))
    models = [dict(
        model_id=adapter.model_id, provider="course_mock", callable=True,
        input_modalities=["text"], context_window_tokens=8192,
        supports_tools=False,
        pricing=dict(input_usd_per_1m=0, output_usd_per_1m=0),
        quality_scores={}, quality_source=None, price_date="2026-11-22",
    )]
    policy = CostPolicy(
        input_includes_context=False,
        allow_unknown_quality=allow_unknown == "1",
    )
    service = compose_service(
        ly_client=TaskAnalysisClient.from_env(),
        predictor=deep_learning.pipeline.predictor,
        adapter=adapter,
        models=models,
        base_prompt=base_prompt,
        messages_for_prompt=messages_for_prompt,
        build_messages=build_messages,
        policy=policy,
    )
    from optimization.src.reference_model_pool import load_reference_model_pool
    # Load the team's YJR price catalogue automatically when present.
    # It is read-only; this never increases the executable model pool.
    yjr_reference = root / 'model_evaluation' / 'configs' / 'models.json'
    reference_path = os.environ.get('SMARTTOKEN_YJR_REFERENCE_CATALOG') or (
        str(yjr_reference) if yjr_reference.is_file() else None)
    service.reference_model_pool = load_reference_model_pool(reference_path)
    workflow_mode = os.environ.get('SMARTTOKEN_WORKFLOW_MODE', 'plan_only')
    if workflow_mode not in ('plan_only', 'execute_mock'):
        raise ValueError('Invalid SMARTTOKEN_WORKFLOW_MODE')
    service.planning_only = workflow_mode == 'plan_only'
    service.planning_baseline_model_id = adapter.model_id
    configure_historical_planning(service,deep_learning.pipeline.predictor,root)
    return create_course_service(
        service,
        trusted_adapter=adapter,
        max_total_tokens=int(os.environ.get("SMARTTOKEN_COURSE_MAX_TOTAL_TOKENS", "32768")),
        max_calls=int(os.environ.get("SMARTTOKEN_COURSE_MAX_CALLS", "16")),
    )
