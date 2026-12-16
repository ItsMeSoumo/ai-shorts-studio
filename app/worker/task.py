"""One edit job inside a Fargate task (ADR-0016).

    python -m app.worker.task <job-id>

The web server's worker uploads `jobs/<job-id>/` to JOBS_BUCKET and starts this task. The task downloads the job
folder, the B-roll library and the reference library, runs the editor agent exactly as the local worker does
(`run_agent`), then uploads the job folder and any new library files. It never touches the database; the web
server reads `run_summary.json` and `RESULT.json` back and records the result.

Secrets arrive as ECS container secrets in the environment (SECRET_* below). Each is written to a 0600 file and the
matching *_FILE setting points at it, so the rest of the code reads secrets the same way everywhere, and the raw
values are removed from the environment before the agent starts.

Exit codes: 0 the run finished (the job may still have failed: see RESULT.json), 1 the agent run reported an error,
2 bad arguments or missing job folder, 3 the task crashed (the job folder is still uploaded).
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import signal
import sys
import tempfile
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

JOB_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")

# Environment variable set by ECS -> (file name, the *_FILE setting that reads it)
SECRET_ENV = {
    "SECRET_CLAUDE_OAUTH_TOKEN": ("claude_oauth_token", "CLAUDE_CODE_OAUTH_TOKEN_FILE"),
    "SECRET_ANTHROPIC_API_KEY": ("anthropic_api_key", "ANTHROPIC_API_KEY_FILE"),
    "SECRET_GROQ_API_KEY": ("groq_api_key", "GROQ_API_KEY_FILE"),
    "SECRET_PIXABAY_API_KEY": ("pixabay_api_key", "PIXABAY_API_KEY_FILE"),
    "SECRET_LAMBDA_STACK_JSON": ("lambda-stack.json", "HYPERFRAMES_LAMBDA_STACK_FILE"),
    "SECRET_DRIVE_SA_JSON": ("drive_sa.json", "GOOGLE_SERVICE_ACCOUNT_FILE"),
}


def materialize_secrets(environ: dict[str, str] | Any = os.environ, folder: Path | None = None) -> list[str]:
    """Move SECRET_* values from the environment into 0600 files; point the *_FILE settings at them.

    The files go in a new private (0700) temp folder: the container runs as a non-root user that cannot write
    under /run. Returns the names of the settings that were set (never the values)."""
    done = []
    for var, (name, setting) in SECRET_ENV.items():
        value = environ.pop(var, None)
        if not value:
            continue
        if folder is None:
            folder = Path(tempfile.mkdtemp(prefix="studio-secrets-"))   # created 0700, owned by this user
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / name
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(value)
        environ[setting] = str(path)
        done.append(setting)
    return done


def run(job_id: str, *, settings=None, s3=None, agent=None, echo=print) -> int:
    from app.config import Settings
    from app.worker import s3sync

    if not JOB_ID.match(job_id):
        echo(f"bad job id: {job_id!r}")
        return 2
    settings = settings or Settings()
    if not settings.jobs_bucket:
        echo("JOBS_BUCKET is not set")
        return 2
    if s3 is None:
        import boto3
        s3 = boto3.client("s3", region_name=settings.aws_region)
    if agent is None:
        from app.worker.run_job import run_agent
        agent = run_agent

    bucket, root = settings.jobs_bucket, settings.root
    job = root / "jobs" / job_id
    got = s3sync.download_prefix(s3, bucket, f"jobs/{job_id}", job)
    if not (job / "brief.md").is_file():
        echo(f"jobs/{job_id}/brief.md not found in s3://{bucket} ({len(got)} files downloaded)")
        return 2
    library = root / "library"
    events = job / EVENTS
    step(events, f"task started, {len(got)} job files downloaded")
    uploader = LogUploader(s3, bucket, events, f"jobs/{job_id}/{EVENTS}", every=LOG_UPLOAD_SECONDS, echo=echo)
    uploader.start()   # the web server shows this file live while the task runs

    code = 3
    try:
        s3sync.download_prefix(s3, bucket, "library", library)
        refs = s3sync.download_prefix(s3, bucket, "references", settings.reference_library)
        step(events, f"B-roll library and {len(refs)} reference files downloaded, starting the editor")
        echo(f"job {job_id}: {len(got)} files in, starting the editor")
        summary = asyncio.run(agent(settings, job, echo=echo))
        code = 0 if summary.get("ok") else 1
    except Exception as exc:  # noqa: BLE001 - the folder must still go back to S3
        echo(f"task crashed: {type(exc).__name__}: {exc}")
        step(events, f"task crashed: {type(exc).__name__}: {exc}"[:600], kind="run_error")
    except SystemExit:
        step(events, "task stopped (Stop pressed or time limit); saving what was done")
        raise
    finally:
        uploader.stop()
        sent = s3sync.upload_dir(s3, bucket, job, f"jobs/{job_id}")
        new_lib = s3sync.upload_dir(s3, bucket, library, "library")
        echo(f"job {job_id}: {len(sent)} files out, {len(new_lib)} new library files, exit {code}")
    return code


EVENTS = "events.jsonl"


def _on_sigterm(signum, frame):
    """Turn ECS StopTask's SIGTERM into SystemExit, so run()'s finally still uploads the folder (ECS waits 30 s
    before SIGKILL)."""
    raise SystemExit(143)
LOG_UPLOAD_SECONDS = 10.0


def step(events: Path, text: str, kind: str = "task_step") -> None:
    """Append one line to the job's events.jsonl (the same file the editor's EventLog appends to)."""
    key = "error" if kind == "run_error" else "text"
    line = {"ts": datetime.now(UTC).isoformat(timespec="seconds"), "type": kind, key: text}
    with events.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")


class LogUploader(threading.Thread):
    """Sends events.jsonl to S3 every few seconds while it grows, so the web server can show live progress.
    Best effort: an upload error is reported once and never stops the job."""

    def __init__(self, s3, bucket: str, path: Path, key: str, every: float, echo=print):
        super().__init__(name="log-uploader", daemon=True)
        self.s3, self.bucket, self.path, self.key, self.every, self.echo = s3, bucket, path, key, every, echo
        self._stop_event = threading.Event()
        self._sent_size = -1
        self._warned = False

    def push(self) -> bool:
        try:
            size = self.path.stat().st_size
        except OSError:
            return False
        if size == self._sent_size:
            return False
        try:
            self.s3.upload_file(str(self.path), self.bucket, self.key)
        except Exception as exc:  # noqa: BLE001 - live progress is a convenience
            if not self._warned:
                self.echo(f"live log upload failed (the job goes on): {type(exc).__name__}: {exc}")
                self._warned = True
            return False
        self._sent_size = size
        return True

    def run(self) -> None:
        while not self._stop_event.wait(self.every):
            self.push()

    def stop(self) -> None:
        self._stop_event.set()
        if self.is_alive():
            self.join(timeout=30)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    if len(args) != 1:
        print("usage: python -m app.worker.task <job-id>")
        return 2
    signal.signal(signal.SIGTERM, _on_sigterm)   # Stop / ECS_MAX_MINUTES: StopTask sends SIGTERM first
    names = materialize_secrets()
    print(f"secrets set: {', '.join(names) or 'none'}")
    return run(args[0])


if __name__ == "__main__":
    sys.exit(main())
