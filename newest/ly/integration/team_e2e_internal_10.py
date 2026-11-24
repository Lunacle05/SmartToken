"""Run ten internal end-to-end cases through LY, YJR, LLC, and SYH.

This runner uses the production LY classifier/splitter, the real YJR Catalog,
a deterministic LLC-compatible token predictor, and the real SYH optimizer and
runner. The LLM adapter is explicitly mock; it does not call an external
provider.
"""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ly.src.task_decomposer.classifier import TaskClassifier
from ly.src.task_decomposer.ml_splitter import MlSplitter
from ly.src.task_decomposer.decomposer import TaskDecomposer
from syh.src.mocks import MockAdapter, mock_messages, mock_counter
from syh.src.optimizer.costs import CostPolicy
from syh.src.service import RunService
from yjr.src.model_catalog.catalog import Catalog
from yjr.src.model_catalog.real_catalog import RealCatalog


PROMPTS = [
    "解释一下傅里叶变换。",
    "把这句话翻译成英文：今天心情不错。",
    "分析这组月度销售数据的趋势。",
    "先解释机器学习的基本概念，然后给出两个实际应用例子。",
    "先写Python代码计算增长率，再解释输出结果的含义。",
    "首先分析这组数据，然后生成趋势说明，最后给出两条建议。",
    "先比较两个技术方案，然后推荐一个，最后说明理由。",
    "同时分析A方案和B方案，分别给出优缺点。",
    "先总结这篇文章，再翻译成英文，最后给出三个备选标题。",
    "首先读取文件，然后清洗数据，接着生成图表，最后输出分析报告。",
]


def _request(case_index: int, prompt: str) -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "request_id": f"internal-10-{case_index:03d}",
        "original_prompt": prompt,
        "constraints": {
            "budget_usd": 1.0,
            "quality_priority": "balanced",
            "max_subtasks": 4,
            "allow_split": True,
        },
        "generation": {
            "temperature": 0.2,
            "max_output_tokens": 512,
        },
    }


def _predict_tokens(
    plan: Dict[str, Any],
    candidates: Dict[str, Any],
    generation: Dict[str, Any],
) -> Dict[str, Any]:
    predictions: List[Dict[str, Any]] = []
    for subtask_id, model_ids in candidates["eligible_models"].items():
        task = plan["direct_task"] if subtask_id == "DIRECT" else next(
            item for item in plan["subtasks"] if item["subtask_id"] == subtask_id
        )
        instruction = task["instruction"]
        for model_id in model_ids:
            if subtask_id == "DIRECT":
                output_tokens_est = int(generation["max_output_tokens"])
            else:
                output_tokens_est = min(
                    256,
                    max(64, len(instruction)),
                )
            predictions.append(
                {
                    "subtask_id": subtask_id,
                    "model_id": model_id,
                    "input_tokens_est": max(32, len(instruction) * 2),
                    "output_tokens_est": output_tokens_est,
                }
            )
    return {
        "schema_version": "1.0",
        "request_id": plan["request_id"],
        "predictor_version": "integration-deterministic-v1",
        "predictions": predictions,
    }


