"""Workspaces: one per brand (ADR-0030). The top layer of the studio: shorts and long videos belong to one workspace
and are listed only there; each workspace has its brand file (`training/brands/<id>.md`), which every job of that
workspace gets in `input/style.md` between the style and the fixed rules.

Rows made before workspaces existed have no workspace and belong to the default one (Personal Studio).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

DEFAULT = "personal"
BRANDS_DIR = Path("training") / "brands"
WORKSPACE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}$")


class WorkspaceError(Exception):
    """An unknown workspace."""


def _head(text: str) -> dict[str, Any]:
    m = re.match(r"^---\n(.*?)\n---\n?", text.replace("\r\n", "\n"), re.S)
    try:
        return (yaml.safe_load(m.group(1)) or {}) if m else {}
    except yaml.YAMLError:
        return {}


def all_workspaces(root: Path) -> list[dict[str, Any]]:
    """Every workspace with a brand file, the default first."""
    out = []
    for path in sorted((root / BRANDS_DIR).glob("*.md")):
        if path.name.startswith("_"):
            continue
        head = _head(path.read_text(encoding="utf-8"))
        wid = str(head.get("id") or path.stem)
        if WORKSPACE_ID.match(wid):
            out.append({"id": wid, "name": str(head.get("name") or wid), "website": str(head.get("website") or "")})
    out.sort(key=lambda w: (w["id"] != DEFAULT, w["name"]))
    return out


def check(root: Path, workspace: str | None) -> str:
    """The workspace id to store: the default when none is given; an unknown one is refused."""
    wid = (workspace or "").strip().lower() or DEFAULT
    if wid == DEFAULT or any(w["id"] == wid for w in all_workspaces(root)):
        return wid
    raise WorkspaceError(f"unknown workspace {wid!r}")


def of(row: Any) -> str:
    """A job's or source's workspace; rows from before workspaces belong to the default one."""
    return getattr(row, "workspace", None) or DEFAULT


# ---- styles and references per workspace (ADR-0032) ----------------------------------------------------------------

# Modes, not trained styles: every workspace can make a short without a style of its own.
SHARED_STYLES = frozenset({"open", "auto"})


def style_owner(session: Any, style_id: str) -> str:
    from app.db import StyleWorkspace
    row = session.get(StyleWorkspace, style_id)
    return row.workspace if row is not None else DEFAULT


def style_in(session: Any, style_id: str, workspace: str | None) -> bool:
    """Whether a style can be listed and used in a workspace."""
    return style_id in SHARED_STYLES or style_owner(session, style_id) == (workspace or DEFAULT)


def claim_style(session: Any, style_id: str, workspace: str | None) -> None:
    """Record a new style's workspace (no commit; the caller commits with the style)."""
    from app.db import StyleWorkspace
    wid = workspace or DEFAULT
    row = session.get(StyleWorkspace, style_id)
    if row is None:
        session.add(StyleWorkspace(style_id=style_id, workspace=wid))
    else:
        row.workspace = wid


def brand_text(root: Path, workspace: str | None) -> str:
    """The brand file's body for a job (no YAML header), or "" when the workspace has none."""
    path = root / BRANDS_DIR / f"{workspace or DEFAULT}.md"
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.match(r"^---\n.*?\n---\n?", text, re.S)
    return (text[m.end():] if m else text).strip()
