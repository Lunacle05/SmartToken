"""Create or verify the compact release file inventory (standard library only)."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'RELEASE_MANIFEST.json'
EXCLUDED = {'__pycache__', '.pytest_cache', '.git', 'node_modules', 'outputs', 'logs', 'run'}


def included(path):
    parts = path.parts
    return not (any(p in EXCLUDED or p.startswith('.venv') for p in parts)
                or path.as_posix().startswith(('artifacts/encoder/', 'artifacts/qwen-tokenizer/'))
                or path.suffix in ('.pyc', '.pyo', '.env', '.log', '.pid')
                or path.name == MANIFEST)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def inventory(root):
    rows = []
    for path in sorted(root.rglob('*'), key=lambda p: p.relative_to(root).as_posix()):
        relative = path.relative_to(root)
        if included(relative) and path.is_file():
            if path.is_symlink():
                raise ValueError('release cannot depend on a symlink: ' + relative.as_posix())
            rows.append(dict(path=relative.as_posix(), bytes=path.stat().st_size, sha256=digest(path)))
    return rows


def verify(root):
    saved = json.loads((root / MANIFEST).read_text(encoding='utf-8'))
    actual = inventory(root)
    if actual != saved['files']:
        before = {r['path']: r for r in saved['files']}
        after = {r['path']: r for r in actual}
        changed = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
        raise ValueError('release inventory mismatch: ' + ', '.join(changed))
    return dict(verified=True, files=len(actual), bytes=sum(r['bytes'] for r in actual))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='maintainer only: update inventory after reviewing changes')
    args = parser.parse_args()
    if args.write:
        rows = inventory(ROOT)
        data = dict(release_date='2026-11-21', timezone='Asia/Shanghai', scope='self-contained llc plan-only release',
                    source_runtime_commit='faf6b65', upstream_main_commit='532afa8',
                    files=rows, file_count=len(rows), total_bytes=sum(r['bytes'] for r in rows),
                    external_assets=['artifacts/encoder: fixed revision and file hashes in encoder-manifest.json'],
                    final_task_execution=False)
        (ROOT / MANIFEST).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(verify(ROOT), indent=2))


if __name__ == '__main__':
    main()
