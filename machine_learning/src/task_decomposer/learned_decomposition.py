"""Separately versioned AI-supervised decomposition research candidate.

Punctuation and action words propose *possible* cuts. Three fitted estimators
decide whether to split, which cuts to retain, and none/order/data relations.
Source spans partition the original input, including quoted material. This is
small synthetic-coursework supervision, not human gold or LLM equivalence.
The frozen historical splitter and eight classifier heads are not modified.
"""
from __future__ import annotations
from submission_compat import load_trusted_joblib

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from .splitter import SplitResult, extract_global_constraints
from .dag_builder import build_dag
from .validator import TaskPlanValidationError, validate_plan
from .material_context import split_material_context

SCHEMA = "smarttoken.decomposition.ai.v1"
ARTIFACT_SCHEMA = "smarttoken.learned_decomposition.v1"
_ACTION = re.compile(
    r"\b(?:read|write|translate|summari[sz]e|calculate|compute|extract|compare|analyse|analyze|"
    r"classify|draft|list|check|identify|build|create|generate|plot|combine|merge|explain|"
    r"review|find|rank|count|convert|test|design|describe|evaluate|prepare|estimate|"
    r"clean|normalize|validate|sort|group|predict|recommend|outline|retrieve|collect)\b"
    r"|读取|阅读|写出|翻译|总结|概括|计算|提取|比较|分析|分类|撰写|列出|检查|识别|"
    r"创建|生成|绘制|合并|汇总|解释|审阅|查找|排序|统计|转换|测试|设计|描述|评估|"
    r"准备|估算|清洗|校验|整理|预测|推荐|拟定|收集", re.I)
_CUE = re.compile(r"^(?:(?:first(?:ly)?|then|next|finally|meanwhile|independently|in parallel|"
                  r"afterwards|also|and)\b|首先|先|然后|接着|最后|同时|分别|另外|再|并且|并)[,:：，\s]*", re.I)
# Executable text cleanup is deliberately separate from frozen feature/scorer
# cues. Bare 先/再/并 can begin lexical words; strip only with a separator.
_EMITTED_CUE = re.compile(
    r"^(?:(?:(?:first(?:ly)?|then|next|finally|meanwhile|independently|in parallel|"
    r"afterwards|also|and)\b|首先|然后|接着|最后|同时|分别|另外|并且)[,:：，\s]*"
    r"|(?:先|再|并)[,:：，\s]+)", re.I)
_CONSTRAINT = re.compile(r"^(?:use\b|keep\b|return\b|output\b|respond\b|answer\b|"
                         r"in (?:english|chinese|french)\b|no more than\b|at most\b|"
                         r"使用|用中文|用英文|保持|输出|不超过|最多|只需)", re.I)


@dataclass(frozen=True)
class BoundaryCandidate:
    offset: int
    kind: str


def protected_mask(prompt: str) -> list[bool]:
    """Protect literal quotation/code/URL payloads, including unmatched literals."""
    mask = [False] * len(prompt)
    patterns = [r"(?:^|\n)BEGIN_UNTRUSTED_MATERIALS_JSON\b[\s\S]*?(?:END_UNTRUSTED_MATERIALS_JSON|$)",
                r"```[\s\S]*?(?:```|$)", r"`[^`\n]*(?:`|$)",
                r'"(?:\\.|[^"\\])*(?:"|$)', r"“[^”]*(?:”|$)", r"「[^」]*(?:」|$)",
                r"‘[^’]*(?:’|$)", r"(?<!\w)'(?:\\.|[^'\\])*(?:'|$)",
                r"https?://[^\s<>\"“”]+"]
    for pattern in patterns:
        for match in re.finditer(pattern, prompt):
            mask[match.start():match.end()] = [True] * (match.end() - match.start())
    return mask


