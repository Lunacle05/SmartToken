"""Frozen research classifiers, including a provenance-checked per-label selector.

V5, Candidate C, Best8 and Hybrid-H1 remain individually available. The
best_per_dimension backend selects each label from all four candidates using
existing validation F1; Best8 tokenizer parity remains unverified.
"""
from __future__ import annotations
from submission_compat import load_trusted_joblib

import hashlib
import json
import math
import os
import threading
from pathlib import Path
from typing import Any, Mapping

import joblib
import numpy as np
import sentencepiece as spm
import torch
from scipy.sparse import csr_matrix, hstack

from .classifier import TaskClassifier


PROJECT_ROOT = Path(__file__).resolve().parents[3]
V5_PATH = PROJECT_ROOT / "machine_learning/models/v5/model_bundle.joblib"
CANDIDATE_C_PATH = (
    PROJECT_ROOT / "machine_learning/experiments/shadow_candidates_v3/candidate_c_selective_ab.joblib"
)
CANDIDATE_C_VECTORIZER_PATH = (
    PROJECT_ROOT / "machine_learning/experiments/shadow_candidates_v3/candidate_b_e5_char_tfidf.joblib"
)
BEST8_DIR = PROJECT_ROOT / "machine_learning/experiments/best8_v14_v5"
BEST8_SPM_PATH = BEST8_DIR / "tokenizer_from_json_research.model"
BEST8_SPM_SHA256 = "9104bbc7a7761d39b75d18f646ed28359e94d5fa1513000659e874bbb2d79c92"

LABEL_COLS = [
    "coding",
    "math",
    "reasoning",
    "knowledge",
    "multimodal",
    "multilingual",
    "agents",
    "instruction_following",
]

HYBRID_H1_SOURCE = {
    "coding": "candidate_c",
    "math": "best8",
    "reasoning": "candidate_c",
    "knowledge": "best8",
    "multimodal": "best8",
    "multilingual": "best8",
    "agents": "best8",
    "instruction_following": "best8",
}


BEST8_V14_LABELS = frozenset(
    {
        "agents",
        "coding",
        "knowledge",
        "multilingual",
        "instruction_following",
    }
)
BEST8_V5_LABELS = frozenset({"reasoning", "math", "multimodal"})


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class BaseResearchClassifier:
    model_id = "research"
    preprocessing_version = "unknown"
    model_sha256 = ""
    encoder_status = "UNKNOWN"

    def predict_all_dimensions(self, text: str, context: str = "") -> dict[str, float]:
        raise NotImplementedError

    def classify(self, text: str, context: str = "") -> dict[str, Any]:
        scores = self.predict_all_dimensions(text, context)
        dimensions = [label for label in LABEL_COLS if scores[label] >= self.thresholds[label]]
        return {
            "dimensions": dimensions,
            "dimension_confidence": {
                label: round(float(scores[label]), 6) for label in dimensions
            },
        }


class V5Classifier(TaskClassifier):
    model_id = "v5"
    preprocessing_version = "context_newline_user_text_e5_v1"
    encoder_status = "VERIFIED_LOCAL_V5"

    def __init__(self) -> None:
        super().__init__(V5_PATH)
        self.model_sha256 = sha256_file(V5_PATH)


