"""Fill the shared reference library (ADR-0008) from the old study folders. Copies only; never deletes or moves.

    python -I tools/reference_library.py --from ..\\shorts-studio --to ..\\shorts-references

Media (reference videos, contact sheets, frames) go to the library, outside git: they are third-party videos and
frames with the presenter's face. Text notes stay in git under references/<id>/. On the server the library is filled
from a private S3 prefix instead.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

MEDIA = {".mp4", ".jpg", ".jpeg", ".png", ".webp"}
# reference id in the library -> folder under the old project (relative), and optional file renames
SOURCES: dict[str, tuple[str, dict[str, str]]] = {
    "ishan_sharma_SN1pPQg-5PU": ("references/ishan_sharma_SN1pPQg-5PU", {}),
}
ONLY_LISTED: set[str] = set()


def copy_reference(src: Path, dest: Path, renames: dict[str, str], only_listed: bool) -> int:
    n = 0
    if only_listed:
        files = [(src / a, dest / b) for a, b in renames.items()]
        files += [(p, dest / p.name) for p in src.glob("comparison*") if p.suffix.lower() in MEDIA]
    else:
        files = [(p, dest / p.relative_to(src)) for p in src.rglob("*") if p.is_file() and p.suffix.lower() in MEDIA]
    for a, b in files:
        if not a.is_file():
            print(f"  missing: {a}", file=sys.stderr)
            continue
        if b.is_file() and b.stat().st_size == a.stat().st_size:
            continue  # already there: re-running is safe
        b.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(a, b)
        n += 1
    return n


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--from", dest="src", required=True, type=Path, help="old project root (shorts-studio)")
    p.add_argument("--to", dest="dest", required=True, type=Path, help="reference library folder")
    args = p.parse_args(argv)
    for ref, (rel, renames) in SOURCES.items():
        n = copy_reference(args.src / rel, args.dest / ref, renames, ref in ONLY_LISTED)
        print(f"{ref}: {n} file(s) copied")
    return 0


if __name__ == "__main__":
    sys.exit(main())
