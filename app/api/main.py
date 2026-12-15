"""FastAPI app. Run locally:  uvicorn --factory app.api.main:create_app --host 127.0.0.1 --port 8000

No login yet: bind to 127.0.0.1 only. Authentication and HTTPS come with the AWS deploy (M5).
"""
# No `from __future__ import annotations` here: FastAPI must resolve the local `DB` dependency alias at runtime.
import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, sessionmaker

from app import jobs, rebuild, references, sources, style_refs, style_store, train, workspaces
from app import speed as presenter_speed
from app import styles as style_lib
from app.api.progress import progress_item
from app.config import Settings
from app.db import ACTIVE, Job, ReferenceLib, Source, init_db, make_engine
from app.drive import DriveError, GoogleDrive, check_video, make_drive, parse_link
from app.worker import limits
from app.youtube import YouTube, YouTubeError, is_youtube

SERVABLE_DIRS = ("out", "qa")
TEXT_FILES = ("qa/VERIFY.md", "EDIT_LOG.md", "out/post_copy_draft.md")
SNAPSHOT_DIR = "qa/snapshots"   # written by tools/hf_gate.py snapshot (ADR-0002)
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}
MAX_SNAPSHOTS = 60


class ReviewIn(BaseModel):
    decision: str
    note: str = ""


class FixNoteIn(BaseModel):
    at: float
    text: str


class FixIn(BaseModel):
    notes: list[FixNoteIn]
    model: str | None = None   # None = the earlier video's model


class ReviseIn(BaseModel):
    note: str
    model: str | None = None   # None = the earlier video's model


class ReferenceIn(BaseModel):
    link: str                  # Google Drive file link (ADR-0007) or a YouTube video link (ADR-0018 §9)
    title: str = ""
    notes: str = ""            # what you like about it
    url: str = ""              # where it was found (shown only)
    workspace: str | None = None   # ADR-0032; None = the default workspace


class ReferenceEdit(BaseModel):
    title: str | None = None
    notes: str | None = None


class StyleEditIn(BaseModel):
    text: str
    note: str = ""


class StyleRefIn(BaseModel):
    id: str
    take: str = ""             # what to take from this reference
    avoid: str = ""            # what not to take from it


class StyleRefsIn(BaseModel):
    """The whole reference list of a style, in order (ADR-0023). Leaving one out removes it."""
    references: list[StyleRefIn]
    note: str = ""


class StyleSoundIn(BaseModel):
    music: list[str] = []      # moods (tools/music.py MOODS); empty = no music
    sfx: bool = False


class StyleSummaryIn(BaseModel):
    """The style's body: the summary of what it learned from its references. The header is kept."""
    summary: str
    note: str = ""


class NewStyleIn(BaseModel):
    style_id: str
    name: str = ""
    best_for: str = ""
    workspace: str | None = None   # ADR-0032; None = the default workspace


class ComboItem(BaseModel):
    reference_id: str
    notes: str = ""            # what to take from this reference; empty = its main style


class StudyIn(BaseModel):
    reference_id: str = ""
    references: list[ComboItem] = []     # ADR-0018 §7: two or more = one combination study
    title: str = ""
    notes: str = ""


class SectionIn(BaseModel):
    title: str = ""
    rules: list[str] = []


class StudyStyleIn(BaseModel):
    style_id: str
    name: str
    sections: list[SectionIn]
    best_for: str = ""
    note: str = ""


class PickIn(BaseModel):
    id: str | None = None     # an existing clip; omit for a new manual clip
    start: float
    end: float
    title: str = ""
    model: str | None = None  # this short's editor model; None = MakeIn.model
    speed: float | None = None  # this short's presenter speed (ADR-0031); None = MakeIn.speed


class MakeIn(BaseModel):
    clips: list[PickIn]
    style: str = "auto"
    notes: str = ""
    model: str | None = None  # default for the ticked clips; None = CLAUDE_MODEL
    speed: float | None = None  # default presenter speed for the ticked clips; None = normal (ADR-0031)


class DriveLinkIn(BaseModel):
    link: str


class SourceIn(BaseModel):
    link: str                  # Google Drive file link
    finder: str = "ai"         # ai | manual (long video) | single (one 30-60 s clip)
    target_seconds: int = 60
    requested: int = 3         # 0 = Max
    style: str = "auto"        # single only; long videos pick the style at "Make shorts"
    notes: str = ""
    model: str | None = None   # single only; long videos pick it per clip at "Make shorts"
    workspace: str | None = None   # ADR-0030; None = the default workspace
    speed: float | None = None     # single only: presenter speed (ADR-0031)