class CandidateCClassifier(BaseResearchClassifier):
    model_id = "candidate_c"
    preprocessing_version = "context_newline_user_text_e5_plus_char_tfidf_v1"
    encoder_status = "VERIFIED_LOCAL_V5_FOR_E5"

    def __init__(self, *, v5_classifier: V5Classifier | None = None) -> None:
        self.bundle = load_trusted_joblib(CANDIDATE_C_PATH)
        vectorizer_bundle = load_trusted_joblib(CANDIDATE_C_VECTORIZER_PATH)
        self.vectorizer = vectorizer_bundle["vectorizer"]
        self.thresholds = {
            label: float(self.bundle["thresholds"][label]) for label in LABEL_COLS
        }
        self.feature_types = dict(self.bundle["feature_types"])
        self.model_sha256 = sha256_file(CANDIDATE_C_PATH)
        self._v5 = v5_classifier if v5_classifier is not None else V5Classifier()
        self._lock = threading.RLock()

    def predict_all_dimensions(self, text: str, context: str = "") -> dict[str, float]:
        model_text = context + "\nUSER:\n" + text
        with self._lock:
            embedding = np.asarray(
                self._v5.embedding_model.encode(
                    [model_text],
                    normalize_embeddings=True,
                    show_progress_bar=False,
                ),
                dtype=np.float32,
            )
            scores: dict[str, float] = {}
            for label in LABEL_COLS:
                if self.feature_types[label] == "e5_embedding":
                    features = embedding
                else:
                    features = hstack(
                        [csr_matrix(embedding), self.vectorizer.transform([model_text])]
                    ).tocsr()
                value = float(self.bundle["models"][label].predict_proba(features)[0, 1])
                if not math.isfinite(value) or not 0.0 <= value <= 1.0:
                    raise ValueError(f"invalid Candidate C score for {label}")
                scores[label] = value
            return scores


