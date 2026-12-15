"""Database: `jobs` (one short each) and `sources` (long videos for the clip finder).

SQLite on the laptop, Postgres on the server (same models)."""
from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def utcnow() -> datetime:
    return datetime.now(UTC)


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_LIMIT = "waiting_limit"   # Claude usage limit hit; retried after the reset time
    DONE = "done"                     # editor finished; waiting for human review
    NEEDS_HUMAN = "needs_human"       # editor stopped and asks for a decision
    FAILED = "failed"
    APPROVED = "approved"
    REJECTED = "rejected"
    STOPPED = "stopped"               # a person pressed Stop (ADR-0021); the folder keeps what was done


ACTIVE = {JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.WAITING_LIMIT}
REVIEWABLE = {JobStatus.DONE, JobStatus.NEEDS_HUMAN}


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    style: Mapped[str] = mapped_column(String(64))
    mode: Mapped[str] = mapped_column(String(16), default="test")
    clip_name: Mapped[str] = mapped_column(String(255))
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default=JobStatus.QUEUED, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    not_before: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    qa_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    summary_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # ADR-0018: what made this job. Nullable so add_missing_columns can add them to an existing database.
    kind: Mapped[str | None] = mapped_column(String(10), nullable=True, default="edit")      # edit | study
    style_version: Mapped[int | None] = mapped_column(Integer, nullable=True)   # StyleVersion.id; None = git file
    parent_id: Mapped[str | None] = mapped_column(String(80), nullable=True)    # the job this one revises
    stop_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # Stop pressed
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)   # editor model picked; None = CLAUDE_MODEL
    workspace: Mapped[str | None] = mapped_column(String(32), nullable=True)  # ADR-0030; None = default


class StyleVersion(Base):
    """One version of a style (ADR-0017 §3, ADR-0018). At most one active version per style; with none, the git file
    in training/styles/ is used. Jobs copy their version into input/style.md, so a running job never changes."""
    __tablename__ = "style_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    style_id: Mapped[str] = mapped_column(String(64), index=True)
    version: Mapped[int] = mapped_column(Integer)                      # 1, 2, ... per style (0 = the git file)
    name: Mapped[str] = mapped_column(String(120))
    text: Mapped[str] = mapped_column(Text)                            # the whole style file (YAML header + rules)
    house: Mapped[str] = mapped_column(Text, default="")               # marketing's standing instructions
    origin: Mapped[str] = mapped_column(String(10))                    # house | train | edit
    status: Mapped[str] = mapped_column(String(10), default="approved")  # draft | approved | discarded
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    author: Mapped[str] = mapped_column(String(80), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    reference_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    study_job_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    test_job_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DeletedStyle(Base):
    """A style marketing deleted. Database versions are removed; a git style cannot be removed from the image, so this
    row hides it everywhere (list, picker, new jobs). Jobs already made keep their own copy in input/style.md."""

    __tablename__ = "deleted_styles"

    style_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReferenceLib(Base):
    """A reference video marketing added in the app (ADR-0018 §3). Media lives in the reference library folder
    <REFERENCES_DIR>/<id>/ (ref.mp4, cover.jpg, source.yaml, later the study's BREAKDOWN.md and contact sheet)."""
    __tablename__ = "references_lib"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    title: Mapped[str] = mapped_column(String(160))
    notes: Mapped[str] = mapped_column(Text, default="")             # what marketing likes about it
    author: Mapped[str] = mapped_column(String(80), default="")
    url: Mapped[str] = mapped_column(Text, default="")               # where it comes from (shown, never fetched)
    drive_json: Mapped[str] = mapped_column(Text)                    # the checked Drive file
    status: Mapped[str] = mapped_column(String(12), default="queued", index=True)   # queued|downloading|ready|failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    study_job_id: Mapped[str | None] = mapped_column(String(80), nullable=True)     # the latest study
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    # set while the reference is in the trash (ADR-0023); purged 30 days later
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    workspace: Mapped[str | None] = mapped_column(String(32), nullable=True)  # ADR-0032; None = default


class StyleWorkspace(Base):
    """ADR-0032: the workspace a style belongs to. A style without a row (every style made before workspaces, and
    the git styles) belongs to the default workspace. Style ids stay unique across workspaces."""
    __tablename__ = "style_workspaces"

    style_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    workspace: Mapped[str] = mapped_column(String(32))


class SourceStatus(StrEnum):
    QUEUED = "queued"               # Drive link checked; waiting for the worker
    ANALYZING = "analyzing"         # download from Drive, transcribe, find moments (stage + progress say which)
    READY = "ready"                 # shortlist waiting for her picks (also after cutting finishes)
    CUT_REQUESTED = "cut_requested"  # she picked clips; waiting for the worker to cut them
    CUTTING = "cutting"
    FAILED = "failed"


SOURCE_ACTIVE = {SourceStatus.QUEUED, SourceStatus.ANALYZING, SourceStatus.CUT_REQUESTED, SourceStatus.CUTTING}


class Source(Base):
    """One video from Drive. Long videos: clips (AI and manual) live in clips_json; each picked clip becomes a Job.
    "single" (one 30-60 s clip): downloaded, then sent to the editor as one Job."""
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    file_name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default=SourceStatus.QUEUED, index=True)
    finder: Mapped[str] = mapped_column(String(10), default="ai")          # ai | manual | single
    progress: Mapped[float | None] = mapped_column(Float, nullable=True)   # 0-100 for the current stage
    target_seconds: Mapped[int] = mapped_column(Integer, default=60)       # 30 | 45 | 60
    requested: Mapped[int] = mapped_column(Integer, default=3)             # 0 = Max
    stage: Mapped[str | None] = mapped_column(Text, nullable=True)         # human-readable progress
    message: Mapped[str | None] = mapped_column(Text, nullable=True)       # "Found 6 strong ... (asked for 10)"
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    clips_json: Mapped[str] = mapped_column(Text, default="[]")
    info_json: Mapped[str | None] = mapped_column(Text, nullable=True)     # chunks, timings, cost, dropped picks
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    workspace: Mapped[str | None] = mapped_column(String(32), nullable=True)  # ADR-0030; None = default


def make_engine(url: str) -> Engine:
    engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _):  # WAL lets the API read while the worker writes
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=5000")
            cur.close()
    return engine


def init_db(engine: Engine) -> sessionmaker:
    # M2 creates tables directly; Alembic migrations arrive with Postgres in M5.
    Base.metadata.create_all(engine)
    add_missing_columns(engine)
    return sessionmaker(engine, expire_on_commit=False)


def add_missing_columns(engine: Engine) -> list[str]:
    """Stop-gap until Alembic (M5): add new *nullable* columns to existing tables. Never drops or changes anything."""
    have = inspect(engine)
    added = []
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not have.has_table(table.name):
                continue
            existing = {c["name"] for c in have.get_columns(table.name)}
            for col in table.columns:
                if col.name not in existing and col.nullable:
                    conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN "{col.name}" '
                                      f"{col.type.compile(engine.dialect)}"))
                    added.append(f"{table.name}.{col.name}")
    return added
