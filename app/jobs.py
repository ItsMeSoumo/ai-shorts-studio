"""Job lifecycle: create, claim (one at a time), finish, review. Pure functions over a SQLAlchemy session."""
from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import fixes, style_store, workspaces
from app import speed as presenter_speed
from app.config import Settings
from app.db import ACTIVE, REVIEWABLE, Job, JobStatus, utcnow
from app.worker.run_job import Revision, StyleSnapshot, available_styles, create_job

RESULT_STATUS = {"done": JobStatus.DONE, "needs_human": JobStatus.NEEDS_HUMAN, "failed": JobStatus.FAILED}
LIMIT_RETRY_FALLBACK = timedelta(minutes=30)
SPECIAL_STYLES = ("auto", "open")


class JobError(Exception):
    """A request the job lifecycle refuses (bad style, wrong state)."""


def list_styles(root: Path) -> list[dict[str, Any]]:
    """Style menu for the UI, read from each style file's YAML header."""
    out = []
    from app.styles import style_files
    for path in style_files(root):
        m = re.match(r"^---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
        head = yaml.safe_load(m.group(1)) if m else {}
        out.append({"id": head.get("id", path.stem), "name": head.get("name", path.stem),
                    "status": str(head.get("status", "draft")).split()[0],
                    "best_for": head.get("best_for", ""), "avoid_for": head.get("avoid_for", "")})
    return out


def editor_models(settings: Settings) -> list[str]:
    """The models a short may be made with: EDITOR_MODELS plus the server default (CLAUDE_MODEL)."""
    names = [m.strip() for m in settings.editor_models.split(",") if m.strip()]
    return names if settings.claude_model in names else [settings.claude_model, *names]


def check_model(settings: Settings, model: str | None) -> str | None:
    """A picked model, or None for the server default. Anything outside the list is refused."""
    model = (model or "").strip()
    if not model:
        return None
    if model not in editor_models(settings):
        raise JobError(f"unknown model {model!r}; choose one of {', '.join(editor_models(settings))}")
    return model


def check_speed(speed: float | str | None) -> float | None:
    """A picked presenter speed (ADR-0031), or None for normal speed."""
    try:
        return presenter_speed.check(speed)
    except presenter_speed.SpeedError as exc:
        raise JobError(str(exc)) from exc


def create(session: Session, settings: Settings, clip: Path, style: str, mode: str = "test",
           notes: str = "", renderer: str | None = None, target: str = "30-60 s",
           clip_name: str | None = None, style_version: int | None = None,
           revision: Revision | None = None, parent_id: str | None = None, model: str | None = None,
           workspace: str | None = None, speed: float | str | None = None) -> Job:
    """Queue one edit. The style's live version (or `style_version`) and the workspace's brand go into the job.
    `model` is the editor model for this short only (None = CLAUDE_MODEL); the style never fixes the model."""
    root = settings.root
    model = check_model(settings, model)
    speed = check_speed(speed)
    try:
        workspace = workspaces.check(root, workspace)
    except workspaces.WorkspaceError as exc:
        raise JobError(str(exc)) from exc
    check_style_mode(root, style, mode, session)
    if parent_id is None and not workspaces.style_in(session, style, workspace):   # ADR-0032
        raise JobError(f"the style {style!r} belongs to another workspace")
    try:
        notes = style_store.clean(notes, "Notes")
        snap = style_store.resolve(session, root, style, style_version)
    except style_store.StyleError as exc:
        raise JobError(str(exc)) from exc
    job_id = f"{datetime.now():%Y%m%d-%H%M%S}-{style}-{uuid.uuid4().hex[:6]}"
    create_job(root, job_id, clip, style, mode, notes, renderer or settings.default_renderer, target,
               settings.reference_library,
               snapshot=StyleSnapshot(snap.text, snap.version, workspaces.brand_text(root, workspace)),
               revision=revision)
    presenter_speed.write(root / "jobs" / job_id / "input", speed)   # applied by the worker (ADR-0031)
    job = Job(id=job_id, style=style, mode=mode, clip_name=clip_name or clip.name, notes=notes,
              status=JobStatus.QUEUED, kind="edit", style_version=snap.version_id, parent_id=parent_id,
              model=model, workspace=workspace)
    session.add(job)
    session.commit()
    return job


def check_style_mode(root: Path, style: str, mode: str, session: Session | None = None) -> None:
    known = set(available_styles(root)) | set(SPECIAL_STYLES)
    if session is not None:
        known |= style_store.db_style_ids(session)
    if style not in known:
        raise JobError(f"unknown style {style!r}")
    if mode not in ("test", "production"):
        raise JobError(f"unknown mode {mode!r}")


VIDEO_SUFFIXES = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}


