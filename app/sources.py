"""Long-video lifecycle (ADR-0006): create, claim for the worker, pick clips, find again. Pure DB + folder logic.

A clip in clips_json:
  {id, origin: ai|manual, start, end, duration, score?, strong?, shortlisted?, title, hook?, why?, claims?, text,
   state: suggested|to_cut|queued|failed, job_id?, style?, notes?, error?, warning?}
"suggested" clips can still be edited or dropped. Once a clip has a job it is never cut again (idempotent retries).
"""
from __future__ import annotations

import json
import shutil
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import workspaces
from app.clips.select import COUNT_CHOICES, RANGES, manual_clip
from app.clips.transcript import load_words, sentence_units
from app.config import Settings
from app.db import SOURCE_ACTIVE, Job, Source, SourceStatus, utcnow
from app.drive import DriveFile, safe_name
from app.jobs import JobError, check_model, check_speed, check_style_mode

FINDERS = ("ai", "manual")
SINGLE = "single"   # one 30-60 s clip: download, then one edit job (no transcript, no shortlist)
TRANSCRIPT = "transcript.json"
CLAIMABLE = {SourceStatus.QUEUED: SourceStatus.ANALYZING, SourceStatus.CUT_REQUESTED: SourceStatus.CUTTING}


def check_options(finder: str, target: int, requested: int) -> None:
    if finder not in FINDERS:
        raise JobError(f"unknown finder {finder!r} (ai or manual)")
    if target not in RANGES:
        raise JobError(f"length must be one of {sorted(RANGES)} s")
    if requested != 0 and requested not in COUNT_CHOICES:
        raise JobError(f"count must be one of {list(COUNT_CHOICES)} or 0 for Max")


def source_dir(settings: Settings, source_id: str) -> Path:
    return settings.root / "sources" / source_id


def input_video(settings: Settings, source: Source) -> Path:
    return source_dir(settings, source.id) / "input" / source.file_name


def create(session: Session, settings: Settings, drive_file: DriveFile, finder: str, target: int = 60,
           requested: int = 3, style: str = "auto", notes: str = "", mode: str = "test",
           model: str | None = None, workspace: str | None = None, speed: float | None = None) -> Source:
    """A video from a checked Drive link, in one workspace (ADR-0030). The worker downloads it; nothing is copied."""
    try:
        workspace = workspaces.check(settings.root, workspace)
    except workspaces.WorkspaceError as exc:
        raise JobError(str(exc)) from exc
    if finder == SINGLE:
        check_style_mode(settings.root, style, mode, session)
        model = check_model(settings, model)
        speed = check_speed(speed)
        if drive_file.duration_s and drive_file.duration_s > settings.max_single_clip_seconds:
            raise JobError(f"'{drive_file.name}' is {drive_file.duration_s / 60:.0f} min long. "
                           "Use 'Long video → many shorts' for long videos")
    else:
        check_options(finder, target, requested)
    source_id = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
    source_dir(settings, source_id).mkdir(parents=True)
    info = {"drive": drive_file.to_dict()}
    if finder == SINGLE:
        info["single"] = {"style": style, "notes": notes.strip(), "mode": mode, "model": model, "speed": speed}
    src = Source(id=source_id, file_name=safe_name(drive_file.name), finder=finder, target_seconds=target,
                 requested=requested, status=SourceStatus.QUEUED, stage="Waiting to download from Drive",
                 duration_s=drive_file.duration_s, width=drive_file.width, height=drive_file.height,
                 info_json=json.dumps(info, ensure_ascii=False), workspace=workspace)
    session.add(src)
    session.commit()
    return src


def delete(session: Session, settings: Settings, source_id: str) -> None:
    """Remove a video and its files. Shorts already made keep their own copy. A running download stops itself."""
    src = _get(session, source_id)
    if src.status == SourceStatus.CUTTING:
        raise JobError("clips are being cut right now; delete it when that finishes")
    session.delete(src)
    session.commit()
    shutil.rmtree(source_dir(settings, source_id), ignore_errors=True)


