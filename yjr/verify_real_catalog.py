"""Offline evidence and regression verification for the four catalog deliverables."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from yjr.src.model_catalog.real_catalog import RealCatalog

ROOT = Path(__file__).parent.resolve()


def main():
    os.chdir(ROOT.parent)
    catalog = RealCatalog()
    plan = json.loads((ROOT/'data/catalog/TaskPlan.user_request.json').read_text(encoding='utf-8'))
    output = ROOT/'data/catalog'
    for name, data in [('CandidateMatrix.json', catalog.filter_candidates(plan)),
                       ('offline_quality_report.json', catalog.offline_quality_report(plan))]:
        (output/name).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    result = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'yjr/tests', '-v'],
                            capture_output=True, text=True, encoding='utf-8',
                            env=dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1'))
    (output/'verification.txt').write_text(result.stdout+result.stderr, encoding='utf-8')
    manifest = dict(checked_on='2026-11-05', model_count=len(catalog.models),
                    inference_calls=0, execution_verification='unverified by user choice',
                    regression_exit_code=result.returncode,
                    rated_dimension_values=sum(v is not None for m in catalog.models for v in m['quality_scores'].values()),
                    unknown_dimension_values=sum(v is None for m in catalog.models for v in m['quality_scores'].values()),
                    sha256={str(p.relative_to(ROOT)).replace('\\', '/'): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in [ROOT/'configs/models.json', ROOT/'configs/model_sources.json',
                                      ROOT/'configs/quality_policy.json', output/'lmspeed.snapshot.json']})
    (output/'validation.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
