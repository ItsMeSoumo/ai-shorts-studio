"""Rebuild a style's summary from its references (ADR-0023 §6, PR 3).

Marketing changes which references a style uses and what to take from each; this rewrites the style's summary (its
body) to match. It does not watch the videos again: every reference already has a saved study (`MOTION.md`, or
`BREAKDOWN.md`), so the job copies those texts in and Claude writes a new summary from them, the take / leave-out
notes and the current summary. The new summary is saved live at once (ADR-0026); the earlier text stays in the
database as silent history.

    style text (header + summary) ─┐
    saved study of each reference ─┼─> job `rebuild-*` (training/REBUILD.md) ─> out/STYLE_SUMMARY.md ─> live style
    take / leave-out notes ────────┘
"""
from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import jobs, style_store
from app.config import Settings
from app.db import ACTIVE, Job, JobStatus, StyleVersion
from app.style_refs import entries, with_summary
from app.worker.run_job import now_iso

KIND = "rebuild"
STUDY_FILES = ("MOTION.md", "BREAKDOWN.md")      # what a finished study leaves next to a reference
BASE = "input/style.md"                          # the style text the rebuild starts from (header kept as is)
META = "input/rebuild.json"
SUMMARY = "out/STYLE_SUMMARY.md"
RESULT_OK = {JobStatus.DONE, JobStatus.NEEDS_HUMAN}


class RebuildError(Exception):
    """A rebuild that is refused (no references, none studied, one already running)."""


def study_files(settings: Settings, ref_id: str) -> list[Path]:
    """The saved study of a reference. Git references keep it in references/<id>/, references added in the app keep
    it with their media in the reference library (the same two places the Style page reads, app/styles.py)."""
    for folder in (settings.root / "references" / ref_id, settings.reference_library / ref_id):
        found = [folder / name for name in STUDY_FILES if (folder / name).is_file()]
        if found:
            return found
    return []


def running(session: Session) -> Job | None:
    """A study or rebuild already queued or running: one at a time keeps Claude usage low (as for studies)."""
    return session.scalars(select(Job).where(Job.kind.in_(["study", KIND]), Job.status.in_(list(ACTIVE)))).first()


def start(session: Session, settings: Settings, style_id: str) -> Job:
    """Queue a rebuild of the live style's summary from the references it lists now."""
    r = style_store.resolve(session, settings.root, style_id)
    style_id, version_id = r.style_id, r.version_id
    text = r.text.replace("\r\n", "\n")
    refs = entries(style_store.header(text))
    if not refs:
        raise RebuildError("this style lists no references; add some in the References card first")
    studied, missing = [], []
    for ref in refs:
        files = study_files(settings, ref["id"])
        (studied if files else missing).append({**ref, "files": files})
    if not studied:
        raise RebuildError("none of these references has a saved study yet; study them on the Train page first")
    busy = running(session)
    if busy is not None:
        raise RebuildError(f"a study or rebuild is already running ({busy.clip_name}); wait for it to finish")
    job_id = f"rebuild-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
    create_folder(settings.root, job_id, style_id, text, studied, missing,
                  meta={"style_id": style_id, "from_version_id": version_id})
    name = str(style_store.header(text).get("name") or style_id)
    job = Job(id=job_id, style=style_id, mode="test", clip_name=f"Rebuild summary: {name}"[:200], notes="",
              status=JobStatus.QUEUED, kind=KIND, style_version=version_id)
    session.add(job)
    session.commit()
    return job


def _note(text: str) -> str:
    return text.strip() or "-"


# "I liked the whole video": English and the Hinglish marketing writes ("pura video", "sab kuch").
_WHOLE = re.compile(r"\b(whole|entire|everything|all of it|full video|pura|poora|sab ?kuch|saara)\b", re.I)


def scope(take: str) -> str:
    """ADR-0024 §2: an empty "take from it" note, or one that says the whole video, means every technique of the
    reference; a specific note means the parts it names, in depth (the study is still read whole)."""
    take = take.strip()
    return "whole video" if not take or _WHOLE.search(take) else "the note"


