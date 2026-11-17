import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch


class ArtifactPortabilityTests(unittest.TestCase):
    def test_encoder_hash_uses_posix_case_sensitive_order_on_every_platform(self):
        from ml.hybrid.models import _encoder_hash
        class WindowsOrderedFile:
            def __init__(self, path): self.path = path
            def __getattr__(self, name): return getattr(self.path, name)
            def __lt__(self, other): return str(self.path).casefold() < str(other.path).casefold()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'README.md').write_bytes(b'readme')
            (root / 'config.json').write_bytes(b'{}')
            digest = hashlib.sha256()
            for name in ['README.md', 'config.json']:
                digest.update(json.dumps([name, hashlib.sha256((root/name).read_bytes()).hexdigest()],
                                        separators=(',',':')).encode())
            files = [WindowsOrderedFile(root/name) for name in ['config.json','README.md']]
            with patch.object(Path, 'rglob', return_value=files):
                self.assertEqual(_encoder_hash(root), digest.hexdigest())

    def test_relocating_requires_the_original_encoder_hash(self):
        from ml.hybrid.models import TaskModels, _Features, _encoder_hash
        from ml.tests.test_hybrid_models import synthetic_records
        import ml.hybrid.models as models
        import joblib
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = root / 'artifact'
            models.train_models(synthetic_records(), artifact)
            encoder = root / 'encoder'
            encoder.mkdir()
            (encoder / 'config.json').write_text('{"test":true}')
            bundle = joblib.load(artifact / 'models.joblib')
            bundle['features'].encoder_path = '/unavailable/original/encoder'
            bundle['features'].encoder_sha256 = _encoder_hash(encoder)
            joblib.dump(bundle, artifact / 'models.joblib')
            manifest_path = artifact / 'manifest.json'
            manifest = json.loads(manifest_path.read_text())
            manifest['files']['models.joblib'] = hashlib.sha256((artifact / 'models.joblib').read_bytes()).hexdigest()
            manifest_path.write_text(json.dumps(manifest))
            loaded = TaskModels.load(artifact, encoder_path=encoder)
            self.assertEqual(loaded._features.encoder_path, str(encoder.resolve()))
            (encoder / 'config.json').write_text('{"test":false}')
            with self.assertRaisesRegex(ValueError, 'hash'):
                TaskModels.load(artifact, encoder_path=encoder)

    def test_encoder_copy_is_verified_and_can_be_repeated(self):
        from scripts.download_encoder import prepare
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root / 'source', root / 'target'
            source.mkdir()
            (source / 'model').write_bytes(b'verified fixture')
            manifest = {'files': [{'path': 'model', 'size': 16,
                         'sha256': hashlib.sha256(b'verified fixture').hexdigest()}]}
            prepare(target, manifest, source)
            prepare(target, manifest, source)
            (target / 'model').write_bytes(b'corrupted')
            with self.assertRaises(ValueError):
                prepare(target, manifest, source)
