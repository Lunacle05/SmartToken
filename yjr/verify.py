"""Run acceptance from repo root; all saved outputs stay inside yjr/."""
import os
import importlib.util
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    os.chdir(ROOT.parent)
    if importlib.util.find_spec('streamlit') is None:
        print('Full acceptance requires yjr/requirements-ui.txt; use unittest for core-only checks.')
        return 1
    output = ROOT / 'experiments' / 'synthetic-1107'
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    commands = [
        ['syh/fixtures/validate_handoff.py'],
        ['-m', 'unittest', 'discover', '-s', 'yjr/tests', '-v'],
        ['-m', 'yjr.src.task_decomposer.ml_baselines', '--dataset', 'yjr/fixtures/task_labels.synthetic.json',
         '--output', str(output / 'baseline'), '--synthetic'],
        ['-m', 'yjr.src.task_decomposer.evaluate_baselines', '--dataset', 'yjr/fixtures/task_labels.synthetic.json',
         '--output', str(output / 'tuned'), '--synthetic'],
    ]
    logs, passed = [], True
    for args in commands:
        result = subprocess.run([sys.executable, '-B', *args], env=env, capture_output=True, text=True, encoding='utf-8')
        log = '$ python ' + ' '.join(args) + '\n' + result.stdout + result.stderr + f'\nexit_code={result.returncode}\n'
        logs.append(log)
        print(log)
        passed = passed and result.returncode == 0
    (output / 'verification.txt').write_text('\n'.join(logs), encoding='utf-8')
    if passed:
        (ROOT / 'experiments' / 'task_ml_metrics.csv').write_bytes((output / 'tuned' / 'task_ml_metrics.csv').read_bytes())
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
