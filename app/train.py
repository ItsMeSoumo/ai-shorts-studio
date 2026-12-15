"""Train (ADR-0017, ADR-0018 §4): reference → study → rule-by-rule review → draft version → test video → approve.

The study runs as a job (`kind: study`, training/STUDY.md) on the same worker as edits. Its draft
(`out/STYLE_DRAFT.md`) is split into reviewable rules here; the person keeps, drops or edits each one, and the result is
saved as a draft style version (app/style_store.py). Only Approve makes it active.
"""
from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import jobs, references, style_store, workspaces
from app.config import Settings
from app.db import ACTIVE, Job, JobStatus, ReferenceLib, StyleVersion
from app.worker.run_job import COMBINE_FILE, create_combo_study, create_study

DRAFT = "out/STYLE_DRAFT.md"
BREAKDOWN = "out/BREAKDOWN.md"
MOTION = "out/MOTION.md"            # the scene-by-scene study, OpenMotion's method (training/STUDY.md)
MOTION_DIR = "out/MOTION"           # a combination study: one <reference id>.md each
CONTACT_SHEET = "study/contact_sheet.jpg"
MAX_COMBINE = 6          # references in one combination study: each adds measuring time and Claude usage


class TrainError(Exception):
    """A Train request that is refused (wrong state, missing files)."""


# ---- studies -------------------------------------------------------------------------------------------------------

def start_study(session: Session, settings: Settings, ref_id: str, notes: str = "", author: str = "") -> Job:
    ref = session.get(ReferenceLib, ref_id)
    if ref is None:
        raise KeyError(ref_id)
    if ref.status != "ready":
        raise TrainError("this reference is not downloaded yet")
    video = references.folder(settings, ref_id) / references.VIDEO
    if not video.is_file():
        raise TrainError("the reference video is missing from the library")
    try:
        notes = style_store.clean(notes or ref.notes, "Notes")
    except style_store.StyleError as exc:
        raise TrainError(str(exc)) from exc
    _no_running_study(session)
    job_id = f"study-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
    create_study(settings.root, job_id, video, notes)
    job = Job(id=job_id, style="study", mode="test", clip_name=ref.title, notes=notes, status=JobStatus.QUEUED,
              kind="study", workspace=workspaces.of(ref))
    session.add(job)
    ref.study_job_id = job_id
    session.commit()
    return job


def _no_running_study(session: Session) -> None:
    # a summary rebuild (app/rebuild.py) is the same kind of Claude work: one of either at a time
    running = session.scalars(select(Job).where(Job.kind.in_(["study", "rebuild"]),
                                                Job.status.in_(list(ACTIVE)))).first()
    if running is not None:
        raise TrainError(f"a study is already running ({running.clip_name}); one at a time keeps Claude usage low")


def start_combination(session: Session, settings: Settings, items: list[dict[str, str]], notes: str = "",
                      title: str = "", author: str = "") -> Job:
    """ADR-0018 §7: one study over several references, each with what to take from it, into one draft style."""
    ids = [str(it.get("reference_id") or "") for it in items]
    if len(ids) < 2:
        raise TrainError("pick at least two references to combine (for one, start a normal study)")
    if len(ids) > MAX_COMBINE:
        raise TrainError(f"combine at most {MAX_COMBINE} references in one study")
    if len(set(ids)) != len(ids):
        raise TrainError("each reference once")
    picked = []
    try:
        notes = style_store.clean(notes, "Notes")
        for it, rid in zip(items, ids, strict=True):
            ref = session.get(ReferenceLib, rid)
            if ref is None:
                raise KeyError(rid)
            video = references.folder(settings, rid) / references.VIDEO
            if ref.status != "ready" or not video.is_file():
                raise TrainError(f"the video of '{ref.title}' is not in the library")
            take = style_store.clean(str(it.get("notes") or ""), f"Notes for '{ref.title}'")
            picked.append({"id": rid, "title": ref.title, "video": video, "notes": take,
                           "workspace": workspaces.of(ref)})
    except style_store.StyleError as exc:
        raise TrainError(str(exc)) from exc
    spaces = {p.pop("workspace") for p in picked}
    if len(spaces) > 1:                            # ADR-0032: a style is trained from one workspace's references
        raise TrainError("combine references of one workspace only")
    _no_running_study(session)
    job_id = f"study-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
    create_combo_study(settings.root, job_id, picked, notes)
    name = style_store.clean(title, "Title", 160) or "Combination: " + ", ".join(p["title"] for p in picked)
    job = Job(id=job_id, style="study", mode="test", clip_name=name[:200], notes=notes, status=JobStatus.QUEUED,
              kind="study", workspace=spaces.pop())
    session.add(job)
    session.commit()
    return job