class RefindIn(BaseModel):
    finder: str = "ai"
    target_seconds: int = 60
    requested: int = 3


def snapshot_files(folder: Path) -> list[str]:
    """HyperFrames snapshot images for the reviewer: contact sheets first, then single frames."""
    shots = [p for p in (folder / SNAPSHOT_DIR).glob("*") if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES]
    shots.sort(key=lambda p: (not p.name.startswith("contact-sheet"), p.name))
    return [p.relative_to(folder).as_posix() for p in shots[:MAX_SNAPSHOTS]]


def create_app(settings: Settings | None = None, drive: GoogleDrive | None = None, youtube=None) -> FastAPI:
    """`drive` and `youtube` are injected by tests; the app builds the real Drive client from
    GOOGLE_SERVICE_ACCOUNT_FILE on first use."""
    settings = settings or Settings()
    sessions: sessionmaker = init_db(make_engine(settings.db_url))
    drive_box: dict = {}
    app = FastAPI(title="Shorts Studio", version="0.2.0")
    if settings.basic_auth_hash:
        from app.auth import PasswordLogin
        app.add_middleware(PasswordLogin, user=settings.basic_auth_user, stored_hash=settings.basic_auth_hash)

    def db() -> Session:
        with sessions() as s:
            yield s

    DB = Annotated[Session, Depends(db)]

    def get_job(s: Session, job_id: str) -> Job:
        job = s.get(Job, job_id)
        if job is None:
            raise HTTPException(404, "job not found")
        return job

    def in_workspace(model, workspace: str):
        """Rows of one workspace; rows from before workspaces (NULL) belong to the default one."""
        wid = workspace.strip().lower()
        col = model.workspace
        return or_(col == wid, col.is_(None)) if wid == workspaces.DEFAULT else col == wid

    @app.get("/api/workspaces")
    def list_workspaces() -> list[dict]:
        return workspaces.all_workspaces(settings.root)

    @app.get("/healthz")
    def healthz() -> dict:
        return {"ok": True}

    @app.get("/api/styles")
    def styles(s: DB, workspace: str | None = None) -> list[dict]:
        rows = style_lib.list_styles(settings, s)
        if workspace:                                     # ADR-0032: a workspace sees only its own styles
            rows = [r for r in rows if workspaces.style_in(s, r["id"], workspace)]
        return rows

    @app.get("/api/styles/{style_id}")
    def style(s: DB, style_id: str) -> dict:
        detail = style_lib.style_detail(settings, style_id, s)
        if detail is None:
            raise HTTPException(404, "style not found")
        return detail

    @app.get("/api/styles/{style_id}/reference/{name}")
    def style_reference_file(s: DB, style_id: str, name: str) -> FileResponse:
        path = style_lib.reference_file(settings, style_id, name, s)
        if path is None:
            raise HTTPException(404, "reference file not found")
        return FileResponse(path)  # Range requests work, so the reference video can seek

    # Style edits (ADR-0026): every save is live at once; no drafts, versions list or house instructions
    def style_error(exc: Exception) -> HTTPException:
        if isinstance(exc, KeyError):
            return HTTPException(404, "style not found")
        return HTTPException(409, str(exc))

    @app.get("/api/styles/{style_id}/text")
    def style_text(s: DB, style_id: str) -> dict:
        try:
            r = style_store.resolve(s, settings.root, style_id)
        except style_store.StyleError as exc:
            raise HTTPException(404, str(exc)) from exc
        return {"style_id": r.style_id, "version": r.version, "text": r.text}

    @app.put("/api/styles/{style_id}/text")
    def edit_style(s: DB, style_id: str, body: StyleEditIn) -> dict:
        try:
            return style_store.to_dict(style_store.save_edit(s, settings.root, style_id, body.text, "",
                                                             body.note))
        except style_store.StyleError as exc:
            raise style_error(exc) from exc

    @app.put("/api/styles/{style_id}/references")
    def set_style_references(s: DB, style_id: str, body: StyleRefsIn) -> dict:
        try:
            v = style_refs.set_references(s, settings, style_id, [r.model_dump() for r in body.references],
                                          body.note)
        except (KeyError, style_store.StyleError) as exc:
            raise style_error(exc) from exc
        return style_store.to_dict(v, text=True)

    @app.get("/api/music")
    def music_library() -> list[dict]:
        """The licensed music library (library/music.json): what the editor can pick from, by mood."""
        path = settings.root / "library" / "music.json"
        rows = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
        keep = ("id", "title", "artist", "mood", "provider", "source_url", "duration_s")
        return [{k: r.get(k) for k in keep} for r in rows if isinstance(r, dict)]

    @app.put("/api/styles/{style_id}/sound")
    def set_style_sound(s: DB, style_id: str, body: StyleSoundIn) -> dict:
        """ADR-0028: music moods ([] = no music) and SFX on or off; saved live."""
        try:
            v = style_refs.set_sound(s, settings, style_id, body.music, body.sfx)
        except (KeyError, style_store.StyleError) as exc:
            raise style_error(exc) from exc
        return style_store.to_dict(v)

    @app.put("/api/styles/{style_id}/summary")
    def set_style_summary(s: DB, style_id: str, body: StyleSummaryIn) -> dict:
        try:
            v = style_refs.set_summary(s, settings, style_id, body.summary, body.note)
        except (KeyError, style_store.StyleError) as exc:
            raise style_error(exc) from exc
        return style_store.to_dict(v, text=True)

    @app.post("/api/styles/{style_id}/rebuild", status_code=201)
    def rebuild_summary(s: DB, style_id: str) -> dict:
        """ADR-0023 §6: rewrite the summary from the references' saved studies; saved live. Uses Claude."""
        try:
            rebuild.start(s, settings, style_id)
        except (KeyError, style_store.StyleError, rebuild.RebuildError) as exc:
            raise style_error(exc) from exc
        return rebuild.latest(s, settings, style_id) or {}

    @app.get("/api/styles/{style_id}/rebuild")
    def rebuild_status(s: DB, style_id: str) -> dict:
        return rebuild.latest(s, settings, style_id) or {"job": None}

    @app.get("/api/models")
    def editor_models() -> dict:
        """The editor models a short may be made with (picked per short, never per style), and the default."""
        return {"default": settings.claude_model, "models": jobs.editor_models(settings)}

    @app.get("/api/limits")
    def usage_limits() -> dict:
        """Whether the worker is holding new jobs back for the Claude usage window, and until when (limits.py)."""
        return limits.status(settings)

    @app.get("/api/style-rules/fixed")
    def style_fixed_rules() -> dict:
        return {"text": style_refs.fixed_rules(settings)}

    @app.post("/api/styles", status_code=201)
    def create_style(s: DB, body: NewStyleIn) -> dict:
        ws = checked_workspace(body.workspace)            # ADR-0032: a new style joins the chosen workspace
        try:
            if not style_store.exists(s, settings.root, body.style_id):
                workspaces.claim_style(s, body.style_id, ws)
            return style_store.to_dict(style_store.new_style(s, settings.root, body.style_id, body.name,
                                                             body.best_for))
        except style_store.StyleError as exc:
            raise style_error(exc) from exc

    @app.delete("/api/styles/{style_id}", status_code=204)
    def delete_style(s: DB, style_id: str) -> None:
        try:
            style_store.delete_style(s, settings.root, style_id)
        except KeyError as exc:
            raise HTTPException(404, "style not found") from exc
        except style_store.StyleError as exc:
            raise HTTPException(409, str(exc)) from exc


    @app.get("/api/jobs")
    def list_jobs(s: DB, limit: int = 50, workspace: str | None = None) -> list[dict]:
        edits = or_(Job.kind.is_(None), Job.kind == "edit")      # studies are listed on the Train page
        q = select(Job).where(edits)
        if workspace:                                             # ADR-0030: a workspace sees only its own shorts
            q = q.where(in_workspace(Job, workspace))
        rows = s.scalars(q.order_by(Job.created_at.desc()).limit(min(limit, 200))).all()
        return [jobs.to_dict(j) for j in rows]

    @app.get("/api/jobs/{job_id}")
    def job_detail(s: DB, job_id: str) -> dict:
        job = get_job(s, job_id)
        folder = jobs.job_dir(settings, job)
        data = jobs.to_dict(job)
        data["files"] = sorted(p.relative_to(folder).as_posix() for d in SERVABLE_DIRS
                               for p in (folder / d).glob("*") if p.is_file())
        data["texts"] = {name: (folder / name).read_text(encoding="utf-8", errors="replace")
                         for name in TEXT_FILES if (folder / name).is_file()}
        data["snapshots"] = snapshot_files(folder)
        chosen = presenter_speed.read(folder / "input")
        data["speed"] = chosen["speed"] if chosen else None
        return data

    @app.get("/api/jobs/{job_id}/files/{path:path}")
    def job_file(s: DB, job_id: str, path: str) -> FileResponse:
        folder = jobs.job_dir(settings, get_job(s, job_id)).resolve()
        target = (folder / path).resolve()
        allowed = any(target.is_relative_to(folder / d) for d in SERVABLE_DIRS)
        if not allowed or not target.is_file():
            raise HTTPException(404, "file not found")
        return FileResponse(target)

    @app.get("/api/jobs/{job_id}/events")
    async def job_events(job_id: str) -> StreamingResponse:
        with sessions() as s:
            job = get_job(s, job_id)
            log_path = jobs.job_dir(settings, job) / "events.jsonl"
        return StreamingResponse(_tail_events(sessions, job_id, log_path), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.post("/api/jobs/{job_id}/review")
    def review(s: DB, job_id: str, body: ReviewIn) -> dict:
        try:
            return jobs.to_dict(jobs.review(s, job_id, body.decision, body.note))
        except KeyError as exc:
            raise HTTPException(404, "job not found") from exc
        except jobs.JobError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.delete("/api/jobs/{job_id}", status_code=204)
    def delete_job(s: DB, job_id: str) -> None:
        try:
            jobs.delete(s, settings, job_id)
        except KeyError as exc:
            raise HTTPException(404, "job not found") from exc
        except jobs.JobError as exc:
            raise HTTPException(409, str(exc)) from exc
        sources.release_jobs(s, {job_id})   # its clip on the video page can be made again

    @app.post("/api/jobs/{job_id}/stop")
    def stop(s: DB, job_id: str) -> dict:
        try:
            return jobs.to_dict(jobs.request_stop(s, job_id))
        except KeyError as exc:
            raise HTTPException(404, "job not found") from exc
        except jobs.JobError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/jobs/{job_id}/fix", status_code=201)
    def fix(s: DB, job_id: str, body: FixIn) -> dict:
        try:
            return jobs.to_dict(jobs.fix(s, settings, job_id, [n.model_dump() for n in body.notes], body.model))
        except KeyError as exc:
            raise HTTPException(404, "job not found") from exc
        except jobs.JobError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/jobs/{job_id}/revise", status_code=201)
    def revise(s: DB, job_id: str, body: ReviseIn) -> dict:
        try:
            return jobs.to_dict(jobs.revise(s, settings, job_id, body.note, body.model))
        except KeyError as exc:
            raise HTTPException(404, "job not found") from exc
        except jobs.JobError as exc:
            raise HTTPException(409, str(exc)) from exc

    # Long videos -> shortlist -> one job per picked clip (ADR-0006)
    def get_source(s: Session, source_id: str) -> Source:
        src = s.get(Source, source_id)
        if src is None:
            raise HTTPException(404, "video not found")
        return src

    # Videos come in only as Google Drive links (ADR-0007)
    def get_drive() -> GoogleDrive:
        if drive_box.get("client") is None:
            try:
                drive_box["client"] = drive or make_drive(settings)
            except DriveError as exc:
                raise HTTPException(503, str(exc)) from exc
        if drive_box["client"] is None:
            raise HTTPException(503, "Drive import is not set up yet (GOOGLE_SERVICE_ACCOUNT_FILE)")
        return drive_box["client"]

    def checked_file(link: str):
        try:
            kind, file_id = parse_link(link)
            if kind == "folder":
                raise DriveError("This is a folder link. Open the folder and copy the link of one video")
            f = get_drive().file(file_id)
            check_video(f, settings.max_video_mb * 1024 * 1024)
            return f
        except DriveError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/api/drive/status")
    def drive_status() -> dict:
        try:
            client = drive or make_drive(settings)
        except DriveError as exc:
            return {"configured": False, "error": str(exc)}
        return {"configured": client is not None, "email": client.email if client else None,
                "inbox": bool(settings.drive_inbox_folder_id), "max_video_mb": settings.max_video_mb}

    @app.post("/api/drive/check")
    def drive_check(body: DriveLinkIn) -> dict:
        return checked_file(body.link).to_dict()

    @app.get("/api/drive/inbox")
    def drive_inbox() -> list[dict]:
        if not settings.drive_inbox_folder_id:
            return []
        try:
            return [f.to_dict() for f in get_drive().list_videos(settings.drive_inbox_folder_id)]
        except DriveError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/api/sources", status_code=201)
    def create_source(s: DB, body: SourceIn) -> dict:
        f = checked_file(body.link)
        try:
            src = sources.create(s, settings, f, body.finder, body.target_seconds, body.requested, body.style,
                                 body.notes, model=body.model, workspace=body.workspace, speed=body.speed)
        except jobs.JobError as exc:
            raise HTTPException(400, str(exc)) from exc
        return sources.to_dict(src, settings)

    @app.delete("/api/sources/{source_id}", status_code=204)
    def delete_source(s: DB, source_id: str) -> None:
        try:
            sources.delete(s, settings, source_id)
        except KeyError as exc:
            raise HTTPException(404, "video not found") from exc
        except jobs.JobError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/sources")
    def list_sources(s: DB, limit: int = 50, workspace: str | None = None) -> list[dict]:
        q = select(Source).where(in_workspace(Source, workspace)) if workspace else select(Source)
        rows = s.scalars(q.order_by(Source.created_at.desc()).limit(min(limit, 200))).all()
        return [sources.to_dict(r, settings) for r in rows]

    @app.get("/api/sources/{source_id}")
    def source_detail(s: DB, source_id: str) -> dict:
        data = sources.to_dict(get_source(s, source_id), settings, detail=True)
        ids = [c["job_id"] for c in data["clips"] if c.get("job_id")]
        status = dict(s.execute(select(Job.id, Job.status).where(Job.id.in_(ids))).all()) if ids else {}
        for c in data["clips"]:
            c["job_status"] = status.get(c.get("job_id"))
        return data

    @app.get("/api/sources/{source_id}/video")
    def source_video(s: DB, source_id: str) -> FileResponse:
        path = sources.input_video(settings, get_source(s, source_id))
        if not path.is_file():
            raise HTTPException(404, "video file not found")
        return FileResponse(path)  # supports Range requests, so the preview player can seek

    @app.post("/api/sources/{source_id}/make")
    def make_shorts(s: DB, source_id: str, body: MakeIn) -> dict:
        try:
            return sources.to_dict(sources.request_cut(s, settings, source_id, [c.model_dump() for c in body.clips],
                                                       body.style, body.notes, model=body.model,
                                                       speed=body.speed))
        except KeyError as exc:
            raise HTTPException(404, "video not found") from exc
        except jobs.JobError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/sources/{source_id}/refind")
    def refind(s: DB, source_id: str, body: RefindIn) -> dict:
        try:
            return sources.to_dict(sources.refind(s, settings, source_id, body.finder, body.target_seconds,
                                                  body.requested))
        except KeyError as exc:
            raise HTTPException(404, "video not found") from exc
        except jobs.JobError as exc:
            raise HTTPException(409, str(exc)) from exc

    # References marketing adds (ADR-0018 §3): study material only, never reused in an edit (ADR-0008)
    def get_reference(s: Session, ref_id: str) -> ReferenceLib:
        ref = s.get(ReferenceLib, ref_id)
        if ref is None or ref.deleted_at is not None:     # a reference in the trash is hidden (ADR-0023)
            raise HTTPException(404, "reference not found")
        return ref

    def checked_workspace(workspace: str | None) -> str:
        try:
            return workspaces.check(settings.root, workspace)
        except workspaces.WorkspaceError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/api/references", status_code=201)
    def create_reference(s: DB, body: ReferenceIn) -> dict:
        ws = checked_workspace(body.workspace)            # ADR-0032: a reference belongs to one workspace
        if is_youtube(body.link):
            try:
                info = (youtube or YouTube()).probe(body.link)
                ref = references.create_from_youtube(s, settings, info, body.title, body.notes, workspace=ws)
            except (YouTubeError, references.RefError) as exc:
                raise HTTPException(400, str(exc)) from exc
            return references.to_dict(s, settings, ref)
        f = checked_file(body.link)
        try:
            ref = references.create(s, settings, f, body.title, body.notes, "", body.url, workspace=ws)
        except references.RefError as exc:
            raise HTTPException(400, str(exc)) from exc
        return references.to_dict(s, settings, ref)

    @app.get("/api/references")
    def list_references(s: DB, trash: bool = False, workspace: str | None = None) -> list[dict]:
        """The library, or with ?trash=true the references in the trash (restorable for 30 days)."""
        in_trash = ReferenceLib.deleted_at.is_not(None) if trash else ReferenceLib.deleted_at.is_(None)
        q = select(ReferenceLib).where(in_trash)
        if workspace:                                     # ADR-0032: a workspace sees only its own references
            q = q.where(in_workspace(ReferenceLib, workspace))
        rows = s.scalars(q.order_by(ReferenceLib.created_at.desc())).all()
        return [references.to_dict(s, settings, r) for r in rows]

    @app.post("/api/references/{ref_id}/restore")
    def restore_reference(s: DB, ref_id: str) -> dict:
        try:
            ref = references.restore(s, settings, ref_id)
        except KeyError as exc:
            raise HTTPException(404, "reference not in the trash") from exc
        return references.to_dict(s, settings, ref, detail=True)

    @app.get("/api/references/{ref_id}")
    def reference_detail(s: DB, ref_id: str) -> dict:
        return references.to_dict(s, settings, get_reference(s, ref_id), detail=True)

    @app.get("/api/references/{ref_id}/files/{name}")
    def reference_media(s: DB, ref_id: str, name: str) -> FileResponse:
        path = references.file_path(settings, get_reference(s, ref_id).id, name)
        if path is None:
            raise HTTPException(404, "file not found")
        return FileResponse(path)

    @app.patch("/api/references/{ref_id}")
    def edit_reference(s: DB, ref_id: str, body: ReferenceEdit) -> dict:
        try:
            ref = references.edit(s, get_reference(s, ref_id), body.title, body.notes)
        except references.RefError as exc:
            raise HTTPException(400, str(exc)) from exc
        return references.to_dict(s, settings, ref, detail=True)

    @app.delete("/api/references/{ref_id}", status_code=204)
    def delete_reference(s: DB, ref_id: str) -> None:
        try:
            references.delete(s, settings, ref_id)
        except KeyError as exc:
            raise HTTPException(404, "reference not found") from exc
        except references.RefError as exc:
            raise HTTPException(409, str(exc)) from exc

    # Train (ADR-0017, ADR-0018 §4): study -> review rule by rule -> draft -> test video -> approve
    def train_error(exc: Exception) -> HTTPException:
        if isinstance(exc, KeyError):
            return HTTPException(404, "not found")
        return HTTPException(409, str(exc))

    @app.get("/api/train")
    def train_overview(s: DB, workspace: str | None = None) -> dict:
        return train.overview(s, settings, workspace)

    @app.post("/api/train/studies", status_code=201)
    def start_study(s: DB, body: StudyIn) -> dict:
        try:
            if body.references:
                return jobs.to_dict(train.start_combination(s, settings, [i.model_dump() for i in body.references],
                                                            body.notes, body.title))
            return jobs.to_dict(train.start_study(s, settings, body.reference_id, body.notes))
        except (KeyError, train.TrainError) as exc:
            raise train_error(exc) from exc

    @app.get("/api/train/studies/{job_id}")
    def study(s: DB, job_id: str) -> dict:
        job = s.get(Job, job_id)
        if job is None or job.kind != "study":
            raise HTTPException(404, "study not found")
        return train.study_dict(s, settings, job)

    @app.post("/api/train/studies/{job_id}/save", status_code=201)
    def save_study_style(s: DB, job_id: str, body: StudyStyleIn) -> dict:
        """Save the reviewed study as a style; live at once (ADR-0026)."""
        try:
            v = train.save_reviewed(s, settings, job_id, body.style_id, body.name,
                                    [sec.model_dump() for sec in body.sections], body.best_for, "", body.note)
        except (KeyError, train.TrainError) as exc:
            raise train_error(exc) from exc
        return style_store.to_dict(v, text=True)

    # The built React UI (web/dist) is served from "/". Mounted last so /api and /healthz win.
    ui = settings.root / "web" / "dist"
    if (ui / "index.html").is_file():
        app.mount("/", StaticFiles(directory=ui, html=True), name="ui")

    return app


async def _tail_events(sessions: sessionmaker, job_id: str, log_path: Path,
                       poll: float = 1.0) -> AsyncIterator[str]:
    """Server-Sent Events: replay progress so far, then follow the log until the job is no longer active."""
    offset = 0
    while True:
        if log_path.is_file():
            with log_path.open("rb") as fh:  # binary: byte offsets stay exact with \r\n on Windows
                fh.seek(offset)
                for raw in fh:
                    if not raw.endswith(b"\n"):
                        break  # partial line: read it next time
                    offset += len(raw)
                    item = progress_item(raw.decode("utf-8", errors="replace"))
                    if item:
                        yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
        with sessions() as s:
            job = s.get(Job, job_id)
            status = job.status if job else None
        if status not in ACTIVE:
            yield f"event: status\ndata: {json.dumps({'status': status})}\n\n"
            return
        yield ": keep-alive\n\n"
        await asyncio.sleep(poll)
