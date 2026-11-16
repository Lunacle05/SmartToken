"""Focused release tests; model inference requiring external original safetensors is gated.

Synthetic fakes below verify data flow only, not model F1 or real model output.
"""
from __future__ import annotations
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest
import sentencepiece as spm
import torch

from ly.scripts.preflight_delivery import preflight
from ly.scripts.serve import DecomposerService
from ly.src.task_decomposer.research_backends import BEST8_SPM_PATH, Best8Classifier, LABEL_COLS, HYBRID_H1_SOURCE

ROOT=Path(__file__).resolve().parents[2]

def request():
    return dict(schema_version='1.0',request_id='preflight-real-entry',
        original_prompt='同时总结A文档和B文档，分别输出三个要点。',
        constraints=dict(budget_usd=0.0,quality_priority='balanced',max_subtasks=4,allow_split=True),
        generation=dict(temperature=0.2,max_output_tokens=256))

class KnownFakeClassifier:
    def classify(self,text,context=''):
        return {'dimensions':['knowledge'], 'dimension_confidence':{'knowledge':0.9}}


def test_release_model_assets_all_match_expected_hashes():
    r=preflight(ROOT)
    assert r['artifact_gate']=='PASS'
    assert r['checks']['original_fast_tokenizer']['match']
    assert r['checks']['v14_reconstructed_spm']['match']
    assert len(HYBRID_H1_SOURCE)==8


def test_real_server_constructs_ly_taskplan_not_second_planner(monkeypatch):
    from ly.scripts import serve
    monkeypatch.setattr(serve,'build_classifier',lambda backend,**kwargs:KnownFakeClassifier())
    app=DecomposerService(enable_explicit_parallel=True)
    assert app.backend=='v5'
    # Default auto now picks up the restored original Data B ML bundles.
    assert app.splitter_name=='ml'
    assert app.splitter_evidence == 'HISTORICAL_REGISTERED_DATA_B_SHA256_VERIFIED'
    p=app.analyze(request())
    assert [t['instruction'] for t in p['subtasks']]==[
        '总结A文档，输出三个要点','总结B文档，输出三个要点']
    assert [t['depends_on'] for t in p['subtasks']]==[[],[]]


def test_research_backends_cannot_be_default():
    with pytest.raises(PermissionError):
        DecomposerService(backend='best8')


def test_original_spm_is_present_and_special_literals_are_not_fake_special_tokens():
    sp=spm.SentencePieceProcessor(model_file=str(BEST8_SPM_PATH))
    ids=sp.encode('<s> hello </s> <pad> <unk> [CLS]',out_type=int)
    assert len(ids)>12  # untrusted literal strings are segmented in reconstructed SPM


def test_v14_research_uses_real_sentencepiece_ids_bos_eos_and_l2_normalize():
    ids=[]
    class FakeAutoModel(torch.nn.Module):
        def __init__(self):
            super().__init__();self.param=torch.nn.Parameter(torch.zeros(()))
        def forward(self,input_ids,attention_mask):
            ids.extend(input_ids[0].tolist())
            return SimpleNamespace(last_hidden_state=(input_ids.float().unsqueeze(-1)+1).expand(-1,-1,384))
    class FakeST:
        def __init__(self):self.auto_model=FakeAutoModel()
        def encode(self,texts,**kwargs):return np.ones((1,384),dtype='float32')/np.sqrt(384)
        def __getitem__(self,index):
            assert index==0
            return self
    model=object.__new__(Best8Classifier)
    model.sentencepiece=spm.SentencePieceProcessor(model_file=str(BEST8_SPM_PATH))
    model._v5=SimpleNamespace(embedding_model=FakeST())
    r,v=Best8Classifier._embed(model,'<s> hello </s> <pad> <unk> [CLS]')
    expected=[0]+model.sentencepiece.encode('<s> hello </s> <pad> <unk> [CLS]',out_type=int)[:126]+[2]
    assert ids==expected
    assert r.shape==(384,) and v.shape==(1,384)
    assert abs(float(np.linalg.norm(r))-1.0)<1e-5
