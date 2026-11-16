#!/usr/bin/env python3
"""Verify byte-for-byte dataset files from the bundled manifest. stdlib only."""
import csv, hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[4]
manifest=Path(__file__).with_name('dataset_file_manifest.csv')
with manifest.open(encoding='utf-8-sig',newline='') as f:
    rows=list(csv.DictReader(f))
failed=[]
for item in rows:
    p=root/item['repository_path']
    if not p.is_file(): failed.append((item['repository_path'],'MISSING'));continue
    actual=hashlib.sha256(p.read_bytes()).hexdigest()
    if actual!=item['sha256']:failed.append((item['repository_path'],'HASH_MISMATCH'))
print(f'Verified {len(rows)-len(failed)}/{len(rows)} catalogued files')
for file,error in failed: print('FAIL',file,error)
raise SystemExit(1 if failed else 0)
