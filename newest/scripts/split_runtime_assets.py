from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "dist/SmartToken_Course_Runtime_Assets_single.zip"
PART_SIZE = 80 * 1024 * 1024


def main() -> None:
    if not ARCHIVE.is_file():
        raise FileNotFoundError(ARCHIVE)
    for path in ROOT.glob("dist/SmartToken_Course_Runtime_Assets.part*"):
        path.unlink()

    with ARCHIVE.open("rb") as source:
        index = 1
        while True:
            chunk = source.read(PART_SIZE)
            if not chunk:
                break
            part = ROOT / f"dist/SmartToken_Course_Runtime_Assets.part{index:02d}"
            with part.open("wb") as target:
                target.write(chunk)
            index += 1

    print(f"Split {ARCHIVE.name} into {index - 1} parts.")


if __name__ == "__main__":
    main()
