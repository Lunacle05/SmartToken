"""One LY TaskDecomposer, exposed to the existing LLC and SYH contracts.

No LLM/Runner simulation. No invented dimensions or mocked model predictions.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ly.src.task_decomposer.adapter import (
    llc_request_to_run_request, task_plan_to_task_plans,
)
from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.research_backends import (
    build_classifier, sha256_file, V5_PATH, CANDIDATE_C_PATH,
    CANDIDATE_C_VECTORIZER_PATH, BEST8_DIR, BEST8_SPM_PATH, BEST8_SPM_SHA256,
)
from ly.src.task_decomposer.validator import validate_plan_for_request, validate_run_request

V5_SHA256 = 'e044c01f98a796ea6a1c0fee3f0ddfdacc57ebd336b4d90b8526a143129b23e7'
CANDIDATE_C_SHA256 = 'ad75434baac6922657bbf58f3c0a495e88d2b7e1042dc79e6d26faee675d4733'
BEST8_SHA256 = 'fd6fd5fb5299a1e2610747512cc8846dba09da7d74239501fddc4260dd69f7cf'
CANDIDATE_B_SHA256 = '72cb3104ecc16d1c51fe7838469d2eefd97fdcf004eeb66eb4ec5af0ce57ec8c'


class ConfigurationBlocked(RuntimeError):
    """Missing original model, predictor or provider evidence: never invent it."""


def artifact_status() -> dict[str, Any]:
    specs = {
        'v5_official': (V5_PATH, V5_SHA256),
        'candidate_c': (CANDIDATE_C_PATH, CANDIDATE_C_SHA256),
        'candidate_c_feature_partner': (CANDIDATE_C_VECTORIZER_PATH, CANDIDATE_B_SHA256),
        'best8_v14_headbank': (BEST8_DIR/'research_head_bank_RESEARCH_ONLY.joblib', BEST8_SHA256),
        'best8_v14_reconstructed_spm': (BEST8_SPM_PATH, BEST8_SPM_SHA256),
    }
    data = {}
    for label, (path, expected) in specs.items():
        exists = Path(path).is_file()
        observed = sha256_file(path) if exists else None
        data[label] = {
            'present': exists,
            'hash_verified': bool(expected and observed == expected),
            'sha256': observed, 'expected_sha256': expected,
            'relative_path': str(path).split('/SmartToken-main/')[-1],
        }
    return data


class PlannerBridge:
    """A single classifier/planner instance for the existing LY public entrypoint."""
    def __init__(self, classifier=None, *, backend: str = 'v5',
                 allow_research: bool = False, accept_unverified_encoder: bool = False,
                 enable_explicit_mixed: bool = False, enable_explicit_parallel: bool = False):
        if classifier is None:
            if backend != 'v5' and not allow_research:
                raise ConfigurationBlocked('Research backend explicitly disabled; V5 remains default')
            status = artifact_status()
            if not status['v5_official']['hash_verified']:
                raise ConfigurationBlocked('Official V5 weight missing or SHA256 mismatch')
            if backend in ('candidate_c','hybrid_h1'):
                if not status['candidate_c']['hash_verified'] or not status['candidate_c_feature_partner']['hash_verified']:
                    raise ConfigurationBlocked('Original Candidate C and feature partner are required')
            if backend in ('best8','hybrid_h1'):
                if (not status['best8_v14_headbank']['hash_verified']
                        or not status['best8_v14_reconstructed_spm']['hash_verified']
                        or not accept_unverified_encoder):
                    raise ConfigurationBlocked('Best8 requires verified Head Bank and explicit research-only opt-in')
            try:
                classifier = build_classifier(backend,accept_unverified_encoder=accept_unverified_encoder)
            except (OSError, ImportError, ModuleNotFoundError) as exc:
                raise ConfigurationBlocked(f'Model inference unavailable: {type(exc).__name__}: {exc}') from exc
        self.classifier = classifier
        self.decomposer = TaskDecomposer(
            classifier,
            enable_explicit_mixed=enable_explicit_mixed,
            enable_explicit_parallel_objects=enable_explicit_parallel,
        )
        self.backend = backend

    def analyze(self, request: dict) -> dict:
        validate_run_request(request)
        plan = self.decomposer.analyze(request)
        validate_plan_for_request(plan, request)
        return plan

    def llc_plans(self, body: dict) -> dict:
        request = llc_request_to_run_request(body)
        plan = self.analyze(request)
        # The LLC v1.0 format cannot accept all-zero dimensions. A structured
        # error is safer than the historical IF=1 fabrication.
        return task_plan_to_task_plans(plan, request['original_prompt'])


def bridge_from_environment() -> PlannerBridge:
    backend = os.getenv('SMARTTOKEN_LY_BACKEND','v5').strip().lower()
    return PlannerBridge(
        backend=backend,
        allow_research=os.getenv('SMARTTOKEN_ALLOW_RESEARCH','0')=='1',
        accept_unverified_encoder=os.getenv('SMARTTOKEN_ACCEPT_UNVERIFIED_ENCODER','0')=='1',
        enable_explicit_mixed=os.getenv('SMARTTOKEN_ENABLE_EXPLICIT_MIXED','0')=='1',
        enable_explicit_parallel=os.getenv('SMARTTOKEN_ENABLE_EXPLICIT_PARALLEL','0')=='1',
    )
