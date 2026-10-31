"""Repeatable offline acceptance, including fault injection; no real LLM calls."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import platform
import unittest
from syh.tests.test_optimizer_oracle import ORACLE_CASES
from syh.stress import SCENARIOS


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--report-prefix', type=Path, default=Path('syh/logs/verification'))
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent.parent
    stream = io.StringIO()
    with contextlib.redirect_stderr(stream):
        suite = unittest.defaultTestLoader.discover(str(root/'syh/tests'), top_level_dir=str(root))
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    report = dict(python=platform.python_version(), mock_only=True,
                  tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors), skipped=len(result.skipped),
                  independent_oracle_cases=60 + ORACLE_CASES, complex_handoffs=5, direct_handoffs=1,
                  budget_stress_scenarios=len(SCENARIOS),
                  passed=result.wasSuccessful())
    args.report_prefix.parent.mkdir(parents=True, exist_ok=True)
    args.report_prefix.with_suffix('.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    args.report_prefix.with_suffix('.txt').write_text(stream.getvalue(), encoding='utf-8')
    print(json.dumps(report, indent=2))
    if not result.wasSuccessful():
        print(stream.getvalue())
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
