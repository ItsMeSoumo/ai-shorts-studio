"""Styles and their references (ADR-0008).

A style file (training/styles/<id>.md) names its reference folder in `reference:`. The reference has two halves:
- text in git: references/<ref>/source.yaml (where it comes from) and BREAKDOWN.md (what we measured)
- media outside git, in the reference library (REFERENCES_DIR): ref.mp4, contact sheets, frames
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from app.config import Settings

STYLES_DIR = Path("training") / "styles"
IMAGE = {".jpg", ".jpeg", ".png", ".webp"}
SERVABLE = IMAGE | {".mp4"}
MAX_IMAGES = 24
# contact sheets and technique sheets first: they show the whole reference at a glance
_FIRST = ("techniques", "sheet", "motion", "key_frames", "comparison")


def _split(text: str) -> tuple[dict[str, Any], str]:
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, m.group(2)


def is_style(path: Path) -> bool:
    """A selectable style has a YAML header with `id` and `name`. Notes next to the styles (README, EFFECTS,
    `<style>-taste.md`, `<style>-digest.md`, `_TEMPLATE.md`) are not styles."""
    if path.stem.startswith("_"):
        return False
    head, _ = _split(path.read_text(encoding="utf-8"))
    return bool(head.get("id")) and bool(head.get("name"))


def style_files(root: Path) -> list[Path]:
    return [p for p in sorted((root / STYLES_DIR).glob("*.md")) if is_style(p)]


def reference_ids(head: dict[str, Any]) -> list[str]:
    """`reference:` as one folder or a list (a combined style, ADR-0018 §7)."""
    raw = head.get("reference")
    items = raw if isinstance(raw, list) else [raw]
    out = []
    for item in items:
        ref = str(item or "").strip().strip("/")
        if ref and ref.lower() != "none":
            out.append(ref.split("/")[-1])
    return out


def reference_id(head: dict[str, Any]) -> str | None:
    """'references/grok_clip01/' -> 'grok_clip01'; 'none' or empty -> None; a list -> its first (the main one)."""
    ids = reference_ids(head)
    return ids[0] if ids else None


def reference_info(settings: Settings, ref: str | None, full: bool = False) -> dict[str, Any] | None:
    if not ref:
        return None
    media_dir = settings.reference_library / ref
    # git references keep their text in references/<ref>/; references added in the app (ADR-0018) keep it with media
    text_dir = settings.root / "references" / ref
    if not (text_dir / "source.yaml").is_file() and (media_dir / "source.yaml").is_file():
        text_dir = media_dir
    src: dict[str, Any] = {}
    if (text_dir / "source.yaml").is_file():
        src = yaml.safe_load((text_dir / "source.yaml").read_text(encoding="utf-8")) or {}
    images = sorted((p.name for p in media_dir.glob("*") if p.is_file() and p.suffix.lower() in IMAGE),
                    key=lambda n: (not n.lower().startswith(_FIRST), n)) if media_dir.is_dir() else []
    video = next((p.name for p in sorted(media_dir.glob("*.mp4"))), None) if media_dir.is_dir() else None
    info = {"id": ref, "title": src.get("title"), "creator": src.get("creator"), "url": src.get("url") or None,
            "added": str(src["added"]) if src.get("added") else None, "use": src.get("use"),
            "notes": src.get("notes"), "images": images[:MAX_IMAGES], "video": video,
            "frames": len(list((media_dir / "frames").glob("*"))) if (media_dir / "frames").is_dir() else 0,
            "available": media_dir.is_dir() and bool(images or video)}
    if full:
        bd = text_dir / "BREAKDOWN.md"
        info["breakdown"] = bd.read_text(encoding="utf-8") if bd.is_file() else None
    return info


def _style_entry(settings: Settings, head: dict[str, Any], body: str, fallback_id: str,
                 version: dict[str, Any] | None, full: bool) -> dict[str, Any]:
    ref_id = reference_id(head)
    out = {"id": head.get("id", fallback_id), "name": head.get("name", fallback_id),
           "best_for": head.get("best_for", ""), "avoid_for": head.get("avoid_for", ""),
           "reference": reference_info(settings, ref_id, full=full),
           "also_references": [reference_info(settings, r) for r in reference_ids(head)[1:]],
           # every reference with what to take / avoid from it (ADR-0023); the two fields above stay for old screens
           "references": [{**(reference_info(settings, e["id"]) or {}), **e} for e in _ref_entries(head)],
           "sound": _sound(head),
           "version": version["version"] if version else 0,
           "last_edited": version["edited"] if version else None,      # None = the git file, never edited here
           "from_git": version is None or version.get("from_git", False)}
    if full:
        out.update({"effects": head.get("effects") or [], "last_reviewed": str(head.get("last_reviewed") or ""),
                    "notes": body.strip()})
    return out


def _sound(head: dict[str, Any]) -> dict[str, Any]:
    from app.style_refs import sound
    return sound(head)


def _ref_entries(head: dict[str, Any]) -> list[dict[str, str]]:
    from app.style_refs import entries
    return entries(head)


def _active_versions(session) -> dict[str, dict[str, Any]]:
    if session is None:
        return {}
    from sqlalchemy import select

    from app.db import StyleVersion
    from app.jobs import _iso
    rows = session.scalars(select(StyleVersion).where(StyleVersion.active.is_(True))).all()
    return {v.style_id: {"version": v.version, "edited": _iso(v.created_at), "text": v.text} for v in rows}


def list_styles(settings: Settings, session=None) -> list[dict[str, Any]]:
    """Git styles (with their active database version, if any) and styles that exist only in the database."""
    from app.style_store import deleted_ids
    live = _active_versions(session)
    gone = deleted_ids(session)
    out, seen = [], set(gone)
    for path in style_files(settings.root):
        head, body = _split(path.read_text(encoding="utf-8"))
        sid = head.get("id", path.stem)
        if sid in gone:
            continue
        v = live.get(sid)
        if v:
            head, body = _split(v["text"])
            v = {**v, "from_git": True}
        out.append(_style_entry(settings, head, body, sid, v, full=False))
        seen.add(sid)
    for sid, v in sorted(live.items()):
        if sid not in seen:
            head, body = _split(v["text"])
            out.append(_style_entry(settings, head, body, sid, v, full=False))
    return out


def style_detail(settings: Settings, style_id: str, session=None) -> dict[str, Any] | None:
    from app.style_store import deleted_ids
    if style_id in deleted_ids(session):
        return None
    live = _active_versions(session).get(style_id)
    path = next((p for p in style_files(settings.root)
                 if _split(p.read_text(encoding="utf-8"))[0].get("id", p.stem) == style_id), None)
    if live:
        head, body = _split(live["text"])
        return _style_entry(settings, head, body, style_id, {**live, "from_git": path is not None}, full=True)
    if path is None:
        return None
    head, body = _split(path.read_text(encoding="utf-8"))
    return _style_entry(settings, head, body, style_id, None, full=True)


def reference_file(settings: Settings, style_id: str, name: str, session=None) -> Path | None:
    """A top-level media file of a style's reference, or None (no paths, no other folders)."""
    detail = style_detail(settings, style_id, session)
    ref = (detail or {}).get("reference")
    if not ref or "/" in name or "\\" in name or Path(name).suffix.lower() not in SERVABLE:
        return None
    path = (settings.reference_library / ref["id"] / name).resolve()
    if path.parent != (settings.reference_library / ref["id"]).resolve() or not path.is_file():
        return None
    return path
