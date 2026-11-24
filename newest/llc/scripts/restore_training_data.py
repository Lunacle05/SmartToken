"""Restore the exact historical Parquet from its lossless dictionary encoding."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def restore(source, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError('output directory exists; choose a fresh output directory')
    manifest = json.loads((source / 'dataset-manifest.json').read_text(encoding='utf-8'))
    if manifest.get('format') != 'smarttoken-dictionary-arrow-v1':
        raise ValueError('unknown compact dataset format')
    if sha256(source / 'records.arrow') != manifest.get('compact_sha256'):
        raise ValueError('compact dataset hash mismatch')
    for name, expected in manifest.get('files', {}).items():
        if name not in ('catalog.json', 'mapping_report.json', 'mapping_rules.json'):
            raise ValueError('unexpected dataset sidecar name')
        if sha256(source / name) != expected:
            raise ValueError('dataset sidecar hash mismatch: ' + name)
    import pyarrow as pa
    import pyarrow.parquet as pq
    if pa.__version__ != manifest['required_writer_version']:
        raise ValueError('exact restoration requires pyarrow==' + manifest['required_writer_version'] +
                         '; install requirements-training.txt in a separate environment')
    with pa.memory_map(str(source / 'records.arrow'), 'r') as stream:
        compact = pa.ipc.open_file(stream).read_all()
    if compact.num_rows != manifest['row_count'] or compact.column_names != manifest['columns']:
        raise ValueError('compact dataset row count or schema mismatch')
    schema = pa.ipc.read_schema(pa.BufferReader(base64.b64decode(
        manifest['original_schema_base64'], validate=True)))
    restored = compact.cast(schema)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='restore-', dir=output.parent) as temporary:
        staging = Path(temporary) / 'dataset'
        staging.mkdir()
        pq.write_table(restored, staging / 'records.parquet')
        actual = sha256(staging / 'records.parquet')
        if actual != manifest['original_parquet_sha256']:
            raise ValueError('restored Parquet hash differs from the original; nothing was published')
        for name in manifest.get('files', {}):
            shutil.copy2(source / name, staging / name)
        receipt = dict(rows=restored.num_rows, original_parquet_sha256=actual,
                       exact_original_bytes=True, compact_sha256=manifest['compact_sha256'],
                       writer_version=pa.__version__)
        (staging / 'restore-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
        if output.exists():
            raise ValueError('output directory exists; refusing concurrent overwrite')
        staging.rename(output)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', type=Path, default=ROOT / 'data/dl')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'outputs/reproduction/data')
    options = parser.parse_args(argv)
    print(json.dumps(restore(options.source_dir, options.output_dir), indent=2))


if __name__ == '__main__':
    main()