def purge_raw_videos(session: Session, settings: Settings, now: datetime | None = None) -> list[str]:
    """ADR-0009: delete the downloaded Drive video (input/, including a half download) of every idle video
    untouched for RAW_VIDEO_KEEP_HOURS. Transcript, clip list and finished shorts stay. Returns the ids cleaned."""
    if settings.raw_video_keep_hours <= 0:
        return []
    cutoff = (now or utcnow()) - timedelta(hours=settings.raw_video_keep_hours)
    cleaned = []
    for src in session.scalars(select(Source).where(Source.status.not_in(list(SOURCE_ACTIVE)))):
        updated = src.updated_at if src.updated_at.tzinfo else src.updated_at.replace(tzinfo=UTC)  # SQLite drops tz
        folder = source_dir(settings, src.id)
        if updated < cutoff and (folder / "input").exists():
            shutil.rmtree(folder / "input", ignore_errors=True)
            shutil.rmtree(folder / "work", ignore_errors=True)  # audio left by an interrupted transcription
            cleaned.append(src.id)
    return cleaned


def exists(session: Session, source_id: str) -> bool:
    return session.get(Source, source_id) is not None


def claim_next(session: Session) -> Source | None:
    """Atomically move the oldest waiting source to its running status."""
    rows = session.scalars(select(Source).where(Source.status.in_(list(CLAIMABLE))).order_by(Source.updated_at)).all()
    for src in rows:
        res = session.execute(update(Source).where(Source.id == src.id, Source.status == src.status)
                              .values(status=CLAIMABLE[SourceStatus(src.status)], updated_at=utcnow()))
        session.commit()
        if res.rowcount == 1:
            session.refresh(src)
            return src
    return None


def recover_interrupted(session: Session) -> int:
    """Worker restarted: an interrupted analysis fails (Find again reuses the saved transcript); cutting resumes."""
    n = 0
    for src in session.scalars(select(Source).where(Source.status.in_([SourceStatus.ANALYZING, SourceStatus.CUTTING]))):
        if src.status == SourceStatus.ANALYZING:
            src.status, src.error = SourceStatus.FAILED, "the worker stopped during analysis; use Find again"
        else:
            src.status = SourceStatus.CUT_REQUESTED
        n += 1
    session.commit()
    return n


def get_clips(src: Source) -> list[dict[str, Any]]:
    return json.loads(src.clips_json or "[]")


def set_clips(src: Source, clips: list[dict[str, Any]]) -> None:
    src.clips_json = json.dumps(clips, ensure_ascii=False)


def release_jobs(session: Session, job_ids: set[str] | None = None) -> int:
    """Unlink clips from shorts that no longer exist (deleted), so the page stops showing "Starting…" for them.
    An AI clip goes back to the shortlist (it can be made again); a manual clip, which only existed for that short,
    is removed. `job_ids` limits it to those jobs; None checks every clip against the jobs table. Returns the count."""
    alive = None if job_ids is not None else set(session.scalars(select(Job.id)).all())
    changed = 0
    for src in session.scalars(select(Source).where(Source.clips_json.like('%"job_id"%'))).all():
        kept, dirty = [], False
        for c in get_clips(src):
            jid = c.get("job_id")
            gone = jid is not None and (jid in job_ids if job_ids is not None else jid not in alive)
            if not gone:
                kept.append(c)
                continue
            dirty, changed = True, changed + 1
            if c.get("origin") == "manual":
                continue
            c.pop("job_id", None)
            c.update(state="suggested", error=None)
            kept.append(c)
        if dirty:
            set_clips(src, kept)
    if changed:
        session.commit()
    return changed


def words_for(settings: Settings, source_id: str) -> list[dict[str, Any]]:
    path = source_dir(settings, source_id) / TRANSCRIPT
    return load_words(path) if path.is_file() else []


def _get(session: Session, source_id: str) -> Source:
    src = session.get(Source, source_id)
    if src is None:
        raise KeyError(source_id)
    return src