def _write_json(path: Path, value: Dict[str, Any]) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def run_case(
    request: Dict[str, Any],
    decomposer: TaskDecomposer,
    catalog: Catalog,
    output_dir: Path,
    real_catalog: RealCatalog | None = None,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    captured: Dict[str, Any] = {}

    def analyze(req: Dict[str, Any]) -> Dict[str, Any]:
        plan = decomposer.analyze(req)
        captured["task_plan"] = deepcopy(plan)
        return plan

    def filter_candidates(plan: Dict[str, Any]) -> Dict[str, Any]:
        candidates = catalog.filter_candidates(plan)
        captured["candidate_matrix"] = deepcopy(candidates)
        return candidates

    def predict_tokens(
        plan: Dict[str, Any],
        candidates: Dict[str, Any],
        generation: Dict[str, Any],
    ) -> Dict[str, Any]:
        predictions = _predict_tokens(plan, candidates, generation)
        captured["prediction_matrix"] = deepcopy(predictions)
        return predictions

    adapter = MockAdapter()
    service = RunService(
        analyze=analyze,
        filter_candidates=filter_candidates,
        predict_tokens=predict_tokens,
        models=catalog.models,
        adapter=adapter,
        build_messages=mock_messages,
        count_input_tokens=mock_counter,
        policy=CostPolicy(allow_unknown_quality=True),
        log_path=output_dir / "calls.mock.jsonl",
    )
    result = service.run(request)
    decision = service.last_decision

    _write_json(output_dir / "01_run_request.json", request)
    _write_json(output_dir / "02_task_plan.json", captured["task_plan"])
    _write_json(output_dir / "03_models.json", {"models": catalog.models})
    _write_json(output_dir / "04_candidate_matrix.json", captured["candidate_matrix"])
    _write_json(output_dir / "05_prediction_matrix.json", captured["prediction_matrix"])
    if decision is not None:
        _write_json(output_dir / "06_optimization_decision.json", decision)
    _write_json(output_dir / "07_run_result.json", result)
    if real_catalog is not None:
        real_candidates = real_catalog.filter_candidates(captured["task_plan"])
        real_quality = real_catalog.offline_quality_report(captured["task_plan"])
        _write_json(output_dir / "08_real_catalog_candidate_matrix.json", real_candidates)
        _write_json(output_dir / "09_real_catalog_quality_report.json", real_quality)

    return {
        "request_id": request["request_id"],
        "prompt": request["original_prompt"],
        "task_count": len(captured["task_plan"]["subtasks"]),
        "selected_plan": result.get("selected_plan"),
        "decision_status": decision.get("status") if decision else None,
        "run_status": result.get("status"),
        "mock_call_count": len(adapter.calls),
        "actual_total_cost_usd": result.get("actual_total_cost_usd"),
        "llm_adapter": "mock",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--classifier",
        default=str(
            PROJECT_ROOT
            / "ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/model_bundle.joblib"
        ),
    )
    parser.add_argument(
        "--should-split-model",
        default=str(
            PROJECT_ROOT
            / "ly/data/models/dataB_600/structural_should_split_bundle.joblib"
        ),
    )
    parser.add_argument(
        "--boundary-model",
        default=str(
            PROJECT_ROOT
            / "ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib"
        ),
    )
    parser.add_argument(
        "--models",
        default=str(PROJECT_ROOT / "syh/fixtures/03_models_YJR.json"),
    )
    parser.add_argument(
        "--out-dir",
        default=str(PROJECT_ROOT / "integration/reports/internal_10"),
    )
    args = parser.parse_args()

    classifier = TaskClassifier(args.classifier)
    splitter = MlSplitter(args.should_split_model, args.boundary_model)
    decomposer = TaskDecomposer(classifier, splitter)
    models = json.loads(Path(args.models).read_text(encoding="utf-8"))
    catalog = Catalog(models, allow_unknown_quality=True)
    real_catalog = RealCatalog()

    out_dir = Path(args.out_dir)
    results = []
    for index, prompt in enumerate(PROMPTS, start=1):
        request = _request(index, prompt)
        case_dir = out_dir / f"case_{index:03d}"
        results.append(run_case(request, decomposer, catalog, case_dir, real_catalog))

    passed = all(item["run_status"] == "completed" for item in results)
    summary = {
        "status": "PASS" if passed else "FAIL",
        "case_count": len(results),
        "passed_count": sum(item["run_status"] == "completed" for item in results),
        "llm_adapter": "mock",
        "chain_boundary": "real LY/YJR/LLC-predictor/SYH internals; mock LLM adapter only",
        "real_catalog_boundary": "RealCatalog audit attached; execution still uses mock catalog because all real models are unverified",
        "cases": results,
    }
    _write_json(out_dir / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