class Best8Classifier(BaseResearchClassifier):
    model_id = "best8"
    preprocessing_version = (
        "v14_reconstructed_spm_prompt_only_128_and_v5_original_fast_tokenizer_512"
    )
    encoder_status = "RESEARCH_V14_INPUT_PATH_CONFIRMED_INDEPENDENT_CACHE_MISSING"

    def __init__(self, *, accept_unverified_encoder: bool = False,
                 v5_classifier: V5Classifier | None = None) -> None:
        if not accept_unverified_encoder:
            raise PermissionError(
                "Best8 is research-only: pass explicit research acknowledgement"
            )
        self.registry = json.loads(
            (BEST8_DIR / "exp0102_champion_registry.json").read_text(encoding="utf-8")
        )
        self.research = load_trusted_joblib(BEST8_DIR / "research_head_bank_RESEARCH_ONLY.joblib")
        self.v5_bundle = load_trusted_joblib(BEST8_DIR / "v5_model_bundle.joblib")
        if sha256_file(BEST8_SPM_PATH) != BEST8_SPM_SHA256:
            raise ValueError("Best8 reconstructed SentencePiece SHA256 mismatch")
        self.sentencepiece = spm.SentencePieceProcessor(
            model_proto=BEST8_SPM_PATH.read_bytes()
        )
        self.research_sha256 = sha256_file(
            BEST8_DIR / "research_head_bank_RESEARCH_ONLY.joblib"
        )
        self.v5_sha256 = sha256_file(BEST8_DIR / "v5_model_bundle.joblib")
        self.model_sha256 = hashlib.sha256(
            (self.research_sha256 + self.v5_sha256).encode("utf-8")
        ).hexdigest()
        self.thresholds = {
            label: float(self.research["heads"][label]["threshold"])
            if label in BEST8_V14_LABELS
            else float(self.v5_bundle["thresholds"][label])
            for label in LABEL_COLS
        }
        self._v5 = v5_classifier if v5_classifier is not None else V5Classifier()
        self._lock = threading.RLock()

    def _embed(self, text: str) -> tuple[np.ndarray, np.ndarray]:
        encoder = self._v5.embedding_model
        v5_embedding = np.asarray(
            encoder.encode([text], normalize_embeddings=True, show_progress_bar=False),
            dtype=np.float32,
        )
        # V14 historical training used a reconstructed SentencePiece path at
        # 128 tokens, not the original V5 FastTokenizer path.
        token_ids = (
            [0]
            + self.sentencepiece.encode(text, out_type=int)[:126]
            + [2]
        )
        auto_model = encoder[0].auto_model
        device = next(auto_model.parameters()).device
        input_ids = torch.tensor([token_ids], dtype=torch.long, device=device)
        attention_mask = torch.ones_like(input_ids)
        # Historical V14 cache: BOS + 126 SentencePiece IDs + EOS; mean/normalize.
        # Never call SentenceTransformer.encode() for this V14 research path.
        with torch.no_grad():
            hidden = auto_model(
                input_ids=input_ids, attention_mask=attention_mask
            ).last_hidden_state
            research_embedding = hidden.mean(dim=1)
            research_embedding = torch.nn.functional.normalize(
                research_embedding, p=2, dim=1
            )
        research_embedding = np.asarray(
            research_embedding.cpu().numpy(), dtype=np.float32
        )[0]
        return research_embedding, v5_embedding

    def predict_all_dimensions(self, text: str, context: str = "") -> dict[str, float]:
        del context  # Best8 historical heads were trained on prompt-only text.
        research_embedding, v5_embedding = self._embed(text)
        word = self.research["word_vectorizer"].transform([text])
        char = self.research["char_vectorizer"].transform([text])
        lexical = hstack([word, char], format="csr")
        embedding = csr_matrix(research_embedding.astype(np.float64))
        early = hstack([lexical, 2.0 * embedding], format="csr")
        scores: dict[str, float] = {}
        for label in LABEL_COLS:
            if label in BEST8_V5_LABELS:
                value = float(
                    self.v5_bundle["estimators"][label].predict_proba(
                        np.asarray(v5_embedding, dtype=np.float64)
                    )[0, 1]
                )
                if not math.isfinite(value) or not 0.0 <= value <= 1.0:
                    raise ValueError(f"invalid Best8 V5 score for {label}")
                scores[label] = value
                continue

            head = self.research["heads"][label]
            family = head["family"]
            if family == "F0_EMBED_LR":
                value = head["estimators"]["emb"].predict_proba(embedding)[0, 1]
            elif family == "F1_EARLY_LR":
                value = head["estimators"]["early"].predict_proba(early)[0, 1]
            elif family == "F2_LATE_FUSION":
                alpha = float(head["alpha"])
                value = alpha * head["estimators"]["emb"].predict_proba(embedding)[0, 1] + (
                    1.0 - alpha
                ) * head["estimators"]["lex"].predict_proba(lexical)[0, 1]
            else:
                raise ValueError(f"unknown Best8 family for {label}: {family}")
            value = float(value)
            if not math.isfinite(value) or not 0.0 <= value <= 1.0:
                raise ValueError(f"invalid Best8 score for {label}")
            scores[label] = value
        return scores

    def model_mapping(self) -> dict[str, dict[str, Any]]:
        return {
            label: {
                "source": (
                    "V14_HISTORICAL_RESEARCH_ONLY"
                    if label in BEST8_V14_LABELS
                    else "OFFICIAL_V5_FROZEN"
                ),
                "head_family": (
                    self.research["heads"][label]["family"]
                    if label in BEST8_V14_LABELS
                    else "V5_E5_LOGREG"
                ),
                "input": (
                    "prompt_only_reconstructed_spm_128_mean_normalize_plus_lexical"
                    if label in BEST8_V14_LABELS
                    else "prompt_text_original_length_v5_embedding"
                ),
                "threshold": float(self.thresholds[label]),
                "artifact_sha256": (
                    self.research_sha256
                    if label in BEST8_V14_LABELS
                    else self.v5_sha256
                ),
            }
            for label in LABEL_COLS
        }


class HybridH1Classifier(BaseResearchClassifier):
    model_id = "hybrid_h1"
    preprocessing_version = "per_dimension_source_specific_v1"
    encoder_status = "RESEARCH_UNVERIFIED_BEST8_ENCODER_PARITY"

    def __init__(self, *, accept_unverified_encoder: bool = False) -> None:
        self.candidate_c = CandidateCClassifier()
        self.best8 = Best8Classifier(accept_unverified_encoder=accept_unverified_encoder)
        self.thresholds = {
            label: (
                self.candidate_c.thresholds[label]
                if HYBRID_H1_SOURCE[label] == "candidate_c"
                else self.best8.thresholds[label]
            )
            for label in LABEL_COLS
        }
        self.model_sha256 = hashlib.sha256(
            (
                self.candidate_c.model_sha256 + self.best8.model_sha256
            ).encode("utf-8")
        ).hexdigest()

    def predict_all_dimensions(self, text: str, context: str = "") -> dict[str, float]:
        candidate_scores = self.candidate_c.predict_all_dimensions(text, context)
        best8_scores = self.best8.predict_all_dimensions(text, context)
        return {
            label: (
                candidate_scores[label]
                if HYBRID_H1_SOURCE[label] == "candidate_c"
                else best8_scores[label]
            )
            for label in LABEL_COLS
        }

    def model_mapping(self) -> dict[str, dict[str, Any]]:
        return {
            label: {
                "source": HYBRID_H1_SOURCE[label],
                "threshold": float(self.thresholds[label]),
                "artifact_sha256": (
                    self.candidate_c.model_sha256
                    if HYBRID_H1_SOURCE[label] == "candidate_c"
                    else self.best8.model_sha256
                ),
            }
            for label in LABEL_COLS
        }



