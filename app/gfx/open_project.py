"""Frame `open` (ADR-0015): the agent designs every scene freely and writes the HyperFrames project by hand.

The agent writes `index.html` and `compositions/*.html` in the plan's `open.dir`. This module copies them into the
project folder, ships the media under fixed names, and refuses a project that is not self-contained:

    assets/presenter.<ext>   media.presenter (keyed presenter, or the camera clip)
    assets/voice.wav         media.voice
    assets/fonts/Inter.ttf, assets/fonts/PlayfairItalic.ttf
    assets/gsap.min.js
    <open.assets keys>       extra media (licensed B-roll, stills), each copied from the job folder

Checks (each failure is a PlanError that says what to fix): no remote URL, no external script except
`assets/gsap.min.js`, no network or eval calls, no iframe/object/embed/link; every local file a page references exists;
`index.html` is the 1080x1920 `main` composition with the plan's duration; every sub-composition it hosts exists,
has the matching `data-composition-id` and registers its timeline. Layout, type size, safe zone and reading time are
checked afterwards by tools/hf_gate.py.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path, PurePosixPath
from typing import Any

from app.gfx import tokens
from app.gfx.plan import Plan, PlanError

PAGE_TYPES = {".html", ".css", ".svg", ".png", ".jpg", ".jpeg", ".webp"}   # what the agent may write itself
GSAP_PATH = "assets/gsap.min.js"   # OpenMotion native contract (native.md)
REMOTE = re.compile(r"""(?:\b(?:src|href|data-composition-src)\s*=\s*["']\s*(?:https?:)?//)|"""
                    r"""(?:url\(\s*["']?\s*(?:https?:)?//)|(?:@import)""", re.I)
SCRIPT_TAG = re.compile(r"<script\b([^>]*)>", re.I)
SCRIPT_SRC = re.compile(r"""\bsrc\s*=\s*["']([^"']+)["']""", re.I)
BANNED_TAGS = re.compile(r"<\s*(iframe|object|embed|link|base|meta\s+http-equiv)\b", re.I)
# case-sensitive on purpose: `function (){}` is ordinary JS; `new Function(...)` is code from a string
BANNED_CALLS = re.compile(r"\b(fetch|XMLHttpRequest|WebSocket|EventSource|importScripts|eval|import)\s*\(|"
                          r"\bnew\s+(Function)\b")
LOCAL_REF = re.compile(r"""\b(?:src|href|data-composition-src)\s*=\s*["']([^"'#][^"']*)["']|"""
                       r"""url\(\s*["']?([^"')]+?)["']?\s*\)""", re.I)
HOST = re.compile(r"""<[^>]*\bdata-composition-src\s*=\s*["']([^"']+)["'][^>]*>""", re.I)
ATTR = r"""\b{}\s*=\s*["']([^"']*)["']"""


def _attr(tag: str, name: str) -> str | None:
    m = re.search(ATTR.format(re.escape(name)), tag, re.I)
    return m.group(1) if m else None


def _inside(base: Path, rel: str, what: str) -> Path:
    p = (base / rel).resolve()
    if not p.is_relative_to(base.resolve()):
        raise PlanError(f"{what} must be inside {base.name}/: {rel}")
    return p


def _project_path(rel: str) -> str:
    """A safe project-relative path (posix, no '..', no drive or leading slash)."""
    pp = PurePosixPath(rel.replace("\\", "/"))
    if pp.is_absolute() or ".." in pp.parts or ":" in rel or not pp.parts:
        raise PlanError(f"not a project-relative path: {rel!r}")
    return pp.as_posix()


def _copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_file() and dst.stat().st_size == src.stat().st_size and dst.stat().st_mtime >= src.stat().st_mtime:
        return
    shutil.copy2(src, dst)


def _check_page(rel: str, text: str, problems: list[str]) -> None:
    if REMOTE.search(text):
        problems.append(f"{rel}: remote reference (http/https, protocol-relative or @import); ship the file instead")
    if m := BANNED_TAGS.search(text):
        problems.append(f"{rel}: <{m.group(1)}> is not allowed")
    for attrs in SCRIPT_TAG.findall(text):
        src = SCRIPT_SRC.search(attrs)
        if src and src.group(1).lstrip("./") != GSAP_PATH:
            problems.append(f"{rel}: external script {src.group(1)!r}; only {GSAP_PATH} may be loaded")
    if m := BANNED_CALLS.search(text):
        problems.append(f"{rel}: {m.group(1) or m.group(2)}(...) is not allowed in a scene")


def _check_refs(rel: str, text: str, out_dir: Path, problems: list[str]) -> None:
    for a, b in LOCAL_REF.findall(text):
        ref = (a or b).strip()
        if not ref or ref.startswith(("data:", "#", "about:")) or "{" in ref or "$" in ref:
            continue
        ref = ref.split("?")[0].split("#")[0]
        try:
            path = _project_path(ref)
        except PlanError:
            problems.append(f"{rel}: reference {ref!r} leaves the project")
            continue
        if not (out_dir / path).is_file():
            problems.append(f"{rel}: references {path}, which is not in the project")


def _check_index(plan: Plan, index: str, out_dir: Path, problems: list[str]) -> list[str]:
    main = re.search(r"""<[^>]*\bdata-composition-id\s*=\s*["']main["'][^>]*>""", index, re.I)
    if not main:
        problems.append('index.html: no root element with data-composition-id="main"')
    else:
        tag = main.group(0)
        if _attr(tag, "data-width") != str(tokens.WIDTH) or _attr(tag, "data-height") != str(tokens.HEIGHT):
            problems.append(f"index.html: main must be data-width={tokens.WIDTH} data-height={tokens.HEIGHT}")
        try:
            dur = float(_attr(tag, "data-duration") or "nan")
        except ValueError:
            dur = float("nan")
        if not abs(dur - plan.duration) <= 1 / tokens.FPS:
            problems.append(f"index.html: main data-duration is {_attr(tag, 'data-duration')}, the plan says "
                            f"{plan.duration}")
    if not re.search(r"""__timelines\s*\[\s*["']main["']\s*\]""", index):
        problems.append('index.html: register the root timeline as window.__timelines["main"]')
    scenes = []
    for host in HOST.finditer(index):
        tag, src = host.group(0), _project_path(host.group(1))
        cid = _attr(tag, "data-composition-id")
        scenes.append(src)
        target = out_dir / src
        if not cid:
            problems.append(f"index.html: the host of {src} has no data-composition-id")
            continue
        if not target.is_file():
            continue                                  # reported by the reference check
        body = target.read_text(encoding="utf-8", errors="replace")
        if not re.search(rf"""data-composition-id\s*=\s*["']{re.escape(cid)}["']""", body):
            problems.append(f'{src}: its root must have data-composition-id="{cid}" (the id its host uses)')
        if not re.search(rf"""__timelines\s*\[\s*["']{re.escape(cid)}["']\s*\]""", body):
            problems.append(f'{src}: register its timeline as window.__timelines["{cid}"]')
    return scenes


def compose_open(plan: Plan, job_dir: Path, out_dir: Path, *, studio_root: Path, gsap_js: Path) -> dict[str, Any]:
    src_dir = _inside(job_dir, plan.open.dir, "open.dir")
    if not (src_dir / "index.html").is_file():
        raise PlanError(f"{plan.open.dir}/index.html not found: write the project there first")

    shipped: dict[str, Path] = {}
    presenter = _inside(job_dir, plan.media.presenter, "presenter video")
    voice = _inside(job_dir, plan.media.voice, "voice track")
    for what, p in (("presenter video", presenter), ("voice track", voice)):
        if not p.is_file():
            raise PlanError(f"{what} not found: {p.relative_to(job_dir.resolve()).as_posix()}")
    shipped[f"assets/presenter{presenter.suffix.lower()}"] = presenter
    shipped["assets/voice.wav"] = voice
    shipped[tokens.FONT_PROJECT_PATH] = studio_root / tokens.FONT_SOURCE
    shipped[tokens.SERIF_PROJECT_PATH] = studio_root / tokens.SERIF_SOURCE
    shipped[GSAP_PATH] = Path(gsap_js)
    for dst, rel in plan.open.assets.items():
        dst = _project_path(dst)
        if not dst.startswith("assets/"):
            raise PlanError(f"open.assets: {dst!r} must be under assets/")
        if dst in shipped:
            raise PlanError(f"open.assets: {dst!r} is a reserved name")
        src = _inside(job_dir, rel, f"open.assets[{dst}]")
        if not src.is_file():
            raise PlanError(f"open.assets[{dst}]: {rel} not found")
        shipped[dst] = src
    for dst, src in shipped.items():
        if not src.is_file():
            raise PlanError(f"missing studio file for {dst}: {src}")

    written: list[str] = []
    problems: list[str] = []
    for f in sorted(p for p in src_dir.rglob("*") if p.is_file()):
        rel = f.relative_to(src_dir).as_posix()
        if rel in shipped:
            problems.append(f"{plan.open.dir}/{rel}: {rel} is a reserved name that compose ships")
            continue
        if f.suffix.lower() not in PAGE_TYPES:
            problems.append(f"{plan.open.dir}/{rel}: file type {f.suffix or '(none)'} is not allowed; "
                            "media goes in open.assets")
            continue
        _copy(f, out_dir / rel)
        written.append(rel)
    if problems:
        raise PlanError("the open project is not valid:\n- " + "\n- ".join(problems))
    for dst, src in shipped.items():
        _copy(src, out_dir / dst)

    for rel in written:
        if rel.endswith((".html", ".css", ".svg")):
            text = (out_dir / rel).read_text(encoding="utf-8", errors="replace")
            _check_page(rel, text, problems)
            _check_refs(rel, text, out_dir, problems)
    scenes = _check_index(plan, (out_dir / "index.html").read_text(encoding="utf-8", errors="replace"), out_dir,
                          problems)
    if problems:
        raise PlanError("the open project is not valid:\n- " + "\n- ".join(problems))

    manifest = {
        "plan_sha256": hashlib.sha256(plan.model_dump_json().encode("utf-8")).hexdigest(),
        "style": plan.style, "frame": "open", "duration": plan.duration,
        "scenes": scenes,
        "effects": ["open"],
        "files": sorted([*written, *shipped]),
    }
    (out_dir / "compose.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")
    return manifest
