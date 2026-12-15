"""Verify packaged file hashes, required inference assets and Python syntax."""
import argparse
import ast
import hashlib
from importlib import metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def sha256(file):
    result = hashlib.sha256()
    with Path(file).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def contained(root, relative):
    root = Path(root).resolve()
    file = (root / relative).resolve()
    if not file.is_relative_to(root):
        raise ValueError('Path escapes the project: ' + relative)
    return file


def verify_manifest(root):
    root = Path(root)
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    errors = []
    for row in manifest['files']:
        try:
            file = contained(root, row['path'])
            if not file.is_file() or file.stat().st_size != row['size'] or sha256(file) != row['sha256']:
                errors.append('File mismatch: ' + row['path'])
        except (OSError, ValueError) as exc:
            errors.append(str(exc))
    return errors


def verify_asset_manifest(manifest_path, directory):
    manifest = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
    files = manifest['files']
    entries = files if isinstance(files, dict) else {item['path']: item for item in files}
    errors = []
    for name, expected in entries.items():
        file = contained(directory, name)
        digest = expected if isinstance(expected, str) else expected['sha256']
        if not file.is_file() or sha256(file) != digest:
            errors.append('Encoder/tokenizer mismatch: ' + str(file))
    return errors


def inspect(root=ROOT, *, assets_only=False):
    root = Path(root).resolve()
    errors = verify_manifest(root)
    config = json.loads((root / 'config/runtime.json').read_text(encoding='utf-8'))
    assets = {name: contained(root, value) for name, value in config['assets'].items()}
    for name, file in assets.items():
        if not file.exists():
            errors.append('Missing runtime asset: ' + name)
    for name in ('learned', 'registry', 'evidence'):
        expected = config.get('sha256', {}).get(name)
        if not expected:
            errors.append('Missing frozen SHA256 for: ' + name)
        elif assets[name].is_file() and sha256(assets[name]) != expected:
            errors.append('Frozen asset SHA256 mismatch: ' + name)
    required = [
        'machine_learning/scripts/serve.py',
        'server/index.js',
        'deep_learning/scripts/extract_materials.py',
        'deep_learning/reference_backend/src/materials.py',
        'deep_learning/reference_backend/src/contracts.py',
        'machine_learning/models/v5/model_bundle.joblib',
        'machine_learning/experiments/shadow_candidates_v3/candidate_c_selective_ab.joblib',
        'machine_learning/experiments/shadow_candidates_v3/candidate_b_e5_char_tfidf.joblib',
        'machine_learning/experiments/best8_v14_v5/research_head_bank_RESEARCH_ONLY.joblib',
        'machine_learning/experiments/best8_v14_v5/v5_model_bundle.joblib',
        'machine_learning/experiments/best8_v14_v5/tokenizer_from_json_research.model',
        'machine_learning/experiments/best8_v14_v5/exp0102_champion_registry.json',
        'machine_learning/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors',
        'machine_learning/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/tokenizer.json',
        'machine_learning/configs/best_per_dimension_selection_v1.json',
        config['assets']['predictor'] + '/model.pt', config['assets']['predictor'] + '/model_config.json',
    ]
    for relative in required:
        file = contained(root, relative)
        if not file.is_file() or file.stat().st_size == 0:
            errors.append('Missing trained runtime component: ' + relative)
    for name, manifest in (('encoder', 'encoder-manifest.json'), ('tokenizer', 'qwen-tokenizer-manifest.json')):
        try:
            errors.extend(verify_asset_manifest(root / 'deep_learning/artifacts' / manifest, assets[name]))
        except (OSError, ValueError, KeyError) as exc:
            errors.append('Cannot verify ' + name + ': ' + str(exc))
    source_count = 0
    if not assets_only:
        for file in root.rglob('*.py'):
            if any(part in ('.venv', 'outputs', '__pycache__') for part in file.relative_to(root).parts):
                continue
            source_count += 1
            try:
                ast.parse(file.read_text(encoding='utf-8-sig'), filename=str(file))
            except (OSError, SyntaxError, UnicodeError) as exc:
                errors.append('Python syntax: ' + str(exc))
    packages = {}
    if not assets_only:
        for name in ('numpy', 'scipy', 'scikit-learn', 'joblib', 'torch', 'sentence-transformers',
                     'transformers', 'sentencepiece', 'safetensors', 'fastapi', 'uvicorn', 'httpx',
                     'pandas', 'pyarrow', 'pypdf', 'Pillow', 'defusedxml', 'pypdfium2', 'openpyxl'):
            try:
                packages[name] = metadata.version(name)
            except metadata.PackageNotFoundError:
                errors.append('Missing Python dependency: ' + name)
        if sys.version_info[:2] != (3, 12):
            errors.append('Pretrained runtime requires Python 3.12; current: ' + sys.version.split()[0])
        if not shutil.which('node'):
            errors.append('Node.js is missing from PATH; use the recorded Node 24 runtime')
        if not shutil.which('tesseract'):
            errors.append('Tesseract OCR is missing; install tesseract-ocr, tesseract-ocr-eng and tesseract-ocr-chi-sim')
        else:
            installed = subprocess.run(['tesseract', '--list-langs'], capture_output=True, text=True, timeout=15, check=False)
            available = set(installed.stdout.splitlines())
            for language in config.get('ocr_languages', 'chi_sim+eng').split('+'):
                if language not in available: errors.append('Missing OCR language: ' + language)
    return {'passed': not errors, 'errors': errors, 'python': sys.version.split()[0],
            'python_sources_checked': source_count, 'packages': packages,
            'scope': 'file integrity and configuration; start services and submit a request to check live inference'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets-only', action='store_true')
    args = parser.parse_args()
    try:
        result = inspect(assets_only=args.assets_only)
    except (OSError, ValueError, KeyError) as exc:
        result = {'passed': False, 'errors': [str(exc)]}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