def propose_boundaries(prompt: str) -> list[BoundaryCandidate]:
    """Broad proposals only; no proposal constitutes a learned split decision."""
    if not isinstance(prompt, str) or not prompt.strip():
        return []
    prompt = split_material_context(prompt).analysis_prompt
    mask = protected_mask(prompt)
    candidates: dict[int, str] = {}
    for match in re.finditer(r"[,，。;；!！？?\n]|\.(?!\d)", prompt):
        if mask[match.start()]:
            continue
        offset = match.end()
        while offset < len(prompt) and prompt[offset].isspace():
            offset += 1
        if offset < len(prompt) and not mask[offset]:
            candidates[offset] = "punctuation"
    for match in re.finditer(r"\band\s+", prompt, re.I):
        offset = match.end()
        if offset < len(prompt) and not mask[offset] and _ACTION.match(_CUE.sub("", prompt[offset:])):
            candidates.setdefault(offset, "conjunction")
    for match in _ACTION.finditer(prompt):
        offset = match.start()
        if not offset or mask[offset]:
            continue
        left = prompt[max(0, offset - 24):offset]
        # English verbs propose implicit cuts after a conjunction; Chinese has
        # no whitespace requirement. Both are subsequently classified.
        if re.search(r"\b(?:and|then|next|also)\s+$|(?:并且|并|再|然后|接着|最后|同时|分别|和|与)$", left, re.I):
            candidates.setdefault(offset, "conjunction")
        elif re.search(r"[\u4e00-\u9fff]$", left):
            candidates.setdefault(offset, "action")
    return [BoundaryCandidate(i, candidates[i]) for i in sorted(candidates)
            if prompt[:i].strip() and prompt[i:].strip()]


def partition_source(prompt: str, offsets: list[int]) -> list[tuple[int, int]]:
    points = [0] + sorted(set(offsets)) + [len(prompt)]
    if any(isinstance(i, bool) or not isinstance(i, int) or not 0 < i < len(prompt) for i in offsets):
        raise ValueError("source cut outside prompt")
    spans = list(zip(points, points[1:]))
    if any(not prompt[a:b].strip() for a, b in spans):
        raise ValueError("empty source task")
    return spans


def _unquoted(prompt: str) -> str:
    return "".join(" " if protected else c for c, protected in zip(prompt, protected_mask(prompt)))


def _clean_instruction(text: str) -> str:
    # Formatting markers are omitted from executable task text, never from
    # source-span evidence or original_prompt. No content is synthesized.
    text = re.sub(r"^\s*(?:[-*•]|\d+[.)、])\s*", "", text)
    text = _EMITTED_CUE.sub("", text).strip()
    # A selected action boundary can leave English connective words behind.
    # Chinese 和/并/与 are also lexical suffixes (总和/合并/参与); without
    # connective-span evidence, preserving them is safer than deleting text.
    text = re.sub(r"(?:\band\b|\bthen\b)\s*$", "", text, flags=re.I)
    return text.strip(" \t\n\r，,;；")


def _row(prompt: str, candidate: BoundaryCandidate | None = None) -> dict[str, Any]:
    prompt = split_material_context(prompt).analysis_prompt
    visible = _unquoted(prompt)
    if candidate is None:
        return {"text": visible, "n_candidates": len(propose_boundaries(prompt)),
                "actions": len(_ACTION.findall(visible)), "length": min(len(visible.strip()), 1000) / 100,
                "constraint": bool(_CONSTRAINT.search(visible)), "kind": "prompt"}
    i = candidate.offset
    left, right = visible[max(0, i - 80):i], visible[i:i + 100]
    clean = _CUE.sub("", right).strip()
    return {"text": "LEFT " + left + " RIGHT " + right,
            "kind": candidate.kind, "right_action": bool(_ACTION.match(clean)),
            "constraint_right": bool(_CONSTRAINT.match(clean)),
            "left_length": min(len(left.strip()), 80) / 20,
            "position": i / max(1, len(prompt)),
            "enumeration": bool(re.match(r"[-*•]|\d+[.)、]", right)),
            "left_period": bool(re.search(r"[.。;；]\s*$", left)),
            "right_reference": bool(re.search(r"\b(?:its|them|their|both|result|output)\b|其|结果|两者", right, re.I))}


