"""Inspect a persisted local run without making provider calls."""
import argparse
import json
from pathlib import Path
from syh.src.run_store import SQLiteRunStore
from syh.src.reconcile import reconcile


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('request_id')
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--reconcile', action='store_true', help='check billing using stored catalog snapshot')
    args = parser.parse_args(argv)
    if not args.database.is_file():
        parser.error('database does not exist')
    row = SQLiteRunStore(args.database).inspect(args.request_id)
    if args.reconcile and row and row['result']:
        snapshot = next(e['models'] for e in row['events'] if e['kind'] == 'catalog_snapshot')
        row['accounting_check'] = reconcile(row['result'], snapshot)
    print(json.dumps(row, ensure_ascii=False, indent=2))
    return 0 if row is not None else 1


if __name__ == '__main__':
    raise SystemExit(main())