def combo_references(settings: Settings, job: Job) -> list[dict[str, Any]] | None:
    """The references of a combination study, or None for a one-reference study."""
    path = jobs.job_dir(settings, job) / COMBINE_FILE
    if not path.is_file():
        return None
    try:
        return [{"id": r["id"], "title": r.get("title"), "notes": r.get("notes", "")}
                for r in json.loads(path.read_text(encoding="utf-8"))]
    except (ValueError, KeyError, TypeError):
        return None


def after_study(session: Session, settings: Settings, job: Job) -> list[str]:
    """When a study finishes, its scene-by-scene study (MOTION.md), breakdown and contact sheet join the reference
    (shown on the References page). A combination study gives each reference its own out/MOTION/<id>.md."""
    if (job.kind or "edit") != "study":
        return []
    folder = jobs.job_dir(settings, job)
    combo = combo_references(settings, job)
    if combo is not None:
        plan = {r["id"]: [(f"{MOTION_DIR}/{r['id']}.md", "MOTION.md")] for r in combo}
    else:
        ref = session.scalars(select(ReferenceLib).where(ReferenceLib.study_job_id == job.id)).first()
        if ref is None:
            return []
        plan = {ref.id: [(MOTION, "MOTION.md"), (BREAKDOWN, "BREAKDOWN.md"), (CONTACT_SHEET, "contact_sheet.jpg")]}
    copied = []
    for ref_id, files in plan.items():
        if session.get(ReferenceLib, ref_id) is None:
            continue
        dest = references.folder(settings, ref_id)
        done = []
        for rel, name in files:
            src = folder / rel
            if src.is_file():
                dest.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest / name)
                done.append(name)
        if done:
            references.upload(settings, ref_id)
            copied += [f"{ref_id}/{n}" for n in done] if combo is not None else done
    return copied


def study_dict(session: Session, settings: Settings, job: Job) -> dict[str, Any]:
    folder = jobs.job_dir(settings, job)
    ref = session.scalars(select(ReferenceLib).where(ReferenceLib.study_job_id == job.id)).first()
    draft = folder / DRAFT
    data = jobs.to_dict(job)
    data["reference_id"] = ref.id if ref else None
    data["reference_title"] = ref.title if ref else job.clip_name
    data["references"] = combo_references(settings, job)
    data["breakdown"] = (folder / BREAKDOWN).read_text(encoding="utf-8") if (folder / BREAKDOWN).is_file() else None
    data["draft"] = parse_draft(draft.read_text(encoding="utf-8")) if draft.is_file() else None
    data["saved"] = [style_store.to_dict(v) for v in session.scalars(     # styles saved from this study
        select(StyleVersion).where(StyleVersion.study_job_id == job.id).order_by(StyleVersion.id.desc())).all()]
    return data


def list_studies(session: Session, limit: int = 30) -> list[Job]:
    return list(session.scalars(select(Job).where(Job.kind == "study").order_by(Job.created_at.desc())
                                .limit(limit)).all())


# ---- the draft as reviewable rules ---------------------------------------------------------------------------------

_HEAD = re.compile(r"^---\n(.*?)\n---\n?", re.S)