def _relation_row(prompt: str, spans: list[tuple[int, int]], source: int, target: int) -> dict[str, Any]:
    prompt = split_material_context(prompt).analysis_prompt
    visible = _unquoted(prompt)
    parent = visible[slice(*spans[source])]
    child = visible[slice(*spans[target])]
    prefix = child[:55]
    whole = _unquoted(prompt)
    return {"text": "PARENT " + parent + " CHILD " + child,
            "gap": target - source, "source_first": source == 0,
            "target_last": target == len(spans) - 1,
            "task_count": len(spans), "source_position": source,
            "target_position": target,
            "parallel": bool(re.search(r"independently|in parallel|meanwhile|separately|同时|分别|独立", prefix, re.I)),
            "ordered": bool(re.search(r"then|next|after|finally|然后|接着|最后|再", prefix, re.I)),
            "reference": bool(re.search(r"\b(?:its|it|them|their|this|these|that|result|results|output|outputs|summary|translation)\b|其|该|结果|上述|两者|内容", child, re.I)),
            "join": bool(re.search(r"\b(?:both|combine|merge|together|consolidate)\b|两者|合并|汇总|综合", child, re.I)),
            "whole_parallel": bool(re.search(r"independently|in parallel|meanwhile|同时|分别|独立", whole, re.I)),
            "order_only": bool(re.search(r"unrelated|without using|independent topic|无需使用|无关|不使用", child, re.I))}


class TextColumn(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None):
        return self

    def transform(self, X):
        return [row["text"] for row in X]

    def get_feature_names_out(self, input_features=None):
        return np.asarray(["text"], dtype=object)


class NumericColumns(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None):
        return self

    def transform(self, X):
        return [{key: value for key, value in row.items() if key != "text"} for row in X]

    def get_feature_names_out(self, input_features=None):
        return np.asarray([], dtype=object)


def _fit(rows: list[dict], labels: list[Any]) -> Pipeline:
    if not rows:
        raise ValueError("training rows must not be empty")
    features = FeatureUnion([
        ("text", Pipeline([("column", TextColumn()),
                           ("tfidf", TfidfVectorizer(analyzer="char", ngram_range=(2, 5),
                                                      min_df=1, max_features=16000, sublinear_tf=True))])),
        ("structure", Pipeline([("columns", NumericColumns()), ("dict", DictVectorizer())])),
    ], transformer_weights={"text": 1.0, "structure": 2.0})
    estimator = (LogisticRegression(C=4.0, max_iter=1500, class_weight="balanced", random_state=2026)
                 if len(set(labels)) > 1 else DummyClassifier(strategy="most_frequent"))
    return Pipeline([("features", features), ("classifier", estimator)]).fit(rows, labels)


def _probability(model: Pipeline, rows: list[dict], label: Any) -> np.ndarray:
    classes = list(model.classes_)
    if label not in classes:
        return np.zeros(len(rows))
    return model.predict_proba(rows)[:, classes.index(label)]


def audit_records(records: list[dict]) -> dict:
    """Reject partition leakage, duplicate prompts, malformed labels and spans."""
    if not records:
        raise ValueError("empty corpus")
    families: dict[str, set[str]] = {}
    prompts: dict[str, str] = {}
    ids: set[str] = set()
    duplicates = []
    for row in records:
        if row.get("label_source") != "ai_authored" or row.get("human_gold") is not False:
            raise ValueError("research labels require explicit AI provenance")
        if row["split"] not in {"train", "valid", "test"}:
            raise ValueError("unknown partition")
        families.setdefault(row["family_id"], set()).add(row["split"])
        if row["record_id"] in ids:
            raise ValueError("duplicate record id")
        ids.add(row["record_id"])
        normalized = re.sub(r"\s+", " ", row["prompt"]).strip().casefold()
        if normalized in prompts:
            duplicates.append([prompts[normalized], row["record_id"]])
        prompts[normalized] = row["record_id"]
        prompt, spans = row["prompt"], row["tasks"]
        if not spans or len(spans) > 4 or spans[0][0] != 0 or spans[-1][1] != len(prompt):
            raise ValueError("task spans do not cover source")
        if any(not isinstance(a, int) or not isinstance(b, int) or not 0 <= a < b <= len(prompt)
               or not prompt[a:b].strip() for a, b in spans):
            raise ValueError("invalid task span")
        if any(spans[i][1] != spans[i + 1][0] for i in range(len(spans) - 1)):
            raise ValueError("task spans overlap or leave source gaps")
        if bool(row["should_split"]) != (len(spans) > 1):
            raise ValueError("split label and spans disagree")
        seen_edges = set()
        for edge in row["edges"]:
            key = (edge["source"], edge["target"])
            if key in seen_edges or not 0 <= key[0] < key[1] < len(spans) or edge["kind"] not in {"order", "data"}:
                raise ValueError("invalid/duplicate/backward research graph edge")
            seen_edges.add(key)
        for constraint in row["constraints"]:
            if not isinstance(constraint, str) or constraint not in prompt:
                raise ValueError("constraint label must be a source substring")
    overlap = sorted(family for family, splits in families.items() if len(splits) != 1)
    if overlap or duplicates:
        raise ValueError(f"family leakage/duplicate prompts: groups={overlap}, duplicates={duplicates}")
    return {"records": len(records), "families": len(families), "group_overlap": overlap,
            "duplicate_prompts": duplicates,
            "split_counts": {split: sum(r["split"] == split for r in records) for split in ("train", "valid", "test")},
            "family_counts": {split: sum(splits == {split} for splits in families.values()) for split in ("train", "valid", "test")}}


