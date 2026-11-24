"""Run all local SYH acceptance checks; only synthetic/Mock model calls."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=Path('syh/logs/acceptance'))
    args = parser.parse_args(argv)
    directory = args.output_dir.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parent.parent
    checks = [('tests', 'syh.verify', ['--report-prefix', str(directory/'tests')], directory/'tests.json'),
              ('http', 'syh.verify_http', ['--output', str(directory/'http.json')], directory/'http.json'),
              ('benchmark', 'syh.benchmark', ['--output', str(directory/'benchmark.json')], directory/'benchmark.json'),
              ('stress', 'syh.stress', ['--output', str(directory/'stress.json')], directory/'stress.json'),
              ('walkthrough', 'syh.walkthrough', ['--output', str(directory/'walkthrough.json')], directory/'walkthrough.json')]
    results = []
    for name, module, options, report_path in checks:
        try:
            completed = subprocess.run([sys.executable, '-m', module, *options], cwd=root,
                                       capture_output=True, encoding='utf-8', errors='replace', timeout=180)
            (directory/f'{name}.console.txt').write_text(completed.stdout + completed.stderr, encoding='utf-8')
            # A nonzero child exit must not accept a stale successful JSON file.
            report = json.loads(report_path.read_text(encoding='utf-8')) if completed.returncode == 0 and report_path.is_file() else {}
            result = dict(check=name, passed=completed.returncode == 0 and report.get('passed') is True,
                          exit_code=completed.returncode, report=report_path.name)
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            result = dict(check=name, passed=False, error=type(exc).__name__)
        results.append(result)
        print(f"{name}: {'PASS' if result['passed'] else 'FAIL'}", flush=True)
        if not result['passed']:
            break
    summary = dict(suite='SYH local acceptance', mock_only=True, real_llm_calls=0,
                   generated_at=datetime.now(timezone.utc).isoformat(),
                   passed=len(results) == len(checks) and all(r['passed'] for r in results), checks=results)
    (directory/'acceptance.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
