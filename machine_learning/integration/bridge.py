"""One LY TaskDecomposer, exposed to the existing LLC and SYH contracts.

No LLM/Runner simulation. No invented dimensions or mocked model predictions.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from machine_learning.src.task_decomposer.adapter import (
    llc_request_to_run_request, task_plan_to_task_plans,
)
from machine_learning.src.task_decomposer.decomposer import TaskDecomposer
from machine_learning.src.task_decomposer.demo_classifier import DemoRuleClassifier
from machine_learning.src.task_decomposer.ml_splitter import MlSplitter
from machine_learning.src.task_decomposer.learned_decomposition import LearnedDecompositionSplitter
from machine_learning.src.task_decomposer.research_backends import (
    build_classifier, sha256_file, V5_PATH, CANDIDATE_C_PATH,
    CANDIDATE_C_VECTORIZER_PATH, BEST8_DIR, BEST8_SPM_PATH, BEST8_SPM_SHA256,
)
from machine_learning.src.task_decomposer.validator import validate_plan_for_request, validate_run_request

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
        'data_b_structural_should_split': (
            Path(__file__).resolve().parents[1] / 'data/models/dataB_600/structural_should_split_bundle.joblib',
            '6cd2859302d7045dbfd8fa16f47b1f987425ee963b2f83f6c647d61efe13918f'
        ),
        'data_b_gold_independent_boundary': (
            Path(__file__).resolve().parents[1] / 'data/models/dataB_600/boundary_gold_independent_bundle.joblib',
            'f239e94222f4402ef32f146953c440ba107e58ee71828b3927c3ae5ec146ae8e'
        ),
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


DATA_B_SHOULD_SPLIT = Path(__file__).resolve().parents[1] / 'data/models/dataB_600/structural_should_split_bundle.joblib'
DATA_B_BOUNDARY = Path(__file__).resolve().parents[1] / 'data/models/dataB_600/boundary_gold_independent_bundle.joblib'


class PlannerBridge:
    """A single classifier/planner instance for the existing LY public entrypoint."""
    def __init__(self, classifier=None, *, backend: str = 'v5',
                 allow_research: bool = False, accept_unverified_encoder: bool = False,
                 enable_explicit_mixed: bool = True, enable_explicit_parallel: bool = True,
                 splitter_mode: str = 'auto', allow_demo_mock: bool = False,
                 learned_decomposition_path: str | Path | None = None,
                 learned_decomposition_sha256: str | None = None):
        if classifier is None:
            if backend == 'demo_mock':
                if not allow_demo_mock:
                    raise ConfigurationBlocked('Explicit SMARTTOKEN_ALLOW_DEMO_MOCK=1 required; MOCK is not real ML')
                classifier = DemoRuleClassifier()
            elif backend != 'v5' and not allow_research:
                raise ConfigurationBlocked('Research backend requires explicit SMARTTOKEN_ALLOW_RESEARCH=1')
            status = artifact_status()
            if backend != 'demo_mock' and not status['v5_official']['hash_verified']:
                raise ConfigurationBlocked('Official V5 weight missing or SHA256 mismatch')
            if backend in ('candidate_c','hybrid_h1','best_per_dimension'):
                if not status['candidate_c']['hash_verified'] or not status['candidate_c_feature_partner']['hash_verified']:
                    raise ConfigurationBlocked('Original Candidate C and feature partner are required')
            if backend in ('best8','hybrid_h1','best_per_dimension'):
                if (not status['best8_v14_headbank']['hash_verified']
                        or not status['best8_v14_reconstructed_spm']['hash_verified']
                        or not accept_unverified_encoder):
                    raise ConfigurationBlocked('Best8 requires verified Head Bank and explicit research-only opt-in')
            if backend != 'demo_mock':
                try:
                    classifier = build_classifier(backend,accept_unverified_encoder=accept_unverified_encoder)
                except (OSError, ImportError, ModuleNotFoundError) as exc:
                    raise ConfigurationBlocked(f'Model inference unavailable: {type(exc).__name__}: {exc}') from exc
        self.classifier = classifier
        if splitter_mode not in ('auto', 'rule', 'ml', 'learned'):
            raise ConfigurationBlocked('SMARTTOKEN_LY_SPLITTER must be auto, rule, ml, or learned')
        if splitter_mode == 'learned' and (not allow_research or learned_decomposition_path is None):
            raise ConfigurationBlocked('Learned decomposition requires explicit research opt-in and artifact path')
        ml_available = DATA_B_SHOULD_SPLIT.is_file() and DATA_B_BOUNDARY.is_file()
        if splitter_mode == 'ml' and not ml_available:
            raise ConfigurationBlocked('Data B trained bundles are missing; cannot claim ML splitter')
        use_ml = ml_available and splitter_mode in ('auto', 'ml')
        if use_ml and not (
            artifact_status()['data_b_structural_should_split']['hash_verified']
            and artifact_status()['data_b_gold_independent_boundary']['hash_verified']
        ):
            raise ConfigurationBlocked(
                'Data B default model hash mismatch: refuse to unpickle unregistered production models'
            )
        self.splitter_name = 'ml' if use_ml or splitter_mode == 'learned' else 'rule'
        splitter = (LearnedDecompositionSplitter(learned_decomposition_path,
                                                expected_sha256=learned_decomposition_sha256)
                    if splitter_mode == 'learned' else
                    MlSplitter(DATA_B_SHOULD_SPLIT, DATA_B_BOUNDARY) if use_ml else None)
        self.splitter_backend = ('learned_decomposition_v1' if splitter_mode == 'learned'
                                 else 'historical_data_b' if use_ml else 'rule')
        self.splitter_artifact_sha256 = getattr(splitter, 'artifact_sha256', None)
        self.splitter_evidence = (splitter.provenance if splitter is not None else
                                  'rule_template_fallback_missing_dataB' if splitter_mode == 'auto' and not ml_available
                                  else 'rule_explicit')
        self.decomposer = TaskDecomposer(
            classifier,
            splitter=splitter,
            enable_explicit_mixed=enable_explicit_mixed,
            enable_explicit_parallel_objects=enable_explicit_parallel,
            allow_rule_fallback=splitter_mode != 'learned',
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
        # Empty dimensions are legal for general-text/unknown labels.  Neither
        # reject Direct nor synthesize an instruction_following prediction.
        legacy = task_plan_to_task_plans(plan, request['original_prompt'])
        legacy['run_request_v1'] = request  # optional read-only sidecar; not the legacy executor contract
        legacy['planning_diagnostics'] = {
            'splitter_backend': self.splitter_name,
            'splitter_implementation': self.splitter_backend,
            'splitter_artifact_sha256': self.splitter_artifact_sha256,
            'strategy': self.decomposer.last_plan_strategy,
            'fallback_reason': self.decomposer.last_fallback_reason,
        }
        return legacy


def bridge_from_environment() -> PlannerBridge:
    backend = os.getenv('SMARTTOKEN_LY_BACKEND','best_per_dimension').strip().lower()
    return PlannerBridge(
        backend=backend,
        allow_research=os.getenv('SMARTTOKEN_ALLOW_RESEARCH','0')=='1',
        accept_unverified_encoder=os.getenv('SMARTTOKEN_ACCEPT_UNVERIFIED_ENCODER','0')=='1',
        enable_explicit_mixed=os.getenv('SMARTTOKEN_ENABLE_EXPLICIT_MIXED','1')=='1',
        enable_explicit_parallel=os.getenv('SMARTTOKEN_ENABLE_EXPLICIT_PARALLEL','1')=='1',
        splitter_mode=os.getenv('SMARTTOKEN_LY_SPLITTER','auto').strip().lower(),
        allow_demo_mock=os.getenv('SMARTTOKEN_ALLOW_DEMO_MOCK','0')=='1',
        learned_decomposition_path=os.getenv('SMARTTOKEN_LY_LEARNED_DECOMPOSITION_PATH') or None,
        learned_decomposition_sha256=os.getenv('SMARTTOKEN_LY_LEARNED_DECOMPOSITION_SHA256') or None,
    )
