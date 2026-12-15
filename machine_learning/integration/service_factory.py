"""Real SYH RunService factory: requires actual LLC/provider callbacks.

SMARTTOKEN_SERVICE_FACTORY=machine_learning.integration.service_factory:create_service

No mock provider, fabricated token usage, or callable=true rewrite is permitted.
"""
from __future__ import annotations

import importlib
import json
import os
from pathlib import Path

from .bridge import bridge_from_environment, ConfigurationBlocked
from optimization.src.service import RunService
from model_evaluation.src.model_catalog.real_catalog import RealCatalog

# Exactly matching the RunService constructor callbacks.
_REQUIRED = {
    'predict_tokens': 'SMARTTOKEN_TOKEN_PREDICTOR',
    'adapter': 'SMARTTOKEN_EXECUTION_ADAPTER',
    'build_messages': 'SMARTTOKEN_BUILD_MESSAGES',
    'count_input_tokens': 'SMARTTOKEN_COUNT_INPUT_TOKENS',
}


def _load_target(spec: str):
    module, sep, attr = spec.partition(':')
    if not sep or not module or not attr:
        raise ConfigurationBlocked(f'Invalid integration callback {spec!r}: use module:attribute')
    return getattr(importlib.import_module(module), attr)


def create_service() -> RunService:
    missing = [env for env in _REQUIRED.values() if not os.getenv(env)]
    if missing:
        raise ConfigurationBlocked('Actual LLC/Provider callbacks are not configured: '+', '.join(missing))
    bridge = bridge_from_environment()
    catalog = RealCatalog()
    kwargs = {arg: _load_target(os.environ[env]) for arg, env in _REQUIRED.items()}
    # The YJR reviewed catalog currently marks all models callable=false.
    # Do not rewrite it to make the pipeline appear executable.
    return RunService(analyze=bridge.analyze,
                      filter_candidates=catalog.filter_candidates,
                      models=catalog.models,
                      **kwargs)
