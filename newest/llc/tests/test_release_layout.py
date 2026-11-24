"""Release must work when only llc is copied out of the team repository."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseLayoutTests(unittest.TestCase):
    def test_plan_only_runtime_is_bundled(self):
        self.assertTrue((ROOT / 'syh/recommendation_factory.py').is_file(),
                        'llc must contain its plan-only backend without sibling directories')

    def test_reproducible_inputs_and_prompt_export_are_present(self):
        for relative in ('data/ml/reviewed_train_validation.jsonl',
                         'data/ml/v051_320/train.csv',
                         'data/ml/v051_320/validation.csv',
                         'data/ml/v051_320/test_inputs.csv',
                         'scripts/export_prompts.py', 'scripts/reproduce.py'):
            self.assertTrue((ROOT / relative).is_file(), relative)

    def test_launcher_resolves_paths_without_local_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/run.py'),
                                     'config', '--env-file', str(Path(directory) / 'absent.env')],
                                    cwd=directory, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('planner-coverage-midpoint', result.stdout)
        self.assertIn('plan_only', result.stdout)


if __name__ == '__main__':
    unittest.main()