def input_clip(settings: Settings, job: Job) -> Path | None:
    """The clip a job was made from (the one video in input/)."""
    folder = job_dir(settings, job) / "input"
    vids = sorted(p for p in folder.glob("*") if p.is_file() and p.suffix.lower() in VIDEO_SUFFIXES)
    return vids[0] if vids else None


def revise(session: Session, settings: Settings, job_id: str, note: str, model: str | None = None) -> Job:
    """ADR-0018 §5: a new job on the same clip with marketing's note and the earlier attempt's notes.

    The style is the style's live version, so edits made since apply. A finished, unreviewed earlier job is marked
    rejected with the same note."""
    old = session.get(Job, job_id)
    if old is None:
        raise KeyError(job_id)
    if old.status in ACTIVE:
        raise JobError("this video is still being made; wait until it finishes")
    if (old.kind or "edit") not in ("edit", "fix"):
        raise JobError("only videos can be revised")
    try:
        note = style_store.clean(note, "Revise note")
    except style_store.StyleError as exc:
        raise JobError(str(exc)) from exc
    if not note:
        raise JobError("say what to change")
    clip = input_clip(settings, old)
    if clip is None:
        raise JobError("the clip of this video is no longer on the server")
    notes = "" if old.kind == "fix" else old.notes       # a fix's notes were about the earlier video
    new = create(session, settings, clip, old.style, old.mode, notes, clip_name=old.clip_name,
                 revision=Revision(job_dir(settings, old), note), parent_id=old.id,
                 model=model or old.model,       # the earlier video's model unless a new one is picked
                 workspace=workspaces.of(old))
    if old.status in REVIEWABLE:
        old.status = JobStatus.REJECTED
        old.review_note = note
        old.reviewed_at = utcnow()
        session.commit()
    return new


FIXABLE = REVIEWABLE | {JobStatus.APPROVED, JobStatus.REJECTED}


def fix(session: Session, settings: Settings, job_id: str, raw_notes: Any, model: str | None = None) -> Job:
    """ADR-0022: a targeted fix of a finished short. Notes are pinned to moments of its video; the new job starts
    from a copy of its project. A finished, unreviewed earlier job is marked rejected (the fix replaces it)."""
    old = session.get(Job, job_id)
    if old is None:
        raise KeyError(job_id)
    if (old.kind or "edit") not in ("edit", "fix"):
        raise JobError("only videos can be fixed")
    if old.status not in FIXABLE:
        raise JobError(f"job is {old.status}; only a finished video can be fixed")
    model = check_model(settings, model or old.model)
    folder = job_dir(settings, old)
    video = folder / "out" / "short_v1.mp4"
    if not video.is_file():
        raise JobError("this job has no video to fix; make a new version instead")
    try:
        notes = fixes.clean_notes(raw_notes, fixes.duration(video))
        for n in notes:
            n["text"] = style_store.clean(n["text"], "Fix note")
    except (fixes.FixError, style_store.StyleError) as exc:
        raise JobError(str(exc)) from exc
    job_id_new = f"{datetime.now():%Y%m%d-%H%M%S}-{old.style}-fix-{uuid.uuid4().hex[:6]}"
    from app.worker.run_job import brief_renderer, create_fix
    renderer = brief_renderer(folder) or settings.default_renderer
    create_fix(settings.root, job_id_new, folder, notes, old.style, old.mode, renderer)
    summary = "; ".join(f"{n['at']:.1f} s: {n['text']}" for n in notes)
    new = Job(id=job_id_new, style=old.style, mode=old.mode, clip_name=old.clip_name,
              notes=f"Fix of {old.id}: {summary}"[:4000], status=JobStatus.QUEUED, kind="fix",
              style_version=old.style_version, parent_id=old.id, model=model, workspace=workspaces.of(old))
    session.add(new)
    if old.status in REVIEWABLE:
        old.status = JobStatus.REJECTED
        old.review_note = f"Fix requested: {summary}"[:4000]
        old.reviewed_at = utcnow()
    session.commit()
    return new