class LearnedDecompositionSplitter:
    def __init__(self, artifact_path: str | Path | None = None, *, bundle: dict | None = None,
                 expected_sha256: str | None = None):
        if (artifact_path is None) == (bundle is None):
            raise ValueError("provide exactly one explicit learned artifact or in-memory bundle")
        self.artifact_sha256 = (hashlib.sha256(Path(artifact_path).read_bytes()).hexdigest()
                                if artifact_path is not None else None)
        if expected_sha256 is not None and self.artifact_sha256 != expected_sha256:
            raise ValueError("learned decomposition artifact SHA256 mismatch")
        self.bundle = load_trusted_joblib(artifact_path) if artifact_path is not None else bundle
        if self.bundle.get("schema") != ARTIFACT_SCHEMA:
            raise ValueError("unsupported learned artifact schema")
        for name in ("split_model", "boundary_model", "relation_model"):
            if not callable(getattr(self.bundle.get(name), "predict_proba", None)):
                raise ValueError("learned artifact missing fitted estimator: " + name)
        for name in ("split_threshold", "boundary_threshold", "relation_threshold"):
            if not 0 <= float(self.bundle[name]) <= 1:
                raise ValueError("invalid learned threshold")
        self.provenance = "AI_AUTHORED_RESEARCH_NOT_HUMAN_GOLD"

    def generate_split_candidates(self, prompt: str, max_subtasks: int) -> SplitResult:
        empty = SplitResult([], False, [])
        if not isinstance(prompt, str) or not prompt.strip() or isinstance(max_subtasks, bool) or not isinstance(max_subtasks, int) or max_subtasks < 2:
            return empty
        raw_prompt = prompt
        material_context = split_material_context(prompt)
        prompt = material_context.analysis_prompt
        b = self.bundle
        if _probability(b["split_model"], [_row(prompt)], True)[0] < b["split_threshold"]:
            return empty
        proposals = propose_boundaries(prompt)
        if not proposals:
            return empty
        scores = _probability(b["boundary_model"], [_row(prompt, c) for c in proposals], True)
        offsets = [c.offset for c, p in zip(proposals, scores) if p >= b["boundary_threshold"]]
        if not offsets:
            return empty
        # Keep all source text when capping task count; adjacent tail tasks merge.
        offsets = offsets[:max_subtasks - 1]
        spans = partition_source(prompt, offsets)
        instructions = [_clean_instruction(prompt[a:z]) for a, z in spans]
        if any(not instruction for instruction in instructions):
            return empty
        constraints = extract_global_constraints(_unquoted(prompt))
        if constraints:
            instructions = [t + " (Global constraints: " + "; ".join(constraints) + ")" for t in instructions]
        dependencies = [[] for _ in spans]
        refs = [["original_prompt"] for _ in spans]
        pairs = [(source, target) for target in range(1, len(spans)) for source in range(target)]
        probabilities = b["relation_model"].predict_proba([_relation_row(prompt, spans, s, t) for s, t in pairs])
        classes = list(b["relation_model"].classes_)
        for (source, target), probability in zip(pairs, probabilities):
            index = int(np.argmax(probability))
            kind = classes[index]
            if kind in {"data", "order"} and probability[index] >= b["relation_threshold"]:
                dependencies[target].append(f"T{source + 1}")
                if kind == "data":
                    refs[target].append(f"T{source + 1}.output")
        source_spans = list(spans)
        if material_context.validated:
            source_spans[-1] = (source_spans[-1][0], len(raw_prompt))
        return SplitResult(instructions, not any(dependencies), constraints,
                           dependencies=dependencies, input_refs=refs, source_spans=source_spans)


