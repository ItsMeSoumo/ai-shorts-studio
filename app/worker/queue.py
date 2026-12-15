"""Queue worker: runs one edit job at a time (one Claude session per subscription), and beside it one
long-video step at a time (transcribe + find moments, or cut picked clips).

    python -m app.worker.queue          # run forever
    python -m app.worker.queue --once   # run at most one job, then exit
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import time

from app import branding, jobs, preview, rebuild, references, sources, train, workspaces
from app.clips import pipeline
from app.config import Settings
from app.db import Source, SourceStatus, init_db, make_engine
from app.worker import ecs, limits
from app.worker.run_job import run_agent

log = logging.getLogger("studio.worker")


_paused_for: list[float | None] = [None]


def limit_pause(settings: Settings, now: float | None = None) -> float | None:
    """The reset time to wait for (logged once per window), or None when a job may start."""
    until = limits.pause_until(settings, now)
    if until is not None and until != _paused_for[0]:
        rec = limits.last(settings) or {}
        level = rec.get("utilization") if rec.get("utilization") is not None else rec.get("status")
        log.warning("not starting a new edit: Claude %s window at %s (limit %.0f%%); waiting for the reset at %s",
                    rec.get("type"), level, settings.limit_pause_utilization * 100,
                    time.strftime("%Y-%m-%d %H:%M %Z", time.localtime(until)))
    _paused_for[0] = until
    return until


async def run_one(settings: Settings, sessions) -> bool:
    """Claim and run one job. Returns True if a job was run."""
    if limit_pause(settings) is not None:
        return False
    with sessions() as s:
        job = jobs.claim_next(s)
        if job is None:
            return False
        folder = jobs.job_dir(settings, job)
        log.info("running %s (attempt %d, model %s)", job.id, job.attempts, job.model or settings.claude_model)
    # The short's own model (picked per job) wins over CLAUDE_MODEL; ecs.run_task_request passes it to the task.
    run_settings = settings.model_copy(update={"claude_model": job.model}) if job.model else settings

    def echo(line: str) -> None:
        log.info("%s %s", job.id, line)

    job_id = job.id

    def should_stop() -> bool:
        with sessions() as s:
            return jobs.stop_requested(s, job_id)

    try:
        if settings.worker_target == "ecs":     # ADR-0016: one Fargate task per job
            summary = await ecs.run_on_ecs(run_settings, folder, should_stop=should_stop, echo=echo)
        else:
            summary = await run_stoppable(run_agent(run_settings, folder, echo=echo), should_stop, echo=echo)
    except Exception as exc:  # the runner reports its own errors; this is a last resort
        log.exception("runner crashed for %s", job.id)
        summary = {"error": f"{type(exc).__name__}: {exc}", "ok": False}
    with sessions() as s:
        job = jobs.finish(s, settings, s.merge(job), summary)
        log.info("%s -> %s", job.id, job.status)
        workspace = workspaces.of(job)
        try:
            train.after_study(s, settings, job)     # a study's breakdown joins its reference (ADR-0018)
        except Exception:  # never lose the job result over this copy
            log.exception("could not copy the study results of %s to its reference", job.id)
        try:
            v = rebuild.after_rebuild(s, settings, job)   # a rebuilt summary becomes a draft (ADR-0023 §6)
            if v is not None:
                log.info("%s -> draft v%d of %s", job.id, v.version, v.style_id)
        except Exception:  # the job result is already saved; the draft can be made by hand from out/
            log.exception("could not save the rebuilt summary of %s as a draft", job.id)
    if (job.kind or "edit") in ("edit", "fix"):
        try:   # ADR-0031: the workspace's logo bottom-right and its outro at the end, before the preview is made
            stamped = await asyncio.to_thread(branding.apply, folder, workspace)
            if stamped is not None:
                log.info("%s branded %s", job_id, stamped.name)
        except Exception:  # the editor's short is delivered either way; it can be stamped later by hand
            log.exception("could not brand the short of %s", job_id)
        try:   # ADR-0029: a light copy for the in-app player; the full short stays for download
            made = await asyncio.to_thread(preview.make, folder)
            if made is not None:
                log.info("%s preview %s", job_id, made.name)
        except Exception:  # the short is delivered either way; the player falls back to the full file
            log.exception("could not make the preview of %s", job_id)
    return True


STOP_CHECK_SECONDS = 3.0


async def run_stoppable(run, should_stop, echo=print, every: float = STOP_CHECK_SECONDS) -> dict:
    """Run a local edit; cancel it when Stop is pressed (ADR-0021). The job folder keeps what was done."""
    task = asyncio.ensure_future(run)
    while not task.done():
        done, _ = await asyncio.wait({task}, timeout=every)
        if done:
            break
        if await asyncio.to_thread(should_stop):
            echo("Stop pressed, cancelling the editor")
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            return {"ok": False, "stopped": True, "error": "stopped by the user"}
    return task.result()


PURGE_EVERY_SECONDS = 3600.0
_last_purge = [0.0]


def purge_due_raw_videos(settings: Settings, sessions, force: bool = False) -> list[str]:
    """ADR-0009: at most once an hour, delete raw Drive videos idle for RAW_VIDEO_KEEP_HOURS. Runs in the long-video
    lane, between steps, so it never deletes a file that is being cut."""
    if not force and time.monotonic() - _last_purge[0] < PURGE_EVERY_SECONDS:
        return []
    _last_purge[0] = time.monotonic()
    try:
        with sessions() as s:
            purged = references.purge_trash(s, settings)   # ADR-0023: references in the trash for 30 days
        if purged:
            log.info("deleted %d reference(s) from the trash: %s", len(purged), ", ".join(purged))
    except Exception:  # cleanup must never stop the worker
        log.exception("reference trash cleanup failed")
    try:
        with sessions() as s:
            cleaned = sources.purge_raw_videos(s, settings)
    except Exception:  # cleanup must never stop the worker
        log.exception("raw video cleanup failed")
        return []
    if cleaned:
        log.info("deleted %d raw video(s) idle for %.0f h: %s", len(cleaned), settings.raw_video_keep_hours,
                 ", ".join(cleaned))
    return cleaned


async def run_one_source(settings: Settings, sessions) -> bool:
    """Long videos (ADR-0006): analyze or cut one. Runs beside the edit loop so a shortlist never waits
    behind a 30-minute edit. Analysis makes one short Claude request; cutting uses no Claude."""
    await asyncio.to_thread(purge_due_raw_videos, settings, sessions)
    with sessions() as s:                       # references marketing added (ADR-0018): download only, no Claude
        ref = references.claim_next(s)
    if ref is not None:
        log.info("reference %s: downloading", ref.id)
        await asyncio.to_thread(references.fetch, settings, sessions, ref.id)
        return True
    with sessions() as s:
        src = sources.claim_next(s)
        if src is None:
            return False
        source_id, status = src.id, src.status
    log.info("source %s: %s", source_id, status)
    try:
        if status == SourceStatus.ANALYZING:
            await pipeline.analyze(settings, sessions, source_id)
        else:
            await asyncio.to_thread(pipeline.cut_requested, settings, sessions, source_id)
    except Exception:  # the pipeline records its own errors; this is a last resort
        log.exception("source step crashed for %s", source_id)
        with sessions() as s:
            src = s.get(Source, source_id)
            src.status, src.stage, src.error = SourceStatus.FAILED, None, "the worker crashed on this video"
            s.commit()
    return True


async def _loop(step, settings: Settings, sessions, once: bool) -> None:
    while True:
        ran = await step(settings, sessions)
        if once:
            return
        if not ran:
            await asyncio.sleep(settings.queue_poll_seconds)


async def serve(settings: Settings, once: bool = False) -> None:
    sessions = init_db(make_engine(settings.db_url))
    with sessions() as s:
        n = jobs.recover_interrupted(s)
        if n:
            log.warning("marked %d interrupted job(s) as failed", n)
        n = sources.recover_interrupted(s)
        if n:
            log.warning("recovered %d interrupted long video(s)", n)
        n = sources.release_jobs(s)
        if n:
            log.warning("unlinked %d clip(s) from deleted shorts", n)
        n = references.recover_interrupted(s)
        if n:
            log.warning("restarting %d interrupted reference download(s)", n)
    await asyncio.gather(_loop(run_one, settings, sessions, once), _loop(run_one_source, settings, sessions, once))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Shorts Studio queue worker")
    p.add_argument("--once", action="store_true")
    args = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(serve(Settings(), once=args.once))
    return 0


if __name__ == "__main__":
    sys.exit(main())