def job_dir(settings: Settings, job: Job) -> Path:
    return settings.root / "jobs" / job.id


def delete(session: Session, settings: Settings, job_id: str) -> None:
    """Remove a short and its folder. A job still running or queued must be stopped first, so a worker never writes
    into a folder that is gone. Shorts made from it (fixes, revisions) keep their own folders."""
    job = session.get(Job, job_id)
    if job is None:
        raise KeyError(job_id)
    if job.status in ACTIVE:
        raise JobError("this short is still being made; press Stop first, then delete it")
    folder = job_dir(settings, job)
    session.delete(job)
    session.commit()
    shutil.rmtree(folder, ignore_errors=True)


def claim_next(session: Session, now: datetime | None = None) -> Job | None:
    """Atomically move the oldest runnable job to RUNNING. Returns None when nothing is ready."""
    now = now or utcnow()
    candidates = session.scalars(
        select(Job).where(Job.status.in_([JobStatus.QUEUED, JobStatus.WAITING_LIMIT]))
        .order_by(Job.created_at)
    ).all()
    for job in candidates:
        nb = job.not_before
        if nb is not None and _aware(nb) > now:
            continue
        res = session.execute(update(Job).where(Job.id == job.id, Job.status == job.status)
                              .values(status=JobStatus.RUNNING, started_at=now, attempts=Job.attempts + 1))
        session.commit()
        if res.rowcount == 1:
            session.refresh(job)
            return job
    return None


