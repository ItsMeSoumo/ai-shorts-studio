"""References marketing adds in the app (ADR-0018 §3): a Drive link in, a private study copy in the library.

References are study material only (ADR-0008): never reused in an edit, never published. The worker's long-video lane
downloads them (`fetch`); with WORKER_TARGET=ecs they are also uploaded to S3 `references/<id>/`, which every
Fargate task syncs (app/worker/task.py).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import ReferenceLib, StyleVersion, utcnow
from app.drive import DriveFile, GoogleDrive, make_drive
from app.style_store import StyleError, clean, deleted_ids, header
from app.youtube import YouTube, YouTubeError, YouTubeInfo

VIDEO = "ref.mp4"
COVER = "cover.jpg"
SERVABLE = {".mp4", ".jpg", ".jpeg", ".png", ".webp"}
# MOTION.md: the frame-by-frame study (OpenMotion method); BREAKDOWN.md: the analyst's summary of a study
TEXT_FILES = ("MOTION.md", "BREAKDOWN.md")
MAX_REFERENCE_SECONDS = 15 * 60


class RefError(Exception):
    """A request about references that is refused (bad input, wrong state)."""


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:40].strip("-") or "ref"


def folder(settings: Settings, ref_id: str) -> Path:
    return settings.reference_library / ref_id


def create(session: Session, settings: Settings, drive_file: DriveFile, title: str, notes: str = "",
           author: str = "", url: str = "", workspace: str | None = None) -> ReferenceLib:
    try:
        title = clean(title, "Title", 160) or Path(drive_file.name).stem
        notes = clean(notes, "Notes")
        author = clean(author, "Name", 80)
    except StyleError as exc:
        raise RefError(str(exc)) from exc
    if drive_file.duration_s and drive_file.duration_s > MAX_REFERENCE_SECONDS:
        raise RefError(f"'{drive_file.name}' is {drive_file.duration_s / 60:.0f} min long; a reference should "
                              f"be a short, under {MAX_REFERENCE_SECONDS // 60} min")
    ref_id = f"app-{slug(title)}-{uuid.uuid4().hex[:6]}"
    ref = ReferenceLib(id=ref_id, title=title, notes=notes, author=author, url=url.strip(),
                       drive_json=json.dumps(drive_file.to_dict()), status="queued",
                       duration_s=drive_file.duration_s, workspace=workspace)
    session.add(ref)
    session.commit()
    return ref


def create_from_youtube(session: Session, settings: Settings, info: YouTubeInfo, title: str = "",
                        notes: str = "", workspace: str | None = None) -> ReferenceLib:
    """ADR-0018 §9: a YouTube link; the worker downloads it like a Drive file."""
    try:
        title = clean(title, "Title", 160) or info.title[:160] or "YouTube reference"
        notes = clean(notes, "Notes")
    except StyleError as exc:
        raise RefError(str(exc)) from exc
    if info.duration_s and info.duration_s > MAX_REFERENCE_SECONDS:
        raise RefError(f"this video is {info.duration_s / 60:.0f} min long; a reference should be a short, "
                       f"under {MAX_REFERENCE_SECONDS // 60} min")
    ref_id = f"app-{slug(title)}-{uuid.uuid4().hex[:6]}"
    ref = ReferenceLib(id=ref_id, title=title, notes=notes, author="", url=info.url,
                       drive_json=json.dumps({"youtube": info.url, "name": info.title or None}), status="queued",
                       duration_s=info.duration_s, workspace=workspace)
    session.add(ref)
    session.commit()
    return ref


def claim_next(session: Session) -> ReferenceLib | None:
    for ref in session.scalars(select(ReferenceLib).where(ReferenceLib.status == "queued",
                                                          ReferenceLib.deleted_at.is_(None))   # not in the trash
                               .order_by(ReferenceLib.created_at)).all():
        res = session.execute(update(ReferenceLib).where(ReferenceLib.id == ref.id, ReferenceLib.status == "queued")
                              .values(status="downloading", updated_at=utcnow()))
        session.commit()
        if res.rowcount == 1:
            session.refresh(ref)
            return ref
    return None


def recover_interrupted(session: Session) -> int:
    rows = session.scalars(select(ReferenceLib).where(ReferenceLib.status == "downloading")).all()
    for ref in rows:
        ref.status = "queued"       # downloads restart from the beginning; nothing half-written is used
    session.commit()
    return len(rows)


def write_source_yaml(settings: Settings, ref: ReferenceLib) -> None:
    out = folder(settings, ref.id)
    out.mkdir(parents=True, exist_ok=True)
    data = {"title": ref.title, "creator": None, "url": ref.url or None, "added": ref.created_at.date().isoformat(),
            "use": "study only (ADR-0008): never reused in an edit", "notes": ref.notes or None,
            "added_by": ref.author or None, "added_in": "app (ADR-0018)"}
    (out / "source.yaml").write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def make_cover(video: Path, cover: Path) -> bool:
    """One still near the start, for the list. A missing cover is not an error."""
    if shutil.which("ffmpeg") is None:
        return False
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", str(video), "-frames:v", "1",
                        "-vf", "scale=640:-2", str(cover)], check=True, capture_output=True, timeout=120)
    except (subprocess.SubprocessError, OSError):
        return False
    return cover.is_file()


def upload(settings: Settings, ref_id: str, s3: Any = None) -> list[str]:
    """With WORKER_TARGET=ecs, put the reference where Fargate tasks sync it from."""
    if settings.worker_target != "ecs" or not settings.jobs_bucket:
        return []
    from app.worker import s3sync
    if s3 is None:
        import boto3
        s3 = boto3.client("s3", region_name=settings.aws_region)
    return s3sync.upload_dir(s3, settings.jobs_bucket, folder(settings, ref_id), f"references/{ref_id}")


def fetch(settings: Settings, sessions, ref_id: str, drive: GoogleDrive | None = None, s3: Any = None,
          youtube: Any = None) -> None:
    """Worker step: download, cover, source.yaml, S3. Records its own errors on the row."""
    with sessions() as s:
        ref = s.get(ReferenceLib, ref_id)
        if ref is None:
            return
        info = json.loads(ref.drive_json)
    out = folder(settings, ref_id)
    try:
        out.mkdir(parents=True, exist_ok=True)
        if info.get("youtube"):
            (youtube or YouTube()).download(info["youtube"], out / VIDEO)
        else:
            drive = drive or make_drive(settings)
            if drive is None:
                raise RefError("Drive import is not set up (GOOGLE_SERVICE_ACCOUNT_FILE)")
            partial = out / (VIDEO + ".part")
            drive.download(DriveFile(**info), partial)
            partial.replace(out / VIDEO)
        make_cover(out / VIDEO, out / COVER)
        with sessions() as s:
            ref = s.get(ReferenceLib, ref_id)
            write_source_yaml(settings, ref)
        upload(settings, ref_id, s3)
        status, error = "ready", None
    except YouTubeError as exc:  # already one clear line
        status, error = "failed", str(exc)
    except Exception as exc:  # recorded for the person; the worker keeps going
        status, error = "failed", f"{type(exc).__name__}: {exc}"
    with sessions() as s:
        ref = s.get(ReferenceLib, ref_id)
        if ref is not None:
            ref.status, ref.error, ref.updated_at = status, error, utcnow()
            s.commit()


def edit(session: Session, ref: ReferenceLib, title: str | None = None, notes: str | None = None) -> ReferenceLib:
    """Marketing renames a reference or rewrites what it likes about it (used by the next study)."""
    try:
        if title is not None:
            ref.title = clean(title, "Title", 160) or ref.title
        if notes is not None:
            ref.notes = clean(notes, "Notes")
    except StyleError as exc:
        raise RefError(str(exc)) from exc
    session.commit()
    return ref


def used_by(session: Session, ref_id: str, settings: Settings | None = None) -> list[str]:
    """Styles that use this reference now (ADR-0023): the live version's `reference:` list. Older texts do not
    count. Deleted styles do not count. With settings, git styles count too while no database version replaces them."""
    from app.styles import _split, reference_ids, style_files
    found: set[str] = set()
    live = {v.style_id: v.text for v in session.scalars(select(StyleVersion).where(StyleVersion.active.is_(True)))}
    for sid, text in live.items():
        if ref_id in reference_ids(header(text)):
            found.add(sid)
    if settings is not None:
        for path in style_files(settings.root):
            head, _ = _split(path.read_text(encoding="utf-8"))
            sid = str(head.get("id", path.stem))
            if sid not in live and ref_id in reference_ids(head):
                found.add(sid)
    return sorted(found - deleted_ids(session))


TRASH = ".trash"
TRASH_DAYS = 30


def trash_folder(settings: Settings, ref_id: str) -> Path:
    return settings.reference_library / TRASH / ref_id


def delete(session: Session, settings: Settings, ref_id: str) -> None:
    """Move a reference to the trash (ADR-0023): hidden everywhere, restorable for TRASH_DAYS, then purged."""
    ref = session.get(ReferenceLib, ref_id)
    if ref is None or ref.deleted_at is not None:
        raise KeyError(ref_id)
    if ref.status == "downloading":
        raise RefError("this reference is still downloading")
    styles = used_by(session, ref_id, settings)
    if styles:
        raise RefError(f"style {', '.join(styles)} uses this reference; remove it from that style first")
    src, dst = folder(settings, ref_id), trash_folder(settings, ref_id)
    if src.is_dir():
        shutil.rmtree(dst, ignore_errors=True)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
    ref.deleted_at = utcnow()
    session.commit()


def restore(session: Session, settings: Settings, ref_id: str) -> ReferenceLib:
    ref = session.get(ReferenceLib, ref_id)
    if ref is None or ref.deleted_at is None:
        raise KeyError(ref_id)
    src, dst = trash_folder(settings, ref_id), folder(settings, ref_id)
    if src.is_dir() and not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
    ref.deleted_at = None
    session.commit()
    return ref


def purge_trash(session: Session, settings: Settings, now: datetime | None = None, s3: Any = None) -> list[str]:
    """Delete for good every reference in the trash for TRASH_DAYS: files, the S3 copy (on ECS) and the row."""
    cutoff = (now or utcnow()) - timedelta(days=TRASH_DAYS)
    gone = []
    for ref in session.scalars(select(ReferenceLib).where(ReferenceLib.deleted_at.is_not(None))).all():
        at = ref.deleted_at if ref.deleted_at.tzinfo else ref.deleted_at.replace(tzinfo=UTC)  # SQLite drops tz
        if at >= cutoff:
            continue
        shutil.rmtree(trash_folder(settings, ref.id), ignore_errors=True)
        if settings.worker_target == "ecs" and settings.jobs_bucket:
            from app.worker import s3sync
            if s3 is None:
                import boto3
                s3 = boto3.client("s3", region_name=settings.aws_region)
            for key in s3sync.remote_objects(s3, settings.jobs_bucket, f"references/{ref.id}"):
                s3sync.delete_key(s3, settings.jobs_bucket, key)
        session.delete(ref)
        gone.append(ref.id)
    session.commit()
    return gone


def media(settings: Settings, ref_id: str) -> list[str]:
    d = folder(settings, ref_id)
    if not d.is_dir():
        return []
    names = [p.name for p in d.iterdir() if p.is_file() and p.suffix.lower() in SERVABLE]
    return sorted(names, key=lambda n: (n != COVER, n != VIDEO, n))


def file_path(settings: Settings, ref_id: str, name: str) -> Path | None:
    if "/" in name or "\\" in name or Path(name).suffix.lower() not in SERVABLE:
        return None
    base = folder(settings, ref_id).resolve()
    path = (base / name).resolve()
    return path if path.parent == base and path.is_file() else None


def to_dict(session: Session, settings: Settings, ref: ReferenceLib, detail: bool = False) -> dict[str, Any]:
    from app.jobs import _iso
    files = media(settings, ref.id)
    out = {"id": ref.id, "title": ref.title, "notes": ref.notes, "url": ref.url or None,
           "status": ref.status, "error": ref.error, "duration_s": ref.duration_s,
           "file_name": json.loads(ref.drive_json).get("name"), "study_job_id": ref.study_job_id,
           "created_at": _iso(ref.created_at), "cover": COVER if COVER in files else None,
           "video": VIDEO if VIDEO in files else None, "used_by": used_by(session, ref.id, settings),
           "deleted_at": _iso(ref.deleted_at) if ref.deleted_at else None}
    if detail:
        out["images"] = [n for n in files if n not in (VIDEO, COVER) and not n.endswith(".mp4")]
        texts = {}
        for name in TEXT_FILES:
            p = folder(settings, ref.id) / name
            if p.is_file():
                texts[name] = p.read_text(encoding="utf-8", errors="replace")
        out["texts"] = texts
    return out
