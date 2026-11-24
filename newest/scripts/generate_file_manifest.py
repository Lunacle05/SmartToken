from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

SOURCE_EXCLUDE_PREFIXES = (
    ".venv/",
    ".pytest_cache/",
    "workspace/",
    "dist/",
    "review/",
    "patch_verify_test/",
    "runtime_restore_path_test/",
    "review/patch_tmp/",
    "node_modules/",
    "__pycache__/",
    "ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/",
    "llc/artifacts/encoder/",
    "llc/artifacts/qwen-tokenizer/",
)

RUNTIME_INCLUDE_PREFIXES = (
    "ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/",
    "llc/artifacts/encoder/",
    "llc/artifacts/qwen-tokenizer/",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def expected_runtime_hashes() -> dict[str, str]:
    expected: dict[str, str] = {
        "ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors":
            "7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7",
    }

    encoder_manifest = json.loads((ROOT / "llc/artifacts/encoder-manifest.json").read_text(encoding="utf-8"))
    for row in encoder_manifest["files"]:
        expected[f"llc/artifacts/encoder/{row['path']}"] = row["sha256"]

    tokenizer_manifest = json.loads((ROOT / "llc/artifacts/qwen-tokenizer-manifest.json").read_text(encoding="utf-8"))
    for name, digest in tokenizer_manifest["files"].items():
        expected[f"llc/artifacts/qwen-tokenizer/{name}"] = digest

    return expected


def iter_files(prefixes: tuple[str, ...] | None = None, exclude: bool = False) -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix in {".pyc", ".pyo", ".log", ".sqlite3", ".sqlite"}:
            continue
        rel = relative(path)
        if prefixes is not None:
            if exclude:
                if any(rel.startswith(prefix) for prefix in prefixes):
                    continue
            else:
                if not any(rel.startswith(prefix) for prefix in prefixes):
                    continue
        else:
            if any(rel.startswith(prefix) for prefix in SOURCE_EXCLUDE_PREFIXES):
                continue
        files.append(path)
    return sorted(files, key=relative)


def main() -> None:
    expected = expected_runtime_hashes()
    entries: list[dict] = []

    for path in iter_files(exclude=True, prefixes=SOURCE_EXCLUDE_PREFIXES):
        rel = relative(path)
        entries.append({
            "path": rel,
            "size": path.stat().st_size,
            "sha256": sha256(path),
            "package": "source",
            "verification": "hash_recorded",
        })

    for path in iter_files(prefixes=RUNTIME_INCLUDE_PREFIXES):
        rel = relative(path)
        digest = sha256(path)
        expected_digest = expected.get(rel)
        entries.append({
            "path": rel,
            "size": path.stat().st_size,
            "sha256": digest,
            "package": "runtime_assets",
            "verification": "verified" if expected_digest == digest else "hash_recorded",
        })

    package_files: list[dict] = []
    if DIST.is_dir():
        for path in sorted(DIST.iterdir(), key=lambda item: item.name):
            if not path.is_file():
                continue
            if path.name == "SmartToken_Course_File_Manifest.json":
                continue
            package_files.append({
                "path": relative(path),
                "size": path.stat().st_size,
                "sha256": sha256(path),
                "package": "runtime_assets_part" if path.name.startswith("SmartToken_Course_Runtime_Assets.part") else "source",
                "verification": "hash_recorded",
            })

    manifest = {
        "manifest_version": "1.0",
        "project": "SmartToken Course Integrated",
        "source_package": "dist/SmartToken_Course_Source.zip",
        "runtime_assets_package": [
            f"dist/SmartToken_Course_Runtime_Assets.part{index:02d}" for index in range(1, 13)
        ],
        "files": entries,
        "package_files": package_files,
        "summary": {
            "source_file_count": sum(item["package"] == "source" for item in entries),
            "runtime_asset_file_count": sum(item["package"] == "runtime_assets" for item in entries),
            "verified_runtime_asset_count": sum(
                item["package"] == "runtime_assets" and item["verification"] == "verified" for item in entries
            ),
        },
    }

    output = DIST / "SmartToken_Course_File_Manifest.json"
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "files": len(entries)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