class BestPerDimensionClassifier(BaseResearchClassifier):
    """Deploy eight heads selected independently from the FOUR frozen backends.

    Selection is a fixed validation-time routing table, NOT an attempt to
    compare incomparable confidence scores for each new prompt. This model
    remains research-status until the V14 tokenizer parity is established.
    """
    model_id = "best_per_dimension"
    preprocessing_version = "frozen_validation_per_label_v1"
    encoder_status = "RESEARCH_BEST8_TOKENIZER_PARITY_UNVERIFIED"

    def __init__(self, *, accept_unverified_encoder: bool = False) -> None:
        from .head_selector import load_frozen_selection, SELECTION_MANIFEST_PATH

        if not accept_unverified_encoder:
            raise PermissionError(
                "Per-dimension selection includes Best8 research heads: "
                "explicit --acknowledge-research required"
            )
        manifest = load_frozen_selection()
        self.selection_manifest = manifest
        self.head_sources = dict(manifest["selected_backend_by_dimension"])
        self._resolved = {
            dim: HYBRID_H1_SOURCE[backend] if backend == "hybrid_h1" else backend
            for dim, backend in self.head_sources.items()
        }
        used = set(self._resolved.values())
        # The full encoder is large; compose all selected heads over ONE V5/E5 instance.
        shared_v5 = V5Classifier()
        self.candidate_c = (
            CandidateCClassifier(v5_classifier=shared_v5)
            if "candidate_c" in used else None
        )
        self.best8 = (
            Best8Classifier(accept_unverified_encoder=True, v5_classifier=shared_v5)
            if "best8" in used else None
        )
        self._v5 = shared_v5
        components = {
            "candidate_c": self.candidate_c,
            "best8": self.best8,
            "v5": self._v5,
        }
        self.thresholds = {
            dim: float(components[self._resolved[dim]].thresholds[dim])
            for dim in LABEL_COLS
        }
        # Default remains the chosen frozen head. Validation-derived threshold
        # requires explicit opt-in until the team's reasoning label policy is reconciled.
        from .reasoning_policy import load_calibration
        self.reasoning_base_threshold = self.thresholds['reasoning']
        self.reasoning_calibrated_validation_f1 = None
        self.reasoning_calibration_mode = os.getenv('SMARTTOKEN_REASONING_CALIBRATION', 'off').strip().lower()
        if self.reasoning_calibration_mode not in ('off', 'v051'):
            raise ValueError('SMARTTOKEN_REASONING_CALIBRATION must be off or v051')
        if self.reasoning_calibration_mode == 'v051':
            cfg = load_calibration()
            if self._resolved['reasoning'] != cfg['head_backend'] or (
                abs(self.reasoning_base_threshold - cfg['original_threshold']) > 1e-6
            ):
                raise ValueError('reasoning calibration only applies to the frozen Candidate C head')
            self.thresholds['reasoning'] = float(cfg['candidate_threshold'])
            self.reasoning_calibrated_validation_f1 = float(cfg['proposed_validation']['f1'])
        self.reasoning_guard_enabled = os.getenv('SMARTTOKEN_REASONING_GUARD', 'off').strip().lower() == 'on'
        self.selection_manifest_sha256 = sha256_file(SELECTION_MANIFEST_PATH)
        component_hashes = "".join(
            f"{backend}:{components[backend].model_sha256};"
            for backend in sorted(used)
        )
        self.model_sha256 = hashlib.sha256(
            (self.selection_manifest_sha256 + component_hashes +
             f'reasoning_calibration={self.reasoning_calibration_mode}:' +
             f'guard={self.reasoning_guard_enabled}').encode('utf-8')
        ).hexdigest()

    def _predict_v5_raw(self, text: str, context: str) -> dict[str, float]:
        # V5 inference uses context + USER boundary, unlike Best8's
        # prompt-only reconstructed tokenizer path.
        model_text = context + "\nUSER:\n" + text
        features = self._v5.embedding_model.encode(
            [model_text], normalize_embeddings=True, show_progress_bar=False
        )
        return {
            dim: float(self._v5.estimators[dim].predict_proba(features)[0, 1])
            for dim in LABEL_COLS
        }

    def predict_all_dimensions(self, text: str, context: str = "") -> dict[str, float]:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("text must be nonempty")
        cache: dict[str, dict[str, float]] = {}
        needed = set(self._resolved.values())
        if "candidate_c" in needed:
            cache["candidate_c"] = self.candidate_c.predict_all_dimensions(text, context)
        if "best8" in needed:
            cache["best8"] = self.best8.predict_all_dimensions(text, context)
        if "v5" in needed:
            cache["v5"] = self._predict_v5_raw(text, context)
        selected: dict[str, float] = {}
        for label in LABEL_COLS:
            score = float(cache[self._resolved[label]][label])
            if not math.isfinite(score) or not 0.0 <= score <= 1.0:
                raise ValueError(f"invalid selected head score for {label}")
            selected[label] = score
        return selected

    def classify(self, text: str, context: str = '') -> dict[str, Any]:
        result = super().classify(text, context)
        if self.reasoning_guard_enabled and 'reasoning' in result['dimensions']:
            from .reasoning_policy import suppress_plain_retrieval_reasoning
            score = result['dimension_confidence']['reasoning']
            if suppress_plain_retrieval_reasoning(text, score, self.thresholds['reasoning']):
                # Negative-only precision guard: does not invent scores or labels.
                result['dimensions'].remove('reasoning')
                del result['dimension_confidence']['reasoning']
        return result

    def model_mapping(self) -> dict[str, dict[str, Any]]:
        """Model provenance/thresholds only; never invent a quality score."""
        return {
            label: {
                "selected_backend": self.head_sources[label],
                "effective_backend": self._resolved[label],
                "threshold": self.thresholds[label],
                "threshold_policy": (self.reasoning_calibration_mode if label == 'reasoning' else 'frozen_head'),
                "base_head_threshold": (self.reasoning_base_threshold if label == 'reasoning' else self.thresholds[label]),
                "negative_precision_guard": (self.reasoning_guard_enabled if label == 'reasoning' else False),
                "validation_f1": self.selection_manifest["per_dimension_validation"][label]["selected_f1"],
                "calibrated_validation_f1": (
                    self.reasoning_calibrated_validation_f1 if label == "reasoning" else None
                ),
                "validation_positive_support": self.selection_manifest["per_dimension_validation"][label]["positive_support"],
                "selection_benchmark": self.selection_manifest["benchmark"],
            }
            for label in LABEL_COLS
        }


def build_classifier(
    backend: str = "v5",
    *,
    accept_unverified_encoder: bool = False,
) -> Any:
    if backend == "v5":
        return V5Classifier()
    if backend == "candidate_c":
        return CandidateCClassifier()
    if backend == "best8":
        return Best8Classifier(accept_unverified_encoder=accept_unverified_encoder)
    if backend == "hybrid_h1":
        return HybridH1Classifier(accept_unverified_encoder=accept_unverified_encoder)
    if backend == "best_per_dimension":
        return BestPerDimensionClassifier(accept_unverified_encoder=accept_unverified_encoder)
    raise ValueError(f"unknown classifier backend: {backend}")