def create_folder(root: Path, job_id: str, style_id: str, text: str, studied: list[dict[str, Any]],
                  missing: list[dict[str, Any]], meta: dict[str, Any]) -> Path:
    """jobs/<id>/: brief.md, input/style.md, input/studies/<ref>/<MOTION|BREAKDOWN>.md, input/rebuild.json.
    Everything the agent reads is copied in, so the job runs the same on this server and on Fargate."""
    job = root / "jobs" / job_id
    if job.exists():
        raise FileExistsError(f"job already exists: {job}")
    for sub in ("input/studies", "out"):
        (job / sub).mkdir(parents=True)
    (job / BASE).write_text(text, encoding="utf-8")
    lines = []
    for ref in studied:
        dest = job / "input" / "studies" / ref["id"]
        dest.mkdir()
        names = []
        for src in ref["files"]:
            shutil.copy2(src, dest / src.name)
            names.append(f"input/studies/{ref['id']}/{src.name}")
        lines.append(f"### `{ref['id']}`\n- saved study: {', '.join(names)}\n"
                     f"- scope: {scope(ref['take'])}\n"
                     f"- take from it: {_note(ref['take'])}\n- leave out: {_note(ref['avoid'])}\n")
    gaps = "".join(f"- `{r['id']}` (take: {_note(r['take'])}; leave out: {_note(r['avoid'])})\n"
                   for r in missing) or "- none\n"
    (job / META).write_text(json.dumps({**meta, "references": [r["id"] for r in studied],
                                        "not_studied": [r["id"] for r in missing]}, indent=1), encoding="utf-8")
    (job / "brief.md").write_text(
        f"# Brief: {job_id}\n\n"
        f"- kind: {KIND}\n"
        f"- style: {style_id}\n"
        f"- current style: {BASE} (header + summary; follow training/REBUILD.md)\n"
        f"- created: {now_iso()}\n\n"
        f"## References, in order, with what marketing wants from each\n" + "\n".join(lines) + "\n"
        f"## References with no saved study (do not invent rules for them)\n{gaps}",
        encoding="utf-8")
    return job


def after_rebuild(session: Session, settings: Settings, job: Job) -> StyleVersion | None:
    """When a rebuild finishes, its new summary becomes the live style. Runs once."""
    if (job.kind or "edit") != KIND or job.status not in RESULT_OK:
        return None
    made = version_of(session, job.id)
    if made is not None:
        return made
    folder = jobs.job_dir(settings, job)
    summary_file, base_file = folder / SUMMARY, folder / BASE
    if not summary_file.is_file() or not base_file.is_file():
        job.status, job.error = JobStatus.FAILED, "the rebuild ended without writing a new summary"
        session.commit()
        return None
    base = base_file.read_text(encoding="utf-8")
    summary = summary_file.read_text(encoding="utf-8").replace("\r\n", "\n")
    try:
        summary = style_store.clean(_strip_header(summary), "The summary", style_store.MAX_STYLE_TEXT)
        if not summary:
            raise style_store.StyleError("the new summary is empty")
        name = str(style_store.header(base).get("name") or job.style)
        return style_store.save_version(session, settings.root, job.style, name, with_summary(base, summary),
                                        study_job_id=job.id, note="summary rebuilt from its references")
    except style_store.StyleError as exc:
        job.status, job.error = JobStatus.FAILED, f"the new summary could not be saved: {exc}"
        session.commit()
        return None


def _strip_header(text: str) -> str:
    """The agent writes the body only; if it copied a YAML header anyway, drop it (the base header is kept)."""
    m = re.match(r"^\s*---\n.*?\n---\n?", text, re.S)
    return (text[m.end():] if m else text).strip()


def version_of(session: Session, job_id: str) -> StyleVersion | None:
    return session.scalars(select(StyleVersion).where(StyleVersion.study_job_id == job_id)).first()


def latest(session: Session, settings: Settings, style_id: str) -> dict[str, Any] | None:
    """The style's most recent rebuild, for the Style page: its job, whether it saved, and what had no study."""
    job = session.scalars(select(Job).where(Job.kind == KIND, Job.style == style_id)
                          .order_by(Job.created_at.desc())).first()
    if job is None:
        return None
    meta_file = jobs.job_dir(settings, job) / META
    meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.is_file() else {}
    result = json.loads(job.result_json) if job.result_json else {}
    return {"job": jobs.to_dict(job), "saved": version_of(session, job.id) is not None,
            "references": meta.get("references", []), "not_studied": meta.get("not_studied", []),
            # listed references no rule of the new summary comes from: candidates to remove
            "unused": [str(r) for r in result.get("references_unused") or []]}