def parse_draft(text: str) -> dict[str, Any]:
    """Split a style draft into its header and sections of rules. A rule is one bullet (with its continuation lines),
    one table, one fenced block or one paragraph, so each can be kept, dropped or edited on its own."""
    text = text.replace("\r\n", "\n")
    m = _HEAD.match(text)
    head = style_store.header(text) if m else {}
    body = text[m.end():] if m else text
    sections: list[dict[str, Any]] = [{"title": "", "rules": []}]
    lines = body.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("## "):
            sections.append({"title": line[3:].strip(), "rules": []})
            i += 1
            continue
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            block, i = lines[i:j + 1], j + 1
        elif line.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            block, i = lines[i:j], j
        elif re.match(r"^\s*([-*]|\d+\.)\s", line):
            j = i + 1
            while j < len(lines) and lines[j].strip() and lines[j].startswith((" ", "\t")):
                j += 1
            block, i = lines[i:j], j
        else:
            j = i + 1
            while (j < len(lines) and lines[j].strip() and not lines[j].startswith(("## ", "```", "|"))
                   and not re.match(r"^\s*([-*]|\d+\.)\s", lines[j])):
                j += 1
            block, i = lines[i:j], j
        sections[-1]["rules"].append("\n".join(block))
    if not sections[0]["rules"]:
        sections.pop(0)
    return {"header": {k: head.get(k) for k in ("id", "name", "best_for", "avoid_for", "reference", "effects")},
            "sections": sections}


def build_style(header_text: str, sections: list[dict[str, Any]]) -> str:
    """Put a reviewed draft back together: the original header, then each section with the rules that were kept."""
    parts = [header_text.rstrip("\n") + "\n"]
    for sec in sections:
        rules = [str(r).strip("\n") for r in sec.get("rules", []) if str(r).strip()]
        if not rules:
            continue
        title = str(sec.get("title") or "").strip()
        parts.append((f"## {title}\n\n" if title else "") + "\n\n".join(rules) + "\n")
    return "\n".join(parts)


def save_reviewed(session: Session, settings: Settings, study_job_id: str, style_id: str, name: str,
                  sections: list[dict[str, Any]], best_for: str = "", author: str = "",
                  note: str = "") -> StyleVersion:
    """Save the reviewed study as a style. Live at once (ADR-0026): it shows in the style picker for new videos."""
    job = session.get(Job, study_job_id)
    if job is None or (job.kind or "edit") != "study":
        raise KeyError(study_job_id)
    draft = jobs.job_dir(settings, job) / DRAFT
    if not draft.is_file():
        raise TrainError("this study has no draft style yet")
    text = draft.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = _HEAD.match(text)
    if not m:
        raise TrainError("the draft has no YAML header")
    ref = session.scalars(select(ReferenceLib).where(ReferenceLib.study_job_id == job.id)).first()
    combo = combo_references(settings, job)
    header_text = m.group(0)
    values: dict[str, Any] = {"effects": "[open]"}
    if combo:                                      # ADR-0018 §7: every reference it was combined from
        values["reference"] = "[" + ", ".join(r["id"] for r in combo) + "]"
    elif ref is not None:
        values["reference"] = ref.id               # the reference library folder, not the study job
    if best_for.strip():
        values["best_for"] = best_for.strip().replace("\n", " ")
    header_text = style_store.set_header(header_text, **values)
    full = build_style(header_text, sections)
    if not any(str(r).strip() for s in sections for r in s.get("rules", [])):
        raise TrainError("keep at least one rule")
    workspace = workspaces.of(job)                 # ADR-0032: the style joins the study's workspace
    if style_store.exists(session, settings.root, style_id) and not workspaces.style_in(session, style_id, workspace):
        raise TrainError(f"the style {style_id!r} belongs to another workspace; pick another name")
    if not style_store.exists(session, settings.root, style_id):
        workspaces.claim_style(session, style_id, workspace)
    try:
        return style_store.save_version(session, settings.root, style_id, name, full,
                                        reference_id=(",".join(r["id"] for r in combo)[:80] if combo
                                                      else ref.id if ref else None), study_job_id=job.id,
                                        author=author, note=note, origin="train")
    except style_store.StyleError as exc:
        raise TrainError(str(exc)) from exc


def overview(session: Session, settings: Settings, workspace: str | None = None) -> dict[str, Any]:
    studies = list_studies(session)
    if workspace:                                  # ADR-0032: a workspace sees only its own studies
        studies = [j for j in studies if workspaces.of(j) == workspace]
    return {"studies": [{**jobs.to_dict(j), "reference_title": j.clip_name} for j in studies]}