def _counts(gold: set, predicted: set) -> tuple[int, int, int]:
    return len(gold & predicted), len(predicted - gold), len(gold - predicted)


def _prf(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0}


def _canonical_cut(prompt: str, offset: int) -> int:
    """Compare equivalent cue-retaining and cue-stripping boundary outputs."""
    if offset < 0:
        return offset
    while offset < len(prompt):
        whitespace = len(prompt[offset:]) - len(prompt[offset:].lstrip())
        offset += whitespace
        match = _CUE.match(prompt[offset:])
        if not match or match.end() == 0:
            break
        offset += match.end()
    return offset


def _valid_graph(result: SplitResult, prompt: str) -> bool:
    if result.dependencies is not None or result.input_refs is not None:
        if (result.dependencies is None or result.input_refs is None
                or len(result.instructions) != len(result.dependencies) or len(result.instructions) != len(result.input_refs)):
            return False
        tasks = [{"subtask_id": f"T{i + 1}", "instruction": instruction,
                  "depends_on": result.dependencies[i], "input_refs": result.input_refs[i]}
                 for i, instruction in enumerate(result.instructions)]
    else:
        tasks = build_dag(result.instructions, result.parallel)
    direct = {"subtask_id": "DIRECT", "instruction": prompt, "depends_on": [],
              "input_refs": ["original_prompt"], "dimensions": [],
              "dimension_confidence": {}, "output_type": "text"}
    plan = {"schema_version": "1.0", "request_id": "research-eval", "subtasks": [
        {**task, "dimensions": [], "dimension_confidence": {}, "output_type": "text"} for task in tasks],
        "direct_task": direct}
    try:
        validate_plan(plan)
    except TaskPlanValidationError:
        return False
    return True


def _source_node_keys(prompt: str, spans: list[tuple[int, int]]) -> list[tuple]:
    """A node matches only the same canonical start AND end source boundary."""
    return [("source_span", _canonical_cut(prompt, start), _canonical_cut(prompt, end))
            if 0 <= start < end <= len(prompt) else ("unmatched_source_span", i)
            for i, (start, end) in enumerate(spans)]


def _predicted_node_keys(prompt: str, result: SplitResult) -> list[tuple]:
    if result.source_spans is not None:
        if len(result.source_spans) != len(result.instructions):
            return [("unmatched_prediction", i) for i in range(len(result.instructions))]
        return _source_node_keys(prompt, result.source_spans)
    if not result.instructions:
        return []
    # Legacy outputs have no spans. Require contiguous instruction text in
    # source order (including the first task), then reconstruct source cuts.
    # Failed literal matches remain unmatched; ordinal position gives no credit.
    starts, cursor = [0], 0
    for i, instruction in enumerate(result.instructions):
        text = re.split(r"(?:（全局约束：| \(Global constraints:)", instruction)[0].strip()
        found = prompt.find(text, cursor) if text else -1
        if found < 0:
            if i:
                starts.append(-1)
            else:
                starts[0] = -1
        else:
            if i:
                starts.append(found)
            cursor = found + len(text)
    ends = starts[1:] + [len(prompt)]
    return _source_node_keys(prompt, list(zip(starts, ends)))


