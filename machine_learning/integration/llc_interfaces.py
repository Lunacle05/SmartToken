"""Explicit interfaces for LLC deliverables that are still missing.

These functions intentionally fail closed. They document the exact contract LY
expects and prevent mock data from being mistaken for real LLC output.
"""

from __future__ import annotations

from typing import Any, Dict, List, Protocol


class UserTrafficSource(Protocol):
    def iter_user_traffic(self) -> List[Dict[str, Any]]:
        """Return real user request logs."""


class TokenPredictor(Protocol):
    def predict_tokens(
        self,
        task_plan: Dict[str, Any],
        candidates: Dict[str, Any],
        generation: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Return a complete PredictionMatrix."""


class ProviderAdapter(Protocol):
    def call_llm(
        self,
        *,
        model_id: str,
        messages: List[Dict[str, str]],
        generation: Dict[str, Any],
        request_id: str,
        subtask_id: str,
    ) -> Dict[str, Any]:
        """Call a real provider and return normalized usage."""


def get_user_traffic_source() -> UserTrafficSource:
    raise NotImplementedError(
        "LLC has not delivered real user traffic logs. "
        "Required fields: request_id, session_id, timestamp, language, "
        "original_prompt, turn_index, has_material, material_reference."
    )


def get_real_token_predictor() -> TokenPredictor:
    raise NotImplementedError(
        "LLC has not delivered a real Token Predictor. "
        "Expected output: schema_version, request_id, predictor_version, predictions."
    )


def get_real_provider_adapter() -> ProviderAdapter:
    raise NotImplementedError(
        "LLC has not delivered a real provider adapter. "
        "Expected output: status, text, input_tokens, output_tokens, "
        "usage_source, latency_ms, error."
    )
