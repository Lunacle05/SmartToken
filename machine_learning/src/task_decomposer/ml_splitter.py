"""ML-backed splitter using Data B should_split and boundary models."""

from __future__ import annotations
from submission_compat import load_trusted_joblib

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence

import joblib

from .splitter import SplitResult, _looks_chinese, extract_global_constraints


@dataclass(frozen=True)
class _BoundaryMatch:
    start: int
    end: int
    cue: str
    candidate_text: str


class MlSplitter:
    """Use trained Data B models to decide split and boundary validity."""

    def __init__(
        self,
        should_split_model: str | Path,
        boundary_model: str | Path,
    ) -> None:
        # Hash-check the canonical release paths BEFORE executing joblib's
        # pickle loader. The two original 2026-11-05 artifacts are immutable.
        def digest(model_path: str | Path) -> str:
            h = hashlib.sha256()
            with Path(model_path).open("rb") as stream:
                for part in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(part)
            return h.hexdigest()

        structural_hash = "6cd2859302d7045dbfd8fa16f47b1f987425ee963b2f83f6c647d61efe13918f"
        boundary_hash = "f239e94222f4402ef32f146953c440ba107e58ee71828b3927c3ae5ec146ae8e"
        should_hash = digest(should_split_model)
        bound_hash = digest(boundary_model)
        original_pair = should_hash == structural_hash and bound_hash == boundary_hash
        canonical_dir = Path(__file__).resolve().parents[2] / "data/models/dataB_600"
        default_should = canonical_dir / "structural_should_split_bundle.joblib"
        default_bound = canonical_dir / "boundary_gold_independent_bundle.joblib"
        canonical_paths = (
            Path(should_split_model).resolve() == default_should.resolve()
            and Path(boundary_model).resolve() == default_bound.resolve()
        )
        provenance_file = Path(should_split_model).parent / "PROVENANCE.json"
        silver_rebuild = provenance_file.is_file()
        if canonical_paths and not silver_rebuild and not original_pair:
            raise ValueError(
                "Data B canonical models differ from the registered historical SHA256; "
                "do not unpickle unverified release assets"
            )

        self.should_split_bundle = load_trusted_joblib(should_split_model)
        self.boundary_bundle = load_trusted_joblib(boundary_model)
        if not isinstance(self.should_split_bundle, dict):
            raise ValueError("should_split model bundle must be a dictionary")
        if not isinstance(self.boundary_bundle, dict):
            raise ValueError("boundary model bundle must be a dictionary")
        should = self.should_split_bundle
        boundary = self.boundary_bundle
        if (
            "model" not in should
            or "threshold" not in should
            or not hasattr(should["model"], "predict_proba")
            or (should.get("feature") != "structural" and "vectorizer" not in should)
            or "model" not in boundary
            or "vectorizer" not in boundary
            or "threshold" not in boundary
            or not hasattr(boundary["model"], "predict_proba")
        ):
            raise ValueError("Data B bundles lack required trained model / feature / threshold fields")
        for name, bundle in (("should_split", should), ("boundary", boundary)):
            threshold = float(bundle["threshold"])
            if not 0 <= threshold <= 1:
                raise ValueError(f"{name} threshold must be in [0,1]")

        self.provenance = (
            "SILVER_REBUILT_ML_NOT_GOLD" if silver_rebuild
            else "HISTORICAL_REGISTERED_DATA_B_SHA256_VERIFIED" if original_pair
            else "TRAINED_ML_BUNDLE_PROVENANCE_UNVERIFIED"
        )

    def _boundary_matches(self, prompt: str) -> List[_BoundaryMatch]:
        # Keep this cue set aligned with the rule splitter and Data B builder.
        cue_pattern = re.compile(
            r"首先|然后|接着|其次|最后|再|同时|分别|另外|此外|并且|"
            r"第[一二三四五六七八九十\d]+步|first|second|third|fourth|then|next|"
            r"after that|finally|lastly|meanwhile|at the same time|also|additionally",
            re.IGNORECASE,
        )
        matches: List[_BoundaryMatch] = []
        for match in cue_pattern.finditer(prompt):
            start = max(0, match.start() - 40)
            end = min(len(prompt), match.end() + 40)
            matches.append(
                _BoundaryMatch(
                    start=match.start(),
                    end=match.end(),
                    cue=match.group(0),
                    candidate_text=prompt[start:end],
                )
            )
        return matches

    def _should_split(self, prompt: str) -> bool:
        # Both structural-feature and TF-IDF bundles use this shared entrypoint.
        return self._should_split_probability(prompt) >= float(
            self.should_split_bundle["threshold"]
        )

    def _should_split_probability(self, prompt: str) -> float:
        model = self.should_split_bundle["model"]
        if self.should_split_bundle.get("feature") == "structural":
            return float(model.predict_proba([prompt])[0, 1])
        vectorizer = self.should_split_bundle["vectorizer"]
        return float(model.predict_proba(vectorizer.transform([prompt]))[0, 1])

    def _selected_boundaries(self, prompt: str) -> List[_BoundaryMatch]:
        vectorizer = self.boundary_bundle["vectorizer"]
        model = self.boundary_bundle["model"]
        threshold = float(self.boundary_bundle["threshold"])
        candidates = self._boundary_matches(prompt)
        if not candidates:
            return []
        texts = [candidate.candidate_text for candidate in candidates]
        probabilities = model.predict_proba(vectorizer.transform(texts))[:, 1]
        return [
            candidate
            for candidate, probability in zip(candidates, probabilities)
            if probability >= threshold
        ]

    @staticmethod
    def _instructions_from_boundaries(
        prompt: str,
        boundaries: Sequence[_BoundaryMatch],
    ) -> List[str]:
        instructions: List[str] = []
        cursor = 0
        for boundary in boundaries:
            instruction = prompt[cursor : boundary.start].strip()
            instruction = instruction.strip("，。；;!？? \t\r\n")
            if instruction:
                instructions.append(instruction)
            cursor = boundary.end
        tail = prompt[cursor:].strip().strip("，。；;!？? \t\r\n")
        if tail:
            instructions.append(tail)
        if instructions:
            # "先" / "first" can precede the first action but is not an action.
            instructions[0] = re.sub(
                r"^(?:先|首先|第一步)[：:\s]*", "", instructions[0]
            ).strip()
        return instructions

    def generate_split_candidates(self, prompt: str, max_subtasks: int) -> SplitResult:
        if not isinstance(prompt, str) or not prompt.strip():
            return SplitResult([], False, [])
        if not isinstance(max_subtasks, int) or isinstance(max_subtasks, bool) or max_subtasks < 2:
            return SplitResult([], False, [])
        split_probability = self._should_split_probability(prompt)
        split_threshold = float(self.should_split_bundle["threshold"])
        selected = self._selected_boundaries(prompt)

        # Keep the primary decision with should_split. When it is only
        # marginally below the threshold, use boundary evidence from the
        # second ML model rather than silently falling back to a rule.
        if split_probability < split_threshold:
            uncertainty_margin = 0.10
            in_uncertainty_band = (
                split_threshold - uncertainty_margin
                <= split_probability
                < split_threshold
            )
            if not (in_uncertainty_band and selected):
                return SplitResult([], False, [])

        if not selected:
            return SplitResult([], False, [])

        instructions = self._instructions_from_boundaries(prompt, selected)
        if len(instructions) < 2:
            return SplitResult([], False, [])

        parallel_cues = {"同时", "分别", "meanwhile", "at the same time"}
        parallel = all(boundary.cue.lower() in parallel_cues for boundary in selected)

        if len(instructions) > max_subtasks:
            chinese = _looks_chinese(prompt)
            separator = "；" if chinese else "; "
            while len(instructions) > max_subtasks:
                instructions[-2] = separator.join([instructions[-2], instructions[-1]])
                instructions.pop()

        constraints = extract_global_constraints(prompt)
        if constraints:
            chinese = _looks_chinese(prompt)
            prefix = "全局约束：" if chinese else "Global constraints: "
            suffix = prefix + ("；" if chinese else "; ").join(constraints)
            if chinese:
                suffix = "（" + suffix + "）"
            else:
                suffix = " (" + suffix + ")"
            instructions = [instruction + suffix for instruction in instructions]

        return SplitResult(instructions, parallel, constraints)