def finish(session: Session, settings: Settings, job: Job, summary: dict[str, Any]) -> Job:
    """Record a finished run: RESULT.json decides the status; a usage limit means retry after the reset."""
    folder = job_dir(settings, job)
    result_file = folder / "RESULT.json"
    result: dict[str, Any] | None = None
    if result_file.is_file():
        try:
            result = json.loads(result_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            summary = {**summary, "error": summary.get("error") or f"RESULT.json unreadable: {exc}"}

    job.summary_json = json.dumps(summary, ensure_ascii=False)
    job.finished_at = utcnow()
    limit = summary.get("rate_limits_last") or {}

    if result is not None:
        job.result_json = json.dumps(result, ensure_ascii=False)
        job.status = RESULT_STATUS.get(str(result.get("status")), JobStatus.FAILED)
        score = result.get("qa_score")
        job.qa_score = float(score) if isinstance(score, (int, float)) else None
        job.error = None if job.status != JobStatus.FAILED else "; ".join(map(str, result.get("problems", []))) or None
        gate = gate_problem(summary)
        if gate and job.status == JobStatus.DONE:
            job.status = JobStatus.NEEDS_HUMAN   # a video that skipped the check gate is not trusted as done
            job.error = gate
        guard = summary.get("fix_guard")
        if isinstance(guard, dict) and not guard.get("ok") and job.status == JobStatus.DONE:
            job.status = JobStatus.NEEDS_HUMAN   # ADR-0022: the fix touched more than the notes
            job.error = f"Check before approving: {guard.get('reason') or 'the frame check failed'}"
    elif summary.get("stopped"):
        job.status = JobStatus.STOPPED
        job.error = STOPPED_BY_USER
    elif limit.get("status") == "rejected" and job.attempts < settings.max_job_attempts:
        job.status = JobStatus.WAITING_LIMIT
        resets = limit.get("resets_at")
        job.not_before = (datetime.fromtimestamp(resets, UTC) if isinstance(resets, (int, float))
                          else utcnow() + LIMIT_RETRY_FALLBACK)
        job.error = f"Claude usage limit ({limit.get('type')}); retry after {job.not_before.isoformat()}"
    else:
        job.status = JobStatus.FAILED
        budget = "budget" in str(summary.get("result_subtype") or "")
        cap = (f"REBUILD_BUDGET_USD={settings.rebuild_budget_usd}" if job.kind == "rebuild"
               else f"MAX_JOB_BUDGET_USD={settings.max_job_budget_usd}")
        job.error = summary.get("error") or (
            f"stopped at the cost cap ({cap})" if budget
            else "the editor ended without writing RESULT.json")
    session.commit()
    return job


def gate_problem(summary: dict[str, Any]) -> str | None:
    """Why a HyperFrames job cannot count as done (ADR-0002), or None. Other renderers have no gate."""
    if summary.get("renderer") != "hyperframes":
        return None
    gate = summary.get("hyperframes_gate") or {}
    if gate.get("locked"):
        return "HyperFrames check kept failing; the gate locked before render"
    if not gate.get("rendered_via_gate"):
        return "the video was not rendered through the HyperFrames gate (check -> snapshot -> render)"
    return None


STOPPED_BY_USER = "Stopped by you"


def request_stop(session: Session, job_id: str) -> Job:
    """Stop button (ADR-0021). A job that has not started stops at once; a running one is marked, and the worker
    stops it at its next check (Fargate: StopTask within one poll; local: the run is cancelled)."""
    job = session.get(Job, job_id)
    if job is None:
        raise KeyError(job_id)
    if job.status not in ACTIVE:
        raise JobError(f"job is {job.status}; only a queued or running job can be stopped")
    now = utcnow()
    if job.status == JobStatus.RUNNING:
        job.stop_requested_at = job.stop_requested_at or now
    else:
        job.status = JobStatus.STOPPED
        job.stop_requested_at = now
        job.finished_at = now
        job.error = f"{STOPPED_BY_USER} before it started"
    session.commit()
    return job


def stop_requested(session: Session, job_id: str) -> bool:
    job = session.get(Job, job_id)
    return job is not None and job.stop_requested_at is not None


def recover_interrupted(session: Session) -> int:
    """Jobs left RUNNING by a crashed worker are marked failed (their folders may be half-written)."""
    jobs = session.scalars(select(Job).where(Job.status == JobStatus.RUNNING)).all()
    for job in jobs:
        job.status = JobStatus.FAILED
        job.error = "worker stopped while this job was running"
        job.finished_at = utcnow()
    session.commit()
    return len(jobs)


def review(session: Session, job_id: str, decision: str, note: str = "") -> Job:
    job = session.get(Job, job_id)
    if job is None:
        raise KeyError(job_id)
    if job.status not in REVIEWABLE:
        raise JobError(f"job is {job.status}; only finished jobs can be reviewed")
    if decision not in ("approve", "reject"):
        raise JobError("decision must be approve or reject")
    if decision == "reject" and not note.strip():
        raise JobError("say what to change when rejecting")
    job.status = JobStatus.APPROVED if decision == "approve" else JobStatus.REJECTED
    job.review_note = note.strip() or None
    job.reviewed_at = utcnow()
    session.commit()
    return job


def to_dict(job: Job) -> dict[str, Any]:
    return {
        "id": job.id, "style": job.style, "mode": job.mode, "clip_name": job.clip_name, "notes": job.notes,
        "status": job.status, "active": job.status in ACTIVE, "attempts": job.attempts,
        "created_at": _iso(job.created_at), "started_at": _iso(job.started_at),
        "finished_at": _iso(job.finished_at), "not_before": _iso(job.not_before),
        "qa_score": job.qa_score, "error": job.error, "review_note": job.review_note,
        "reviewed_at": _iso(job.reviewed_at), "kind": job.kind or "edit", "style_version": job.style_version,
        "parent_id": job.parent_id, "model": job.model, "workspace": workspaces.of(job),
        "stop_requested": job.stop_requested_at is not None and job.status in ACTIVE,
        "result": json.loads(job.result_json) if job.result_json else None,
        "summary": json.loads(job.summary_json) if job.summary_json else None,
    }


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)  # SQLite returns naive datetimes


def _iso(dt: datetime | None) -> str | None:
    return _aware(dt).isoformat(timespec="seconds") if dt else None
