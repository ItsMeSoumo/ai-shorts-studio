"""Which references a style uses, and what to take from each one (ADR-0023).

The list lives in the style's own YAML header, so the editor reads it with the rest of the style:
    reference: ["ishan_sharma_SN1pPQg-5PU", "opus_cobalt_cards"]
    reference_use: {"opus_cobalt_cards": {"take": "card colours", "avoid": "the fast zooms"}}
Changing the list is a style edit like any other: it is saved live at once (ADR-0026).
"""
from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app import style_store
from app.config import Settings
from app.db import ReferenceLib, StyleVersion
from app.style_store import StyleError, clean

MAX_REFS = 30
MAX_NOTE = 500


def entries(head: dict[str, Any]) -> list[dict[str, str]]:
    """The style's references in order, each with its take / avoid notes ("" when none)."""
    from app.styles import reference_ids
    use = head.get("reference_use")
    use = use if isinstance(use, dict) else {}
    out = []
    for ref_id in reference_ids(head):
        note = use.get(ref_id)
        note = note if isinstance(note, dict) else {}
        out.append({"id": ref_id, "take": str(note.get("take") or ""), "avoid": str(note.get("avoid") or "")})
    return out


def known(session: Session, settings: Settings, ref_id: str) -> bool:
    """A reference that can be added to a style: in the app library (not in the trash) or a git reference."""
    row = session.get(ReferenceLib, ref_id)
    if row is not None:
        return row.deleted_at is None
    return (settings.root / "references" / ref_id).is_dir() or (settings.reference_library / ref_id).is_dir()


def with_references(text: str, items: list[dict[str, str]]) -> str:
    """The style text with its `reference:` and `reference_use:` header lines replaced (JSON is valid YAML)."""
    ids = [i["id"] for i in items]
    use = {i["id"]: {k: i[k] for k in ("take", "avoid") if i[k]} for i in items if i["take"] or i["avoid"]}
    return style_store.set_header(text, reference=json.dumps(ids) if ids else "none",
                                  reference_use=json.dumps(use, ensure_ascii=False) if use else "{}")


def _clean_items(items: list[dict[str, Any]]) -> list[dict[str, str]]:
    if len(items) > MAX_REFS:
        raise StyleError(f"a style can use at most {MAX_REFS} references")
    out, seen = [], set()
    for item in items:
        ref_id = str(item.get("id") or "").strip().strip("/").split("/")[-1]
        if not ref_id:
            raise StyleError("a reference has no id")
        if ref_id in seen:
            raise StyleError(f"the reference {ref_id!r} is listed twice")
        seen.add(ref_id)
        out.append({"id": ref_id,
                    "take": clean(str(item.get("take") or ""), f"What to take from {ref_id}", MAX_NOTE),
                    "avoid": clean(str(item.get("avoid") or ""), f"What to avoid from {ref_id}", MAX_NOTE)})
    return out


def with_summary(text: str, summary: str) -> str:
    """The style text with its body (the summary of what was learned) replaced; the YAML header stays as it is."""
    m = re.match(r"^---\n.*?\n---\n?", text, re.S)
    head = m.group(0) if m else ""
    if head and not head.endswith("\n"):
        head += "\n"
    return head + summary.strip() + "\n"


def set_summary(session: Session, settings: Settings, style_id: str, summary: str, note: str = "") -> StyleVersion:
    """Marketing rewrites the summary without touching the header (name, references, notes); saved live."""
    summary = clean(summary.replace("\r\n", "\n"), "The summary", style_store.MAX_STYLE_TEXT)
    if not summary:
        raise StyleError("the summary is empty")
    base = style_store.resolve(session, settings.root, style_id).text.replace("\r\n", "\n")
    return style_store.save_edit(session, settings.root, style_id, with_summary(base, summary),
                                 note=note or "summary edited")


MOODS = ("calm", "warm", "hopeful", "curious", "upbeat", "tense", "serious")   # tools/music.py MOODS


def sound(head: dict[str, Any]) -> dict[str, Any]:
    """The style's sound settings from its header (ADR-0028): music moods ([] = none) and SFX on or off."""
    raw = head.get("music")
    moods = [str(m).lower() for m in raw if str(m).lower() in MOODS] if isinstance(raw, list) else \
        ([str(raw).lower()] if isinstance(raw, str) and str(raw).lower() in MOODS else [])
    return {"music": moods, "sfx": head.get("sfx") is True}


def set_sound(session: Session, settings: Settings, style_id: str, music: list[str], sfx: bool) -> StyleVersion:
    """Set the style's music moods and SFX switch in its header; saved live. QA 18 and 19 hold every short to it."""
    bad = [m for m in music if m not in MOODS]
    if bad:
        raise StyleError(f"unknown mood: {', '.join(bad)} (use {', '.join(MOODS)})")
    base = style_store.resolve(session, settings.root, style_id).text.replace("\r\n", "\n")
    text = style_store.set_header(base, music=json.dumps(list(dict.fromkeys(music))) if music else "none",
                                  sfx="true" if sfx else "false")
    return style_store.save_edit(session, settings.root, style_id, text, note="sound settings")


def fixed_rules(settings: Settings) -> str:
    """The rules the app adds to every job's style (ADR-0023). Shown read-only next to the style."""
    path = settings.root / "training" / "styles" / "_FIXED.md"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def set_references(session: Session, settings: Settings, style_id: str, items: list[dict[str, Any]],
                   note: str = "") -> StyleVersion:
    """Add, remove, reorder references or change their notes; saved live. A reference the style already lists may
    stay even if this server lacks its media, so removing one never fails because of another."""
    wanted = _clean_items(items)
    base = style_store.resolve(session, settings.root, style_id).text
    current = entries(style_store.header(base))
    have = {e["id"] for e in current}
    unknown = [i["id"] for i in wanted if i["id"] not in have and not known(session, settings, i["id"])]
    if unknown:
        raise StyleError(f"unknown reference: {', '.join(unknown)}")
    if wanted == current:
        raise StyleError("the references did not change")
    text = with_references(base, wanted)
    return style_store.save_edit(session, settings.root, style_id, text, note=note or "references changed")
