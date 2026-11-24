"""Install the user's original encoder from their model.zip (offline, hash verified).

Use after extracting the repaired project archive (which excludes the 470 MB
model.safetensors due to attachment limits):

    python ly/scripts/install_uploaded_model.py --model-zip ../model.zip

Never downloads replacement weights or uses pickle. Requires stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
from zipfile import ZipFile, BadZipFile

ROOT = Path(__file__).resolve().parents[2]
DESTINATION = (ROOT/'ly/data/models/task_classifier/'
  'sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors')
EXPECTED_SHA256 = '7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7'
EXPECTED_SIZE = 470637416


def install_model(model_zip: Path, *, destination: Path = DESTINATION) -> dict:
    if not model_zip.is_file():
        raise FileNotFoundError(f'model.zip not found: {model_zip}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = None
    try:
        with ZipFile(model_zip, 'r') as zf:
            # Only extract a known exact member; this deliberately forbids path traversal.
            members = [i for i in zf.infolist() if i.filename == 'model.safetensors' and not i.is_dir()]
            if len(members) != 1:
                raise ValueError('model.zip must contain exactly one root model.safetensors')
            info=members[0]
            if info.file_size != EXPECTED_SIZE:
                raise ValueError(f'Original model size mismatch: {info.file_size} != {EXPECTED_SIZE}')
            digest = hashlib.sha256()
            with tempfile.NamedTemporaryFile(prefix='.verified_encoder_', suffix='.tmp',
                                             dir=destination.parent, delete=False) as output:
                tmp_path=Path(output.name)
                with zf.open(info, 'r') as source:
                    total=0
                    while True:
                        chunk=source.read(8*1024*1024)
                        if not chunk:break
                        digest.update(chunk)
                        output.write(chunk)
                        total+=len(chunk)
            actual=digest.hexdigest()
            if total != EXPECTED_SIZE or actual != EXPECTED_SHA256:
                raise ValueError('Original model SHA256 mismatch; refusing an unverified model')
            os.replace(tmp_path, destination)
            tmp_path=None
            return {'installed':True,'bytes':total,'sha256':actual,
                    'location':str(destination.relative_to(ROOT) if destination.is_relative_to(ROOT) else destination)}
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-zip',type=Path,default=Path('model.zip'))
    args=parser.parse_args()
    print(json.dumps(install_model(args.model_zip),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
