"""Optional local V5 SentenceTransformer loader: intentionally blocks unverified parity.

Exact V14 V12 tokenizer/SentencePiece parity was not established in EXP-00.
The encoder here can be used experimentally but cannot validate old/new F1.
"""
from __future__ import annotations
import hashlib
import shutil
from pathlib import Path
from zipfile import ZipFile

from .data import digest_file

EXPECTED = {
  'model.safetensors':'7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7',
  'tokenizer.json':'6040ba36e3e2f7b2fa6ae076b69d024a08666bea4c345105a32e542900fcc7e7',
}

def extract_v5(v5_zip: Path, out: Path):
    """Extract only original local encoder files; refuse path traversal."""
    v5_zip=Path(v5_zip)
    out=Path(out)
    with ZipFile(v5_zip) as z:
        names=[n for n in z.namelist() if '/embedding_model/' in n and not n.endswith('/')]
        if not names:
            raise ValueError('No embedding_model found in supplied V5 archive')
        for name in names:
            rel=name.split('/embedding_model/',1)[1]
            if not rel or '..' in Path(rel).parts or Path(rel).is_absolute():
                raise ValueError(f'Unsafe path: {name}')
            target=out/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(name) as inp, target.open('wb') as dst:
                shutil.copyfileobj(inp,dst,1<<20)
    for filename,sha in EXPECTED.items():
        if digest_file(out/filename)!=sha:
            raise ValueError(f'V5 original {filename} digest mismatch')
    return out


def verify_encoder_dir(path):
    path=Path(path)
    for filename,sha in EXPECTED.items():
        if not (path/filename).exists():
            raise FileNotFoundError(f'Missing {filename}: supply local V5 model ZIP')
        if digest_file(path/filename)!=sha:
            raise ValueError(f'Encoder {filename} is not original V5 version')
    return True


def embed_live(prompts, encoder_dir, *, accept_unverified_parity:bool=False,device='cpu'):
    if not accept_unverified_parity:
        raise PermissionError('V14 V12 vs V5 tokenizer parity is NOT verified; pass explicit --accept-unverified-encoder for experimental prediction only')
    verify_encoder_dir(encoder_dir)
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError('Live text mode requires optional local packages: sentence-transformers, transformers, tokenizers and torch. See requirements-live.txt') from exc
    import numpy as np
    model=SentenceTransformer(str(encoder_dir),device=device,local_files_only=True,trust_remote_code=False)
    # Encode V5 at its original configured length, then research at length=128.
    # Production V5 model preprocessing/training parity cannot be proven here.
    e_v5=np.asarray(model.encode(prompts,convert_to_numpy=True,normalize_embeddings=True,show_progress_bar=False),dtype=np.float32)
    saved_len=model.max_seq_length
    model.max_seq_length=128
    try:
        e_research=np.asarray(model.encode(prompts,convert_to_numpy=True,normalize_embeddings=True,show_progress_bar=False),dtype=np.float32)
    finally:
        model.max_seq_length=saved_len
    return e_research,e_v5