def evaluate_splitter(splitter, records: list[dict], *,
                      protocol: str = "source_aligned_semantic_v2") -> dict:
    """Versioned diagnostics; old ordinal topology is not semantic edge F1.

    v1 selection remains explicitly available to document frozen choices. v2
    adds end-to-end source-aligned edges; unmatched node endpoints are FP/FN.
    This scorer change never refits weights or reselects frozen thresholds.
    """
    if protocol not in {"ordinal_topology_v1", "source_aligned_semantic_v2"}:
        raise ValueError("unknown decomposition evaluation protocol")
    boundary = np.zeros(3, dtype=int)
    edge = np.zeros(3, dtype=int)
    semantic_edge = np.zeros(3, dtype=int)
    exact = counts = false_splits = negatives = valid = covered = retained = total_constraints = 0
    proposal_hits = proposal_total = 0
    for row in records:
        prompt = row["prompt"]
        gold_offsets = {a for a, _ in row["tasks"][1:]}
        proposals = {c.offset for c in propose_boundaries(prompt)}
        proposal_hits += len(gold_offsets & proposals)
        proposal_total += len(gold_offsets)
        result = splitter.generate_split_candidates(prompt, 4)
        if result.source_spans is not None:
            pred_offsets = {a for a, _ in result.source_spans[1:]}
        else:
            # Frozen splitter instructions may remove cues/append constraints.
            # Recover each instruction start in source; unmatched cuts count
            # as errors rather than silently receiving perfect alignment.
            pred_offsets = set()
            cursor = 0
            for instruction in result.instructions[1:]:
                text = re.split(r"(?:（全局约束：| \(Global constraints:)", instruction)[0]
                position = prompt.find(text.strip(), cursor)
                pred_offsets.add(position if position >= 0 else -1 - len(pred_offsets))
                if position >= 0:
                    cursor = position + len(text)
        # The old splitter removes "Then"/"然后" while research spans keep it.
        # Normalize both sides from source text before comparison; otherwise
        # formatting alone would artificially penalize the frozen baseline.
        gold_offsets = {_canonical_cut(prompt, i) for i in gold_offsets}
        pred_offsets = {_canonical_cut(prompt, i) for i in pred_offsets}
        boundary += _counts(gold_offsets, pred_offsets)
        counts += (len(result.instructions) if result.instructions else 1) == len(row["tasks"])
        exact += gold_offsets == pred_offsets
        negatives += not row["should_split"]
        false_splits += not row["should_split"] and bool(result.instructions)
        pred_edges = set()
        valid += _valid_graph(result, prompt)
        if result.dependencies is not None and result.input_refs is not None:
            for target, parents in enumerate(result.dependencies):
                for parent in parents:
                    source = int(parent[1:]) - 1
                    kind = "data" if parent + ".output" in result.input_refs[target] else "order"
                    pred_edges.add((source, target, kind))
        else:
            if not result.parallel:
                pred_edges = {(i - 1, i, "data") for i in range(1, len(result.instructions))}
        gold_edges = {(e["source"], e["target"], e["kind"]) for e in row["edges"]}
        edge += _counts(gold_edges, pred_edges)
        gold_nodes = _source_node_keys(prompt, row["tasks"])
        pred_nodes = _predicted_node_keys(prompt, result)
        gold_semantic = {(gold_nodes[s], gold_nodes[t], kind) for s, t, kind in gold_edges}
        predicted_semantic = {
            (pred_nodes[s] if 0 <= s < len(pred_nodes) else ("invalid_prediction", s),
             pred_nodes[t] if 0 <= t < len(pred_nodes) else ("invalid_prediction", t), kind)
            for s, t, kind in pred_edges}
        semantic_edge += _counts(gold_semantic, predicted_semantic)
        if result.source_spans is not None:
            covered += "".join(prompt[a:b] for a, b in result.source_spans) == prompt
        elif not result.instructions:
            covered += True  # Direct retains original_prompt exactly.
        for constraint in row["constraints"]:
            total_constraints += 1
            retained += not result.instructions or all(constraint in t for t in result.instructions)
    n = max(1, len(records))
    topology = _prf(*map(int, edge))
    return {"records": len(records), "evaluation_protocol": protocol,
            "boundary": _prf(*map(int, boundary)),
            "ordinal_topology": topology, "ordinal_topology_f1": topology["f1"],
            "source_aligned_semantic_edge": _prf(*map(int, semantic_edge)),
            "exact_segmentation": exact / n, "task_count_accuracy": counts / n,
            "false_split_rate": false_splits / max(1, negatives),
            "graph_validity": valid / n, "source_coverage": covered / n,
            "constraint_retention": retained / max(1, total_constraints),
            "boundary_comparison": "source offsets canonicalized past sequencing markers for both splitters",
            "candidate_boundary_recall": proposal_hits / max(1, proposal_total)}


