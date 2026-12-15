"""Reproducible local evidence: every artifact here is MOCK, not an experiment."""
import json
from pathlib import Path
from optimization.src.mocks import load, mock_service


def main():
    target = Path(__file__).resolve().parent / 'examples'
    target.mkdir(exist_ok=True)
    for name, change in [('split', {}), ('direct', {'allow_split': False}), ('infeasible', {'budget_usd': 0})]:
        r, service = load('01_'), mock_service()
        r['constraints'].update(change)
        result = service.run(r)
        (target / f'RunResult.{name}.mock.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        (target / f'OptimizationDecision.{name}.mock.json').write_text(json.dumps(service.last_decision, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'MOCK {name}: {result["status"]}, actual_total_cost_usd={result.get("actual_total_cost_usd")}')


if __name__ == '__main__':
    main()
