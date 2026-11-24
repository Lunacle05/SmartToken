"""Safely remove SYH duplicate paths from original main (7) after patch overlay.

Never removes syh/src/ or syh/tests/: only syh/src/src and syh/src/tests.
Aborts if any original duplicate file was changed after main (7).
"""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = json.loads((ROOT/"docs/integration/syh_original_duplicate_hashes.json").read_text(encoding="utf-8"))
DELETABLE = ("syh/src/src", "syh/src/tests")

def main():
    deleted = 0
    for rel in DELETABLE:
        folder = ROOT/rel
        if not folder.exists():
            continue
        files = sorted(f.relative_to(ROOT).as_posix() for f in folder.rglob("*") if f.is_file())
        expected_files = sorted(k for k in EXPECTED if k.startswith(rel+"/"))
        if files != expected_files:
            raise RuntimeError(f"Refusing to remove {rel}: files added/removed since baseline")
        for item in files:
            actual = hashlib.sha256((ROOT/item).read_bytes()).hexdigest()
            if actual != EXPECTED[item]:
                raise RuntimeError(f"Refusing to remove modified duplicate: {item}")
        shutil.rmtree(folder)
        deleted += len(files)
        print("Removed verified duplicate directory:", rel, "files:", len(files))
    print("Safe cleanup completed; original syh/src and syh/tests retained; deleted:", deleted)

if __name__ == "__main__":
    main()