def request_cut(session: Session, settings: Settings, source_id: str, picks: list[dict[str, Any]], style: str,
                notes: str = "", mode: str = "test", model: str | None = None,
                speed: float | None = None) -> Source:
    """She ticked (and maybe edited or added) clips: mark them to cut. The worker cuts and queues one job each."""
    src = _get(session, source_id)
    if src.status != SourceStatus.READY:
        raise JobError(f"this video is {src.status}; wait until the shortlist is ready")
    check_style_mode(settings.root, style, mode, session)
    if not picks:
        raise JobError("tick at least one clip")
    model = check_model(settings, model)      # the default for clips without their own pick
    speed = check_speed(speed)                # likewise for the presenter speed (ADR-0031)
    words = words_for(settings, source_id)
    clips = get_clips(src)
    by_id = {c["id"]: c for c in clips}
    n_manual = sum(1 for c in clips if c.get("origin") == "manual")
    for pick in picks:
        try:
            start, end = float(pick["start"]), float(pick["end"])
        except (KeyError, TypeError, ValueError) as exc:
            raise JobError("each clip needs a start and an end in seconds") from exc
        if src.duration_s and end > src.duration_s + 0.5:
            raise JobError(f"clip end {end:.1f} s is after the end of the video ({src.duration_s:.1f} s)")
        clip = by_id.get(str(pick.get("id") or ""))
        if clip is not None and clip.get("state") not in ("suggested", "failed"):
            raise JobError(f"clip {clip['id']} was already sent for editing")
        changed = clip is None or abs(clip["start"] - start) > 0.05 or abs(clip["end"] - end) > 0.05
        if changed:
            try:
                timed, warning = manual_clip(words, start, end, src.target_seconds)
            except ValueError as exc:
                raise JobError(str(exc)) from exc
            if clip is None:
                n_manual += 1
                clip = {"id": f"m{n_manual:02d}", "origin": "manual", "title": "", "claims": []}
                clips.append(clip)
                by_id[clip["id"]] = clip
            clip.update(timed, warning=warning, edited=clip.get("origin") == "ai")
        title = str(pick.get("title") or "").strip()[:120]
        if title:
            clip["title"] = title
        clip.update(state="to_cut", style=style, mode=mode, notes=notes.strip(),
                    model=check_model(settings, pick.get("model")) or model,   # each short its own model
                    speed=check_speed(pick.get("speed")) if pick.get("speed") is not None else speed)
    clips.sort(key=lambda c: c["start"])
    set_clips(src, clips)
    src.status, src.stage, src.error = SourceStatus.CUT_REQUESTED, "Waiting for the worker to cut", None
    session.commit()
    return src


def refind(session: Session, settings: Settings, source_id: str, finder: str, target: int, requested: int) -> Source:
    """Run the finder again with new options. Reuses the saved transcript; clips already sent are kept."""
    src = _get(session, source_id)
    if src.status in SOURCE_ACTIVE:
        raise JobError(f"this video is {src.status}; wait for it to finish")
    if src.finder == SINGLE:
        raise JobError("this was sent as one clip; there is nothing to find")
    check_options(finder, target, requested)
    set_clips(src, [c for c in get_clips(src) if c.get("state") != "suggested"])
    src.finder, src.target_seconds, src.requested = finder, target, requested
    src.status, src.stage, src.error, src.message = SourceStatus.QUEUED, "Waiting for the worker", None, None
    session.commit()
    return src


def to_dict(src: Source, settings: Settings | None = None, detail: bool = False) -> dict[str, Any]:
    clips = get_clips(src)
    info = json.loads(src.info_json) if src.info_json else {}
    drive = info.get("drive") or {}
    data = {
        "id": src.id, "file_name": src.file_name, "status": src.status, "active": src.status in SOURCE_ACTIVE,
        "finder": src.finder, "target_seconds": src.target_seconds, "requested": src.requested,
        "stage": src.stage, "progress": src.progress, "message": src.message, "error": src.error,
        "duration_s": src.duration_s, "width": src.width, "height": src.height, "size": drive.get("size"),
        "drive_id": drive.get("id"), "workspace": workspaces.of(src),
        "created_at": src.created_at.isoformat(timespec="seconds") if src.created_at else None,
        "clip_count": len(clips), "jobs": sum(1 for c in clips if c.get("job_id")),
        "job_id": next((c["job_id"] for c in clips if c.get("job_id")), None) if src.finder == SINGLE else None,
        "downloaded": settings is not None and input_video(settings, src).is_file(),
    }
    if detail:
        data["clips"] = clips
        data["info"] = info or None
        words = words_for(settings, src.id) if settings else []
        data["transcript"] = [{"s": u["s"], "e": u["e"], "text": u["text"]} for u in sentence_units(words)]
    return data