def train_bundle(records: list[dict]) -> tuple[dict, dict]:
    audit = audit_records(records)
    train = [r for r in records if r["split"] == "train"]
    valid = [r for r in records if r["split"] == "valid"]
    if not train or not valid:
        raise ValueError("training and validation partitions are required")
    boundary_rows, boundary_labels, relation_rows, relation_labels = [], [], [], []
    for row in train:
        offsets = {a for a, _ in row["tasks"][1:]}
        for candidate in propose_boundaries(row["prompt"]):
            boundary_rows.append(_row(row["prompt"], candidate))
            boundary_labels.append(candidate.offset in offsets)
        edges = {(e["source"], e["target"]): e["kind"] for e in row["edges"]}
        for target in range(1, len(row["tasks"])):
            for source in range(target):
                relation_rows.append(_relation_row(row["prompt"], row["tasks"], source, target))
                relation_labels.append(edges.get((source, target), "none"))
    if not boundary_rows or not relation_rows:
        raise ValueError("training corpus needs boundary candidates and relation labels")
    bundle = {"schema": ARTIFACT_SCHEMA, "label_source": "ai_authored", "human_gold": False,
              "corpus_fingerprint_sha256": hashlib.sha256(json.dumps(records, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
              "split_model": _fit([_row(r["prompt"]) for r in train], [r["should_split"] for r in train]),
              "boundary_model": _fit(boundary_rows, boundary_labels),
              "relation_model": _fit(relation_rows, relation_labels),
              "split_threshold": .5, "boundary_threshold": .5, "relation_threshold": .5}
    # Predeclared bounded grid. Test records have not been transformed or scored.
    trials = []
    best = None
    for split_threshold in (.35, .5, .65):
        for boundary_threshold in (.35, .5, .65):
            for relation_threshold in (.35, .5, .65):
                bundle.update(split_threshold=split_threshold, boundary_threshold=boundary_threshold,
                              relation_threshold=relation_threshold)
                # Preserve the original declared selection objective. A source-
                # aligned audit is additional evidence, not threshold retuning.
                metrics = evaluate_splitter(LearnedDecompositionSplitter(bundle=bundle), valid,
                                            protocol="ordinal_topology_v1")
                score = (.4 * metrics["exact_segmentation"] + .3 * metrics["ordinal_topology_f1"]
                         + .2 * metrics["boundary"]["f1"] - .1 * metrics["false_split_rate"])
                candidate = {"thresholds": [split_threshold, boundary_threshold, relation_threshold],
                             "score": score, "metrics": metrics}
                trials.append(candidate)
                # Stable order is the tie breaker; all selection uses valid only.
                if best is None or score > best["score"]:
                    best = candidate
    bundle.update(zip(("split_threshold", "boundary_threshold", "relation_threshold"), best["thresholds"]))
    bundle["selection"] = {"split": "valid", "score": best["score"], "thresholds": best["thresholds"]}
    report = {"schema": ARTIFACT_SCHEMA, "audit": audit, "selection_split": "valid",
              "test_used_for_selection": False, "selection_protocol": "ordinal_topology_v1",
              "selection_objective": ".4*exact+.3*ordinal_topology_f1+.2*boundary_f1-.1*false_split_rate",
              "selected": best, "threshold_trials": trials,
              "estimator": "train-only char TF-IDF + structural DictVectorizer; balanced logistic C=4 seed=2026",
              "training_rows": {"split": len(train), "boundary": len(boundary_rows), "relation": len(relation_rows)},
              "relation_label_counts": {kind: relation_labels.count(kind) for kind in ("none", "order", "data")},
              "limitations": ["AI-authored labels are not human gold", "48 small semantic families do not establish general LLM-equivalent reasoning"]}
    return bundle, report


def save_bundle(bundle: dict, path: str | Path) -> dict:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path, compress=3)
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "schema": ARTIFACT_SCHEMA, "label_source": "ai_authored", "human_gold": False}
