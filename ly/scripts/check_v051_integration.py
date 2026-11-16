"""Lightweight evidence gate; no model downloads, no Provider requests."""
from __future__ import annotations
import argparse,csv,json,sys,hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from ly.src.task_decomposer.v051_annotation_pipeline import RARE_DIMS, read_csv, digest_file


def verify(folder:Path) -> dict:
    manifest_path=folder/'exports/v051_shadow_manifest.json'
    manifest=json.loads(manifest_path.read_text(encoding='utf8'))
    if manifest['status']!='USER_ACCEPTED_PROVISIONAL_LABELS_FOR_SHADOW_DEV_NOT_INDEPENDENT_GOLD':
        raise ValueError('provenance status cannot be claimed as Gold')
    if manifest['proposals']!=2927 or manifest['unique_prompt_records']!=2924:
        raise ValueError('unexpected number of curated proposals')
    primary=folder.parent/'dataA_pooled_with_external.parquet'
    reviewed=folder.parent/'dataA_reviewed.parquet'
    for p in (primary,reviewed):
        if digest_file(p)!=manifest['original_file_sha256'][p.name]:
            raise ValueError(f'original Data A source has changed: {p}')
    for name,sha in manifest['source_rare_exports_sha256'].items():
        p=folder/'rare3'/name
        if digest_file(p)!=sha:
            raise ValueError(f'rare3 source has changed: {name}')
    # SHA256 of the team's pre-existing frozen assets (not the three new
    # Shadow estimators). Do not claim preservation unless files match.
    frozen_assets={
        'ly/models/v5/model_bundle.joblib': 'e044c01f98a796ea6a1c0fee3f0ddfdacc57ebd336b4d90b8526a143129b23e7',
        'ly/experiments/shadow_candidates_v3/candidate_c_selective_ab.joblib': 'ad75434baac6922657bbf58f3c0a495e88d2b7e1042dc79e6d26faee675d4733',
        'ly/experiments/shadow_candidates_v3/candidate_b_e5_char_tfidf.joblib': '72cb3104ecc16d1c51fe7838469d2eefd97fdcf004eeb66eb4ec5af0ce57ec8c',
        'ly/experiments/best8_v14_v5/research_head_bank_RESEARCH_ONLY.joblib': 'fd6fd5fb5299a1e2610747512cc8846dba09da7d74239501fddc4260dd69f7cf',
        'ly/experiments/best8_v14_v5/tokenizer_from_json_research.model': '9104bbc7a7761d39b75d18f646ed28359e94d5fa1513000659e874bbb2d79c92',
        'ly/data/models/dataB_600/structural_should_split_bundle.joblib': '6cd2859302d7045dbfd8fa16f47b1f987425ee963b2f83f6c647d61efe13918f',
        'ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib': 'f239e94222f4402ef32f146953c440ba107e58ee71828b3927c3ae5ec146ae8e',
    }
    for rel,expected in frozen_assets.items():
        if digest_file(ROOT/rel)!=expected:
            raise ValueError(f'Frozen original model integrity mismatch: {rel}')
    train_total=0
    for dim in RARE_DIMS:
        rows=read_csv(folder/'exports'/f'v051_shadow_train_{dim}.csv')
        counts={'0':0,'1':0}
        ids=set()
        texts=set()
        for r in rows:
            if r['origin_split'] not in ('train','external'):
                raise ValueError(f'{dim} leaked valid/test source')
            if r['label_mask']!=dim or r['target_dimension']!=dim or r['not_gold']!='1':
                raise ValueError(f'{dim} has unlabeled dimension or false Gold claim')
            if r['label'] not in ('0','1') or r['sample_id'] in ids:
                raise ValueError(f'{dim} invalid or duplicate labels')
            ids.add(r['sample_id']);counts[r['label']]+=1
            txt=' '.join(r['text'].casefold().split())
            if txt in texts:
                raise ValueError(f'{dim} duplicate normalized text')
            texts.add(txt)
        actual=manifest['shadow_target_heads'][dim]
        if len(rows)!=actual['rows'] or counts['1']!=actual['positive'] or counts['0']!=actual['negative']:
            raise ValueError(f'{dim} manifest mismatch')
        train_total+=len(rows)
    return {'gate':'PASS_DATA_STAGING_ONLY','annotated_pairs':manifest['proposals'],
            'unique_prompt_records':manifest['unique_prompt_records'],
            'shadow_label_specific_training_rows':train_total,
            'frozen_models_unchanged':True,
            'verified_frozen_asset_sha256_count':len(frozen_assets),
            'gold_certified':False,
            'model_inference_evaluated':False,'provider_usage_verified':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=ROOT/'ly/data/annotations/v051')
    args=p.parse_args()
    print(json.dumps(verify(args.folder),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
