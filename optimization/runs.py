"""Inspect a persisted local run without making provider calls."""
import argparse
import json
from pathlib import Path
from optimization.src.run_store import SQLiteRunStore
from optimization.src.reconcile import reconcile
from optimization.src.contracts import ContractError


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('request_id')
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--reconcile', action='store_true', help='check billing using stored catalog snapshot')
    args = parser.parse_args(argv)
    if not args.database.is_file():
        parser.error('database does not exist')
    row = SQLiteRunStore(args.database).inspect(args.request_id)
    status = 0 if row is not None else 1
    if args.reconcile and row:
        try:
            if row['state'] != 'finished' or not row['result']:
                raise ContractError('Run is unfinished; inspect call_started events and LLC receipts before any retry', 'RUN_IN_PROGRESS')
            snapshot = next((e['models'] for e in row['events'] if e['kind'] == 'catalog_snapshot'), None)
            if snapshot is None:
                raise ContractError('No valid catalog snapshot; automatic billing verification unavailable')
            row['accounting_check'] = reconcile(row['result'], snapshot, events=row['events'])
        except ContractError as exc:
            row['accounting_check'] = dict(accounting_consistent=False, error=dict(code=exc.code, message=str(exc)))
            status = 2
    print(json.dumps(row, ensure_ascii=False, indent=2))
    return status


if __name__ == '__main__':
    raise SystemExit(main())
