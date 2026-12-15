"""Bring the references studied before the app (ADR-0008 library) into the References page.

    python -I -m app.reference_import --source <library or folder> [--source <flat folder> --flat-prefix opus_]

A source is either a library-style folder (one sub-folder per reference, named by its id) or a flat folder of
`<name>.mp4` files (with `--flat-prefix`, the id is `<prefix><name>`). For each reference with media:
- the media is copied (never moved) into the reference library `<REFERENCES_DIR>/<id>/`, the video as `ref.mp4`;
- its text from git (`references/<id>/source.yaml`, `MOTION.md`, `BREAKDOWN.md`) is copied next to it;
- its title and English notes come from `references/catalog.yaml`; an entry with `skip: true` is not imported;
- one `references_lib` row is added with status `ready`, and with WORKER_TARGET=ecs the folder is uploaded to S3.
Running it again adds only what is missing; an existing row or file is never changed.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from sqlalchemy.orm import Session

from app import references
from app.config import Settings
from app.db import ReferenceLib, init_db, make_engine

IMAGES = {".jpg", ".jpeg", ".png", ".webp"}
CATALOG = "references/catalog.yaml"
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")


@dataclass
class Found:
    ref_id: str
    video: Path | None = None
    images: list[Path] = field(default_factory=list)


def scan_library(src: Path) -> list[Found]:
    """One sub-folder per reference; the first .mp4 is the video, top-level images come along."""
    out = []
    for d in sorted(p for p in src.iterdir() if p.is_dir() and ID.match(p.name)):
        videos = sorted(d.glob("*.mp4"))
        images = sorted(p for p in d.iterdir() if p.is_file() and p.suffix.lower() in IMAGES)
        if videos or images:
            out.append(Found(d.name, videos[0] if videos else None, images))
    return out


def scan_flat(src: Path, prefix: str) -> list[Found]:
    """`<name>.mp4` (+ `<name>.jpg` as its cover) in one folder."""
    out = []
    for v in sorted(src.glob("*.mp4")):
        cover = v.with_suffix(".jpg")
        out.append(Found(f"{prefix}{v.stem}", v, [cover] if cover.is_file() else []))
    return [f for f in out if ID.match(f.ref_id)]


def load_catalog(path: Path) -> dict[str, dict]:
    """{id: {"title", "notes", "skip"}} from references/catalog.yaml; missing file -> {}."""
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    from app.style_store import MAX_TEXT
    out = {}
    for ref_id, entry in data.items():
        entry = entry or {}
        out[str(ref_id)] = {"title": str(entry.get("title") or "")[:160],
                            "notes": str(entry.get("notes") or "").strip()[:MAX_TEXT],
                            "skip": bool(entry.get("skip"))}
    return out


def duration(video: Path) -> float | None:
    if shutil.which("ffprobe") is None:
        return None
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                            str(video)], capture_output=True, text=True, timeout=60, check=True)
        return round(float(r.stdout.strip()), 1)
    except (subprocess.SubprocessError, OSError, ValueError):
        return None


def _copy(a: Path, b: Path) -> bool:
    if b.is_file():
        return False
    b.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(a, b)
    return True


def import_one(session: Session, settings: Settings, found: Found, catalog: dict[str, dict], s3=None) -> str:
    """'added', 'exists' (row already there; missing files are still filled in) or 'skipped'."""
    dest = references.folder(settings, found.ref_id)
    if found.video is not None:
        _copy(found.video, dest / references.VIDEO)
    for img in found.images:             # `<video name>.jpg` is the cover; other images keep their names
        is_cover = found.video is not None and img.stem == found.video.stem
        _copy(img, dest / (references.COVER if is_cover else img.name))
    if found.video is not None and not (dest / references.COVER).is_file():
        references.make_cover(dest / references.VIDEO, dest / references.COVER)
    jpgs = [p for p in found.images if p.suffix.lower() in (".jpg", ".jpeg")]
    if not (dest / references.COVER).is_file() and jpgs:      # no video: its first contact sheet is the cover
        _copy(jpgs[0], dest / references.COVER)
    text_dir = settings.root / "references" / found.ref_id
    for name in ("source.yaml", *references.TEXT_FILES):
        if (text_dir / name).is_file():
            _copy(text_dir / name, dest / name)
    if session.get(ReferenceLib, found.ref_id) is not None:
        return "exists"
    entry = catalog.get(found.ref_id, {})
    title, words = entry.get("title", ""), entry.get("notes", "")
    url = ""
    src_yaml = dest / "source.yaml"
    if src_yaml.is_file():
        meta = yaml.safe_load(src_yaml.read_text(encoding="utf-8")) or {}
        title = title or str(meta.get("title") or "")
        url = str(meta.get("url") or "")
    video = dest / references.VIDEO
    row = ReferenceLib(id=found.ref_id, title=(title or found.ref_id.replace("_", " "))[:160], notes=words,
                       author="", url=url, drive_json=json.dumps({"name": found.video.name if found.video
                                                                     else None, "imported": True}),
                       status="ready", duration_s=duration(video) if video.is_file() else None)
    session.add(row)
    session.commit()
    references.upload(settings, found.ref_id, s3)
    return "added"


def run(settings: Settings, sources: list[tuple[Path, str | None]], s3=None) -> dict[str, list[str]]:
    catalog = load_catalog(settings.root / CATALOG)
    sessions = init_db(make_engine(settings.db_url))
    found: dict[str, Found] = {}
    for src, prefix in sources:
        for f in (scan_flat(src, prefix) if prefix is not None else scan_library(src)):
            found.setdefault(f.ref_id, f)        # the first source wins for an id
    result: dict[str, list[str]] = {"added": [], "exists": [], "skipped": []}
    with sessions() as s:
        for f in found.values():
            if catalog.get(f.ref_id, {}).get("skip"):
                result["skipped"].append(f.ref_id)
                continue
            result[import_one(s, settings, f, catalog, s3)].append(f.ref_id)
    return result


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--source", action="append", type=Path, required=True,
                   help="library-style folder; repeat for more")
    p.add_argument("--flat-prefix", action="append", default=[],
                   help="for each --source in order: id prefix if it is a flat folder of <name>.mp4, '-' if not")
    args = p.parse_args(argv)
    prefixes = (args.flat_prefix + ["-"] * len(args.source))[:len(args.source)]
    sources = [(src, None if pre == "-" else pre) for src, pre in zip(args.source, prefixes, strict=True)]
    for src, _ in sources:
        if not src.is_dir():
            p.error(f"not a folder: {src}")
    res = run(Settings(), sources)
    print(f"added {len(res['added'])}: {', '.join(res['added']) or '-'}")
    print(f"already there {len(res['exists'])}: {', '.join(res['exists']) or '-'}")
    print(f"skipped (rejected in the catalog) {len(res['skipped'])}: {', '.join(res['skipped']) or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
