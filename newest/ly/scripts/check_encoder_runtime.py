"""Check the *original* fine-tuned encoder on which frozen V5/C are dependent.

Never substitutes a public E5 encoder or downloads/fine-tunes anything.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
EMBED='ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model'
REQUIRED_HASHES={
  'model.safetensors':'7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7',
  'tokenizer.json':'6040ba36e3e2f7b2fa6ae076b69d024a08666bea4c345105a32e542900fcc7e7'
}

def report(root=ROOT):
    folder=Path(root)/EMBED
    checks={}
    for name,expected in REQUIRED_HASHES.items():
        f=folder/name
        actual=None
        if f.is_file():
            h=hashlib.sha256()
            with f.open('rb') as fp:
                for chunk in iter(lambda:fp.read(1024*1024),b''):h.update(chunk)
            actual=h.hexdigest()
        checks[name]={'present':actual is not None,'sha256':actual,'expected_sha256':expected,'hash_match':actual==expected}
    package_present=importlib.util.find_spec('sentence_transformers') is not None
    return {'original_encoder_path':EMBED,
            'required_original_components':checks,
            'sentence_transformers_package_available':package_present,
            'runtime_gate':'READY_FOR_FURTHER_INFERENCE_PARITY_CHECKS' if package_present and all(v['hash_match'] for v in checks.values()) else 'BLOCKED_ORIGINAL_ENCODER',
            'important':'A matching weight+tokenizer hash is necessary but not sufficient to prove complete SentenceTransformer config parity or V14 tokenizer parity.'}

if __name__=='__main__':
    print(json.dumps(report(),ensure_ascii=False,indent=2))
