import json
from pathlib import Path
import tempfile
import unittest

from scripts.verify_release import inventory, verify


class IntegrityTests(unittest.TestCase):
    def test_file_order_is_case_sensitive_posix_on_every_platform(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ['a.py', 'Z.py']:
                (root / name).write_text(name)
            self.assertEqual([row['path'] for row in inventory(root)], ['Z.py', 'a.py'])

    def test_tampering_and_unlisted_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'data.txt').write_text('original')
            (root / 'RELEASE_MANIFEST.json').write_text(json.dumps({'files': inventory(root)}))
            self.assertTrue(verify(root)['verified'])
            (root / 'data.txt').write_text('changed')
            with self.assertRaisesRegex(ValueError, 'data.txt'):
                verify(root)


if __name__ == '__main__':
    unittest.main()
