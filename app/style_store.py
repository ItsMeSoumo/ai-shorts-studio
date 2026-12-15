"""Styles marketing edits in the app (ADR-0017 §3, ADR-0018, simplified by ADR-0026).

The git files in training/styles/ are version 0 of each style and the fallback. Every save in the app is live at once:
it becomes the active version for new jobs (no drafts, no approve step). Earlier texts stay in the database only as a
silent history, so a developer can restore one if an edit goes wrong. Jobs copy the resolved text into input/style.md
at creation, so a running job never changes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import ACTIVE, DeletedStyle, Job, StyleVersion, utcnow

MAX_TEXT = 2000           # notes and revise notes: ADR-0018 §1
MAX_STYLE_TEXT = 40_000   # a whole style file
DEFAULT_STYLE = "explainer"   # what `auto` means (CLAUDE.md)
UNDELETABLE = {DEFAULT_STYLE, "open", "auto"}   # `auto` and every fallback point at these
STYLE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,47}$")


class StyleError(Exception):
    """A request the style store refuses (unknown style, too long, wrong state)."""


@dataclass(frozen=True)
class Resolved:
    style_id: str
    version_id: int | None     # None = the git file
    version: int               # 0 = the git file
    text: str


def clean(text: str, field: str, limit: int = MAX_TEXT) -> str:
    text = (text or "").strip()
    if len(text) > limit:
        raise StyleError(f"{field} is {len(text)} characters; keep it under {limit}")
    return text


def git_file(root: Path, style_id: str) -> Path | None:
    from app.styles import style_files
    for path in style_files(root):
        if _head(path.read_text(encoding="utf-8")).get("id", path.stem) == style_id:
            return path
    return None


def _head(text: str) -> dict[str, Any]:
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    try:
        return (yaml.safe_load(m.group(1)) or {}) if m else {}
    except yaml.YAMLError:
        return {}


def header(text: str) -> dict[str, Any]:
    return _head(text)


def set_header(text: str, **values: Any) -> str:
    """Rewrite top-level `key: value` lines in the YAML header (adds missing keys). A replaced key loses its old
    block value too (indented lines or `- item` lines under it), so a list can become one flow-style line."""
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    head, body = (m.group(1), text[m.end():]) if m else ("", text)
    lines = head.splitlines()
    for key, value in values.items():
        line = f"{key}: {value}"
        idx = next((i for i, ln in enumerate(lines) if re.match(rf"^{re.escape(key)}\s*:", ln)), None)
        if idx is None:
            lines.append(line)
        else:
            end = idx + 1
            while end < len(lines) and (lines[end][:1].isspace() or lines[end].startswith("- ")):
                end += 1
            lines[idx:end] = [line]
    return "---\n" + "\n".join(lines) + "\n---\n" + body


def versions(session: Session, style_id: str) -> list[StyleVersion]:
    return list(session.scalars(select(StyleVersion).where(StyleVersion.style_id == style_id)
                                .order_by(StyleVersion.version.desc())).all())


def active(session: Session, style_id: str) -> StyleVersion | None:
    return session.scalars(select(StyleVersion).where(StyleVersion.style_id == style_id,
                                                      StyleVersion.active.is_(True))).first()


def db_style_ids(session: Session) -> set[str]:
    """Styles that exist only in the database (trained and approved), plus any with a version."""
    rows = session.scalars(select(StyleVersion.style_id).where(StyleVersion.status == "approved")).all()
    return set(rows)


def deleted_ids(session: Session | None) -> set[str]:
    if session is None:
        return set()
    return set(session.scalars(select(DeletedStyle.style_id)).all())


def exists(session: Session, root: Path, style_id: str) -> bool:
    if style_id in deleted_ids(session):
        return False
    return git_file(root, style_id) is not None or style_id in db_style_ids(session)


def delete_style(session: Session, root: Path, style_id: str) -> None:
    """Delete a style for good (ADR-0018): its database versions go; a git style is hidden. Refused for the default
    styles and while a job that uses it is still queued or running (that job would lose its rules)."""
    sid = style_id.strip().lower()
    if sid in UNDELETABLE:
        raise StyleError(f"{sid!r} is a default style and cannot be deleted")
    rows = versions(session, sid)
    in_git = git_file(root, sid) is not None
    if sid in deleted_ids(session) or (not rows and not in_git):
        raise KeyError(sid)
    busy = session.scalars(select(Job.id).where(Job.style == sid, Job.status.in_([str(a) for a in ACTIVE]))).first()
    if busy:
        raise StyleError(f"job {busy} still uses this style; wait for it to finish or cancel it first")
    for v in rows:
        session.delete(v)
    if in_git:
        session.add(DeletedStyle(style_id=sid))
    session.commit()


def resolve(session: Session, root: Path, style_id: str, version_id: int | None = None) -> Resolved:
    """The style text a new job uses: an explicit version (the one an earlier job used, for a revise), else the
    active one, else git."""
    sid = DEFAULT_STYLE if style_id == "auto" else style_id
    if sid in deleted_ids(session):
        raise StyleError(f"the style {sid!r} was deleted")
    if version_id is not None:
        v = session.get(StyleVersion, version_id)
        if v is None or v.style_id != sid:
            raise StyleError(f"style version {version_id} is not a version of {sid!r}")
        return Resolved(sid, v.id, v.version, v.text)
    v = active(session, sid)
    if v is not None:
        return Resolved(sid, v.id, v.version, v.text)
    path = git_file(root, sid)
    if path is None:
        raise StyleError(f"unknown style {sid!r}")
    return Resolved(sid, None, 0, path.read_text(encoding="utf-8"))


def _next_version(session: Session, style_id: str) -> int:
    return (session.scalar(select(func.max(StyleVersion.version)).where(StyleVersion.style_id == style_id)) or 0) + 1


def save_version(session: Session, root: Path, style_id: str, name: str, text: str, *,
                 reference_id: str | None = None, study_job_id: str | None = None, author: str = "",
                 note: str = "", origin: str = "edit") -> StyleVersion:
    """Save a style text and make it live for new jobs at once (ADR-0026). A new style id or a new text of one."""
    style_id = style_id.strip().lower()
    if not STYLE_ID.match(style_id) or style_id in ("auto", "open"):
        raise StyleError("style id: 2-48 lowercase letters, digits or dashes (not auto/open)")
    name = clean(name, "Name", 120) or style_id
    text = clean(text.replace(chr(13) + chr(10), chr(10)), "Style text", MAX_STYLE_TEXT)
    if not text:
        raise StyleError("the style text is empty")
    text = set_header(text, id=style_id, name=name, status="approved")
    v = StyleVersion(style_id=style_id, version=_next_version(session, style_id), name=name, text=text,
                     origin=origin, status="approved", author=clean(author, "Name", 80), note=clean(note, "Note"),
                     reference_id=reference_id, study_job_id=study_job_id, approved_at=utcnow())
    session.add(v)
    session.flush()
    for other in versions(session, style_id):
        other.active = other.id == v.id
    session.commit()
    return v


NEW_STYLE = """---
id: {id}
name: {name}
status: draft
best_for: {best_for}
avoid_for:
reference: none
effects: [open]
---
# Style: {name}

