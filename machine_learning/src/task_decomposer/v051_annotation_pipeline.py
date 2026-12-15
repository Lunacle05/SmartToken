"""Policy v0.5.1 rare-dimension curation, isolated from frozen inference.

This module *never* overwrites the frozen V5/Candidate C/Best8/Hybrid artifacts,
original Parquets, formal TaskPlan schema, or historical train/test splits.
All AI suggestions are target-dimension-only development supervision. Other
seven labels remain UNOBSERVED rather than assumed 0 or 1.

Source pools are supplied by the team, and re-checked against their immutable
sample_id + message + context + origin_split keys before use.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable, Mapping

POLICY_VERSION = "v0.5.1"
LABELS = (
    "coding", "math", "reasoning", "knowledge", "multimodal",
    "multilingual", "agents", "instruction_following",
)
RARE_DIMS = ("multilingual", "multimodal", "agents")
INPUT_FILENAMES = {
    "multilingual": "01_multilingual_ALL_pool_review_candidates.csv",
    "multimodal": "02_multimodal_ALL_pool_review_candidates.csv",
    "agents": "03_agents_ALL_pool_review_candidates.csv",
}
SOURCE_CLASS = "USER_ACCEPTED_AI_POLICY_SUGGESTION_PROVISIONAL_NOT_GOLD"
MODEL_EXPOSURE = "UNKNOWN_DO_NOT_CLAIM_BLIND"


def digest_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for part in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def _normal(text: object) -> str:
    return " ".join(str(text or "").casefold().split())


def _stable_key(value: object) -> str:
    return hashlib.sha256(("v051_curate:" + str(value)).encode("utf-8")).hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with Path(path).open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _value(x: object) -> str:
    if x is None: return ""
    try:
        import math
        if isinstance(x, float) and math.isnan(x): return ""
    except (ValueError, TypeError):
        pass
    return str(x)


def _plain_row(data: Mapping) -> dict[str, str]:
    return {str(k): _value(v) for k, v in data.items()}


def load_rare3(rare_dir: Path) -> list[dict[str, str]]:
    """Return one proposal row per (sample, target), validating user export."""
    result = []
    seen = set()
    for dim, filename in INPUT_FILENAMES.items():
        path = Path(rare_dir) / filename
        if not path.is_file():
            raise FileNotFoundError(f"Missing V0.5.1 export: {path}")
        records = read_csv(path)
        if not records:
            raise ValueError(f"Empty proposal source: {path}")
        required = {"sample_id", "current_message", "context", "origin_split", "group_id",
                    "source_config", "target_dimension", "proposed_target_label", "adjudication_status",
                    "label_source", *("original_" + label for label in LABELS)}
        missing = required - records[0].keys()
        if missing: raise ValueError(f"{filename} missing {sorted(missing)}")
        for row in records:
            sample_id = row["sample_id"].strip()
            if not sample_id or row["target_dimension"] != dim:
                raise ValueError(f"Invalid sample_id or target_dimension in {filename}")
            if row["proposed_target_label"] not in ("", "0", "1"):
                raise ValueError(f"Invalid proposed label: {sample_id} {dim}")
            if row["origin_split"] not in ("train", "valid", "test", "external"):
                raise ValueError(f"Unknown origin split: {sample_id}")
            if not row["current_message"].strip():
                raise ValueError(f"Missing current message: {sample_id}")
            if row["adjudication_status"] not in ("PENDING_LY_YJR", "PENDING_LY_YJR_SIGNOFF"):
                raise ValueError(f"Unexpected sign-off field: {sample_id}")
            if any(row["original_" + label] not in ("", "0", "1") for label in LABELS):
                raise ValueError(f"Invalid original dimensions: {sample_id}")
            pair = (sample_id, dim)
            if pair in seen: raise ValueError(f"Duplicate (sample,dimension): {pair}")
            seen.add(pair)
            result.append(row)
    return sorted(result, key=lambda r: (r["sample_id"], r["target_dimension"]))


def merge_sample_proposals(proposals: Iterable[Mapping[str, str]]) -> dict[str, dict]:
    """Collate multi-dimension proposals without synthesizing other labels."""
    result = {}
    for row in proposals:
        sid = row["sample_id"]
        canonical = {
            "sample_id": sid,
            "current_message": row["current_message"],
            "context": row.get("context") or "",
            "group_id": row["group_id"],
            "origin_split": row["origin_split"],
            "source_config": row["source_config"],
        }
        if sid in result:
            for k, v in canonical.items():
                if result[sid][k] != v:
                    raise ValueError(f"Contradicting source metadata for {sid}: {k}")
        else:
            result[sid] = {**canonical, "suggested_targets": {}, "original_labels": {}}
        target = row["target_dimension"]
        result[sid]["suggested_targets"][target] = row["proposed_target_label"]
        for d in LABELS:
            old = row["original_" + d]
            prev = result[sid]["original_labels"].get(d, old)
            if old and prev and old != prev:
                raise ValueError(f"Contradicting original {d} on {sid}")
            result[sid]["original_labels"][d] = old or prev
    return result


def _rows_to_index(rows: Iterable[Mapping]) -> dict[str, dict[str, str]]:
    data = {}
    for raw in rows:
        row = _plain_row(raw)
        sid = row.get("sample_id", "").strip()
        if not sid or sid in data:
            raise ValueError(f"Duplicate or blank source sample_id: {sid}")
        data[sid] = row
    return data


def audit_source_alignment(proposals: list[Mapping],
                           pooled_rows: Iterable[Mapping],
                           reviewed_rows: Iterable[Mapping]) -> tuple[dict, dict, dict]:
    pool = _rows_to_index(pooled_rows)
    reviewed = _rows_to_index(reviewed_rows)
    if not pool:
        raise ValueError("Cannot validate proposals against an empty original pool")
    checked = 0
    mismatches = []
    seen_ids = set()
    for row in proposals:
        sid = row["sample_id"]
        original = pool.get(sid) or reviewed.get(sid)
        if original is None:
            mismatches.append(f"{sid}: sample_id not in original dataset")
            continue
        for field, src_field in (("current_message", "current_message"),
                                 ("context", "context"),
                                 ("origin_split", "origin_split"),
                                 ("source_config", "source_config")):
            if (row.get(field) or "") != (original.get(src_field) or ""):
                mismatches.append(f"{sid}: {field} changed")
        if sid not in seen_ids: checked += 1; seen_ids.add(sid)
    if mismatches:
        raise ValueError("Proposals do not match original Data A: " + "; ".join(mismatches[:8]))
    return pool, reviewed, {"unique_samples_checked": checked,
                            "proposed_pairs_checked": len(proposals),
                            "pairs_missing_original": 0, "text_context_split_mismatch": 0,
                            "source_reviewed_rows": len(reviewed)}


def heldout_keys(pool: Mapping[str, Mapping], reviewed: Mapping[str, Mapping]) -> tuple[set, set]:
    """Reserve valid/test by group and exact normalized message, not just ID."""
    groups, texts = set(), set()
    for row in [*pool.values(), *reviewed.values()]:
        if row.get("origin_split") not in ("valid", "test"):
            continue
        group = row.get("group_key") or row.get("conversation_id") or ""
        if group: groups.add(_normal(group))
        message = _normal(row.get("current_message"))
        if message: texts.add(message)
    return groups, texts


def _eligible(row: Mapping, hold_groups: set, hold_texts: set) -> bool:
    if row.get("origin_split") not in ("train", "external"):
        return False
    group = _normal(row.get("group_key") or row.get("conversation_id"))
    text = _normal(row.get("current_message"))
    return bool(text) and group not in hold_groups and text not in hold_texts


def prepare_v051(rare_dir: Path, pooled_rows: Iterable[Mapping],
                 reviewed_rows: Iterable[Mapping], out_dir: Path) -> dict:
    """Build isolated shadow-train rows and review/diagnostic manifests.

    Suggestions are accepted by the user for DEVELOPMENT ONLY. They are not
    human-dual-reviewed Gold. Only the targeted label is supervised; all
    non-target dimensions remain unobserved in this augmentation channel.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = load_rare3(rare_dir)
    merged = merge_sample_proposals(raw)
    pool, reviewed, alignment = audit_source_alignment(raw, pooled_rows, reviewed_rows)
    hold_groups, hold_texts = heldout_keys(pool, reviewed)
    staged = []
    review_only = []
    staged_by_target = defaultdict(list)
    result_count = Counter()
    for r in raw:
        sid = r["sample_id"]
        canonical = pool.get(sid) or reviewed[sid]
        eligible = _eligible(canonical, hold_groups, hold_texts)
        choice = r["proposed_target_label"]
        stage = {
            "sample_id":sid,
            "origin_split":r["origin_split"],
            "group_id":r["group_id"],
            "source_config":r["source_config"],
            "text":r["current_message"],
            "context":r.get("context") or "",
            "target_dimension":r["target_dimension"],
            "original_target_label":r["original_target_label"],
            "proposed_target_label":choice,
            "source_label_status":r["label_source"],
            "suggestion_status":r["suggestion_status"],
            "adjudication_status":r["adjudication_status"],
            "policy_reason_code":r.get("policy_reason_code", ""),
            "policy_reason":r.get("policy_reason", ""),
            "media_input_missing":r.get("media_input_missing", ""),
            "simulated_media":r.get("simulated_media", ""),
            "policy_version":POLICY_VERSION,
            "review_tier":SOURCE_CLASS,
            "selected_for_shadow_train":"1" if eligible and choice in ("0", "1") else "0",
            "not_for_independent_gold":"1",
        }
        staged.append(stage)
        result_count[f"target_{r['target_dimension']}"] += 1
        if stage["selected_for_shadow_train"] == "1":
            staged_by_target[r["target_dimension"]].append((stage, canonical))
        else:
            review_only.append(stage)
            result_count["not_shadow_train"] += 1
    fields = list(staged[0])
    write_csv(out_dir / "v051_rare3_staged_all_proposals.csv", staged, fields)
    write_csv(out_dir / "v051_rare3_review_holdouts.csv", review_only, fields)

    # Per-label training, NEVER copy this to the eight-label Gold CSV. Curated
    # negative corrections are valuable, but do not imply all-zero other labels.
    base_rows = list(pool.values())
    pool_review = set(reviewed)
    target_set = {(r['sample_id'],r['target_dimension']) for r in raw}
    reports = {}
    for dimension in RARE_DIMS:
        selected = []
        used_text = set()
        used_ids = set()
        for stage, canonical in staged_by_target[dimension]:
            message_key = _normal(stage["text"])
            if message_key in used_text:  # exact copies do not strengthen training
                result_count["train_removed_duplicate_text"] += 1
                continue
            used_text.add(message_key)
            used_ids.add(stage['sample_id'])
            selected.append({
                'sample_id':stage['sample_id'], 'text':stage['text'], 'context':stage['context'],
                'group_id':stage['group_id'], 'origin_split':stage['origin_split'],
                'source_config':stage['source_config'], 'label':stage['proposed_target_label'],
                'target_dimension':dimension, 'policy_version':POLICY_VERSION,
                'evidence':'AI_PROPOSED_USER_ACCEPTED_FOR_SHADOW_ONLY',
                'label_mask':dimension, 'not_gold':'1',
            })
        positives=sum(r['label']=='1' for r in selected)
        negatives=sum(r['label']=='0' for r in selected)
        # Supplement negative class from preexisting Data A weak/human TRAIN
        # rows only. Never infer a full eight-label vector from a correction.
        # Skip pending/unlabelled rows, ANY proposed (including uncertain),
        # valid/test groups, duplicated text and historical reviewed holdouts.
        additional = []
        for row in base_rows:
            sid = row['sample_id']
            if (sid,dimension) in target_set or sid in used_ids:
                continue
            if not _eligible(row,hold_groups,hold_texts):
                continue
            if row.get('origin_split') != 'train':
                continue
            orig = reviewed.get(sid,row)
            if orig.get(dimension) != '0' or orig.get('label_source') in ('none_pending_review',''):
                continue
            msg=_normal(orig.get('current_message'))
            if msg in used_text:
                continue
            additional.append(orig)
        max_weak = max(0, min(2500, 2*positives) - negatives)
        for row in sorted(additional, key=lambda item:_stable_key(item['sample_id']))[:max_weak]:
            msg = _normal(row.get('current_message'))
            if msg in used_text:
                continue
            used_text.add(msg)
            selected.append({
                'sample_id':row['sample_id'],'text':row['current_message'],
                'context':row.get('context',''),'group_id':row.get('group_key',''),
                'origin_split':'train','source_config':row.get('source_config',''),
                'label':'0','target_dimension':dimension,'policy_version':POLICY_VERSION,
                'evidence':('LEGACY_HUMAN_REVIEWED_NOT_NEW_GOLD' if row['sample_id'] in pool_review
                            else 'SOURCE_POOL_WEAK_NEGATIVE_NOT_GOLD'),
                'label_mask':dimension,'not_gold':'1',
            })
        fieldnames = ['sample_id','text','context','group_id','origin_split','source_config',
                      'label','target_dimension','policy_version','evidence','label_mask','not_gold']
        write_csv(out_dir / f"v051_shadow_train_{dimension}.csv",selected,fieldnames)
        reports[dimension] = {
            'rows':len(selected),'positive':sum(r['label']=='1' for r in selected),
            'negative':sum(r['label']=='0' for r in selected),
            'proposed_rows_used':sum(r['evidence'].startswith('AI_PROPOSED') for r in selected),
            'other_source_weak_negative_count':sum(r['evidence'] == 'SOURCE_POOL_WEAK_NEGATIVE_NOT_GOLD' for r in selected),
            'original_label_status':'TARGET_ONLY_MASKED_NOT_EIGHT_LABEL_TRAINING_GOLD',
        }
    report = {
        'policy_version':POLICY_VERSION,
        'status':'USER_ACCEPTED_PROVISIONAL_LABELS_FOR_SHADOW_DEV_NOT_INDEPENDENT_GOLD',
        'frozen_backends_unchanged':True,
        'task_plan_schema_unchanged':'1.0',
        'four_backend_evaluation_performed':False,
        'proposals':len(raw),'unique_prompt_records':len(merged),
        'holdout_groups':len(hold_groups), 'holdout_normalized_texts':len(hold_texts),
        'source_alignment':alignment, 'staged_dimensions':{d:result_count[f'target_{d}'] for d in RARE_DIMS},
        'not_eligible_for_shadow_training':result_count['not_shadow_train'],
        'train_removed_exact_duplicate_text':result_count['train_removed_duplicate_text'],
        'shadow_target_heads':reports,
        'limitations':[
            'No new human two-reviewer Gold or independent blind F1 was produced.',
            'Training is only on train/external origins and excludes known valid/test group and exact text overlaps.',
            'Model exposures prior to collection are unknown; near-duplicate leakage beyond exact text/group not proved absent.',
            'Multimodal synthetic textual descriptions do not provide verified image/video payload.',
            'User accepts suggestions for shadow development; pending adjudication has not been reclassified as Gold.',
            'Frozen Candidate C, Best8, Hybrid-H1 and V5 model weights were not changed.',
        ],
    }
    (out_dir / 'v051_shadow_manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return report
