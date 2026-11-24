import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest


class RestoreTests(unittest.TestCase):
    def test_rejects_tampered_compact_file_before_loading_arrow(self):
        from scripts.restore_training_data import restore
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            source.mkdir()
            (source / 'records.arrow').write_bytes(b'tampered')
            (source / 'dataset-manifest.json').write_text(json.dumps({
                'format': 'smarttoken-dictionary-arrow-v1', 'compact_sha256': '0' * 64}))
            with self.assertRaisesRegex(ValueError, 'compact.*hash'):
                restore(source, root / 'out')
            self.assertFalse((root / 'out').exists())

    def test_refuses_existing_output(self):
        from scripts.restore_training_data import restore
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, 'exists'):
                restore(root / 'source', root)

    def test_dictionary_roundtrip_is_byte_exact_with_original_writer(self):
        try:
            import pyarrow as pa
            import pyarrow.compute as pc
            import pyarrow.parquet as pq
        except ImportError:
            self.skipTest('install requirements-training.txt for Arrow integration')
        from scripts.restore_training_data import restore
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            source.mkdir()
            table = pa.table({'prompt': ['same', 'same', 'other'],
                              'output_tokens': [12, 32, 0],
                              'dimensions': [['coding'], ['coding'], None]})
            original = root / 'original.parquet'
            pq.write_table(table, original)
            compact = pa.Table.from_arrays([
                pc.dictionary_encode(table['prompt']), table['output_tokens'], table['dimensions']],
                names=table.column_names)
            with pa.OSFile(str(source / 'records.arrow'), 'wb') as sink:
                with pa.ipc.new_file(sink, compact.schema,
                                     options=pa.ipc.IpcWriteOptions(compression='zstd')) as writer:
                    writer.write_table(compact)
            catalog = b'[]\n'
            (source / 'catalog.json').write_bytes(catalog)
            sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
            manifest = {'format': 'smarttoken-dictionary-arrow-v1', 'row_count': 3,
                        'columns': table.column_names, 'required_writer_version': pa.__version__,
                        'compact_sha256': sha(source / 'records.arrow'),
                        'original_parquet_sha256': sha(original),
                        'original_schema_base64': pq.read_metadata(original).metadata[b'ARROW:schema'].decode(),
                        'files': {'catalog.json': hashlib.sha256(catalog).hexdigest()}}
            (source / 'dataset-manifest.json').write_text(json.dumps(manifest))
            result = restore(source, root / 'out')
            self.assertTrue(result['exact_original_bytes'])
            self.assertEqual(sha(root / 'out/records.parquet'), sha(original))
            self.assertEqual((root / 'out/catalog.json').read_bytes(), catalog)


if __name__ == '__main__':
    unittest.main()
