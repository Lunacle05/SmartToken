"""Seal file inventory after deliberate packaging edits, before acceptance testing."""
import argparse
import hashlib
import json
from pathlib import Path

SKIP = {'.git', '.venv', 'venv', 'outputs', 'logs', '__pycache__', '.pytest_cache', 'node_modules', '.smartspace-data'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    if not (root / 'config/runtime.json').is_file() or not (root / 'submission_compat.py').is_file():
        raise SystemExit('Expected an assembled project directory')
    rows = []
    for file in sorted(root.rglob('*')):
        relative = file.relative_to(root)
        if any(part in SKIP for part in relative.parts) or not file.is_file() or relative.as_posix() in {'manifest.json', 'config/runtime.json'}:
            continue
        if file.is_symlink() or not file.resolve().is_relative_to(root):
            raise SystemExit('Project contains a symlink or external file')
        if file.suffix in ('.env', '.log', '.sqlite', '.sqlite3') or file.name.startswith('.env'):
            raise SystemExit('Remove local/private runtime files before sealing the package')
        digest = hashlib.sha256()
        with file.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
        rows.append({'path': relative.as_posix(), 'size': file.stat().st_size, 'sha256': digest.hexdigest()})
    (root / 'manifest.json').write_text(json.dumps({'schema_version': 1, 'files': rows}, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'files': len(rows), 'bytes': sum(row['size'] for row in rows)}))


if __name__ == '__main__':
    main()
