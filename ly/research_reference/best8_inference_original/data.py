"""Read verified, user-supplied V19 Gold + split + cached 384D embeddings.

This module must never infer evaluation rows or change the historical split.
The V12 metadata manifest is not available here: our verification is limited to
V19 artifact hashes, ordering, labels, prompts and group partition invariants.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from .constants import LABELS


def digest_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda: f.read(1 << 20),b''):
            h.update(b)
    return h.hexdigest()


def load_gold(artifact_dir: Path):
    artifact_dir=Path(artifact_dir)
    gold = pd.read_csv(artifact_dir/'active_learning_gold_v4_4000.csv', low_memory=False)
    manifest = pd.read_csv(artifact_dir/'research_split_manifest.csv')
    if len(gold)!=4000 or len(manifest)!=3831:
        raise ValueError('Expected historical 4000-row Gold and 3831-row split manifest')
    if gold['sample_id'].duplicated().any() or manifest['sample_id'].duplicated().any():
        raise ValueError('Duplicate sample_id is forbidden')
    if not set(manifest['sample_id']).issubset(set(gold['sample_id'])):
        raise ValueError('Split manifest references missing Gold samples')
    if set(manifest['split'].unique()) != {'train','valid','test'}:
        raise ValueError('Unexpected split labels')
    frame=gold.set_index('sample_id',drop=False).loc[manifest['sample_id']].reset_index(drop=True)
    if any(hashlib.sha256(t.encode('utf-8')).hexdigest()!=exp
           for t,exp in zip(frame['prompt'],manifest['prompt_sha256'])):
        raise ValueError('Gold prompt strings differ from frozen split manifest')
    splits={s: np.flatnonzero(manifest['split'].to_numpy()==s) for s in ('train','valid','test')}
    if {s:len(v) for s,v in splits.items()} != {'train':2434,'valid':603,'test':794}:
        raise ValueError('Historical split sizes changed')
    for i,s in enumerate(('train','valid','test')):
        for other in ('train','valid','test')[i+1:]:
            if set(manifest.iloc[splits[s]]['group_id']) & set(manifest.iloc[splits[other]]['group_id']):
                raise ValueError(f'Group leakage between {s} and {other}')
    y=frame[[f'reviewer_{label}' for label in LABELS]].to_numpy(dtype=np.int64)
    if not np.isin(y,[0,1]).all():
        raise ValueError('Gold labels must be binary')
    return gold,manifest,frame,splits,y


def load_development(artifact_dir: Path):
    artifact_dir=Path(artifact_dir)
    gold,manifest,frame,splits,y=load_gold(artifact_dir)
    dev=np.sort(np.r_[splits['train'],splits['valid']])
    reg=json.loads((artifact_dir/'exp0102_champion_registry.json').read_text(encoding='utf-8'))
    prov=reg['data_provenance']
    emb_file=artifact_dir/'embeddings_original_weights_reconstructed_json.npy'
    split_file=artifact_dir/'research_split_manifest.csv'
    if digest_file(emb_file)!=prov['embedding']:
        raise ValueError('Cached embeddings SHA256 does not match V14 Champion registry')
    if digest_file(split_file)!=prov['split_manifest']:
        raise ValueError('Split manifest SHA256 does not match V14 Champion registry')
    if hashlib.sha256(y[dev].tobytes()).hexdigest()!=prov['labels_development']:
        raise ValueError('Development labels SHA256 mismatch')
    dev_ids=frame.iloc[dev]['sample_id'].astype(str).to_list()
    encoded=json.dumps(dev_ids,sort_keys=True,ensure_ascii=False).encode('utf-8')
    if hashlib.sha256(encoded).hexdigest()!=prov['dev_ids']:
        raise ValueError('Development sample order SHA256 mismatch')
    E=np.load(emb_file,allow_pickle=False,mmap_mode='r')
    if E.shape!=(3831,384) or not np.isfinite(E).all():
        raise ValueError('Expected 3831 x 384 finite cached embeddings')
    return {
        'E': np.asarray(E[dev],dtype=np.float32),
        'texts': frame.iloc[dev]['prompt'].fillna('').astype(str).tolist(),
        'y': y[dev],
        'groups': manifest.iloc[dev]['group_id'].to_numpy(),
        'sample_ids': dev_ids,
        'indexes': dev,
        'manifest': manifest,
        'full_frame': frame,
        'registry': reg,
    }