Write what this style looks and sounds like. The editor follows it for every creative choice; the fixed limits
(compliance, safe zone, minimum text size, licensed assets) still apply.

## Look
- Background, colours, fonts:

## Captions
- How many words at a time, size, colour, where on screen:

## presenter and B-roll
- How big presenter is, how often B-roll or graphics change:

## Pace and sound
- Cuts, camera moves, music, sound effects:

## Story
- How the short opens and ends:
"""


def save_edit(session: Session, root: Path, style_id: str, text: str, author: str = "",
              note: str = "") -> StyleVersion:
    """Marketing rewrites a style (ADR-0018 §6): the new text is live for the next video."""
    current = resolve(session, root, style_id)
    text = text.replace(chr(13) + chr(10), chr(10))
    if text.strip() == current.text.replace(chr(13) + chr(10), chr(10)).strip():
        raise StyleError("the style did not change")
    name = str(header(text).get("name") or header(current.text).get("name") or current.style_id)
    return save_version(session, root, current.style_id, name, text, author=author, note=note)


def new_style(session: Session, root: Path, style_id: str, name: str, best_for: str = "", author: str = "",
              note: str = "") -> StyleVersion:
    """A new style marketing writes from scratch, from a short outline. Live at once, like every save."""
    sid = style_id.strip().lower()
    if exists(session, root, sid) or versions(session, sid) or git_file(root, sid) is not None:
        raise StyleError(f"a style with the id {sid!r} already exists")
    name = clean(name, "Name", 120) or sid
    best = clean(best_for, "Best for", 300).replace(chr(10), " ") or "describe the clips this style suits"
    text = NEW_STYLE.format(id=sid, name=name, best_for=best)
    return save_version(session, root, sid, name, text, author=author, note=note or "new style")


def get(session: Session, version_id: int) -> StyleVersion:
    v = session.get(StyleVersion, version_id)
    if v is None:
        raise KeyError(version_id)
    return v


def to_dict(v: StyleVersion, text: bool = False) -> dict[str, Any]:
    out = {"id": v.id, "style_id": v.style_id, "version": v.version, "name": v.name, "origin": v.origin,
           "note": v.note, "reference_id": v.reference_id, "study_job_id": v.study_job_id,
           "created_at": _iso(v.created_at)}
    if text:
        out["text"] = v.text
    return out


def _iso(dt) -> str | None:
    from app.jobs import _iso as iso
    return iso(dt)
