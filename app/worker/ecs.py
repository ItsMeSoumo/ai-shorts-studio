"""Run one edit job as an ECS Fargate task (ADR-0016), from the web server's worker.

Upload the job folder to JOBS_BUCKET, RunTask with `python -m app.worker.task <job-id>`, wait until the task stops
(StopTask after ECS_MAX_MINUTES), download the folder back and return the run summary, so the caller records the
result with `jobs.finish` exactly as for a local run. The task never touches the database.
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from app.config import Settings
from app.worker import limits, s3sync


class EcsConfigError(Exception):
    """WORKER_TARGET=ecs without the settings it needs."""


def _ids(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def check_config(settings: Settings) -> None:
    missing = [name for name, ok in (("JOBS_BUCKET", settings.jobs_bucket), ("ECS_SUBNETS", _ids(settings.ecs_subnets)),
                                     ("ECS_SECURITY_GROUPS", _ids(settings.ecs_security_groups))) if not ok]
    if missing:
        raise EcsConfigError(f"WORKER_TARGET=ecs needs {', '.join(missing)}")


def run_task_request(settings: Settings, job_id: str) -> dict[str, Any]:
    return {
        "cluster": settings.ecs_cluster,
        "taskDefinition": settings.ecs_task_definition,
        "launchType": "FARGATE",
        "count": 1,
        "startedBy": f"studio-{job_id}"[:36],
        "networkConfiguration": {"awsvpcConfiguration": {
            "subnets": _ids(settings.ecs_subnets), "securityGroups": _ids(settings.ecs_security_groups),
            "assignPublicIp": "ENABLED"}},
        # The model comes from the server's CLAUDE_MODEL, so one setting picks the editor model on every target;
        # without this the task would use whatever its task definition (or the code default) says.
        "overrides": {"containerOverrides": [{
            "name": settings.ecs_container, "command": ["python", "-m", "app.worker.task", job_id],
            "environment": [{"name": "CLAUDE_MODEL", "value": settings.claude_model}]}]},
    }


EVENTS = "events.jsonl"


def pull_events(s3: Any, bucket: str, key: str, dest: Path) -> bool:
    """Copy the task's live events.jsonl down when it grew (the job page streams this file). The task only appends,
    so the new file always starts with what the page already read. Best effort: returns False on any error."""
    try:
        head = s3.head_object(Bucket=bucket, Key=key)
        size, modified = int(head["ContentLength"]), head["LastModified"].timestamp()
        if dest.is_file() and dest.stat().st_size >= size:
            return False
        part = dest.with_name(dest.name + ".part")
        s3.download_file(bucket, key, str(part))
        os.utime(part, (modified, modified))   # the final folder download then skips it (s3sync compares mtimes)
        os.replace(part, dest)                  # readers never see a half-written file
        return True
    except Exception:  # noqa: BLE001 - not there yet, or a network blip: the next poll tries again
        return False


def task_log_tail(logs: Any, settings: Settings, task_arn: str, lines: int = 12) -> list[str]:
    """Last lines the container printed (CloudWatch), for a task that died before writing run_summary.json."""
    stream = f"{settings.ecs_log_stream_prefix}/{settings.ecs_container}/{task_arn.rsplit('/', 1)[-1]}"
    try:
        resp = logs.get_log_events(logGroupName=settings.ecs_log_group, logStreamName=stream, limit=lines,
                                   startFromHead=False)
    except Exception:  # noqa: BLE001 - the reason is a help, not a requirement
        return []
    return [e["message"].rstrip() for e in resp.get("events", []) if e.get("message", "").strip()]


def crash_reason(tail: list[str]) -> str | None:
    """The Python error line of a traceback (`PermissionError: ...`), else the last line."""
    for line in reversed(tail):
        head = line.split(":", 1)[0]
        if head.endswith(("Error", "Exception")) and " " not in head.strip():
            return line.strip()[:300]
    return tail[-1].strip()[:300] if tail else None


def _exit_code(task: dict[str, Any], container: str) -> int | None:
    for c in task.get("containers", []):
        if c.get("name") == container:
            return c.get("exitCode")
    return None


async def run_on_ecs(settings: Settings, job: Path, *, s3=None, ecs=None, logs=None,
                     should_stop: Callable[[], bool] = lambda: False,
                     echo: Callable[[str], None] = print,
                     sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
                     clock: Callable[[], float] = time.monotonic) -> dict[str, Any]:
    """Run the job folder `job` on Fargate. Returns run_summary (from the task, or an error summary)."""
    check_config(settings)
    if s3 is None or ecs is None:
        import boto3
        s3 = s3 or boto3.client("s3", region_name=settings.aws_region)
        ecs = ecs or boto3.client("ecs", region_name=settings.aws_region)
    bucket, job_id = settings.jobs_bucket, job.name
    prefix = f"jobs/{job_id}"

    # A retry (after a usage limit) must not read the previous attempt's summary as this one's.
    (job / "run_summary.json").unlink(missing_ok=True)
    await asyncio.to_thread(s3sync.delete_key, s3, bucket, f"{prefix}/run_summary.json")
    sent = await asyncio.to_thread(s3sync.upload_dir, s3, bucket, job, prefix)
    echo(f"ecs: {len(sent)} files up, starting the task")
    started = clock()
    resp = await asyncio.to_thread(ecs.run_task, **run_task_request(settings, job_id))
    tasks = resp.get("tasks") or []
    if not tasks:
        reasons = "; ".join(f.get("reason", "?") for f in resp.get("failures", [])) or "no task returned"
        return {"job": job_id, "ok": False, "error": f"ECS RunTask failed: {reasons}"}
    arn = tasks[0]["taskArn"]
    echo(f"ecs: task {arn.rsplit('/', 1)[-1]} started")

    task: dict[str, Any] = tasks[0]
    timed_out = stopped_by_user = False
    while task.get("lastStatus") != "STOPPED":
        if not stopped_by_user and await asyncio.to_thread(should_stop):
            stopped_by_user = True
            echo("ecs: Stop pressed, stopping the task")
            await asyncio.to_thread(ecs.stop_task, cluster=settings.ecs_cluster, task=arn, reason="stopped by the user")
        if not timed_out and not stopped_by_user and clock() - started > settings.ecs_max_minutes * 60:
            timed_out = True
            echo(f"ecs: over {settings.ecs_max_minutes:.0f} min, stopping the task")
            await asyncio.to_thread(ecs.stop_task, cluster=settings.ecs_cluster, task=arn,
                                    reason=f"over ECS_MAX_MINUTES={settings.ecs_max_minutes:g}")
        await sleep(settings.ecs_poll_seconds)
        desc = await asyncio.to_thread(ecs.describe_tasks, cluster=settings.ecs_cluster, tasks=[arn])
        task = (desc.get("tasks") or [task])[0]
        await asyncio.to_thread(pull_events, s3, bucket, f"{prefix}/{EVENTS}", job / EVENTS)   # live progress

    got = await asyncio.to_thread(s3sync.download_prefix, s3, bucket, prefix, job)
    info = {"task_arn": arn, "exit_code": _exit_code(task, settings.ecs_container),
            "stopped_reason": task.get("stoppedReason"), "timed_out": timed_out, "stopped_by_user": stopped_by_user,
            "wall_seconds": round(clock() - started, 1), "files_back": len(got)}
    echo(f"ecs: task stopped (exit {info['exit_code']}, {info['stopped_reason']}), {len(got)} files back")

    summary_file = job / "run_summary.json"
    summary: dict[str, Any]
    try:
        summary = json.loads(summary_file.read_text(encoding="utf-8")) if summary_file.is_file() else {}
    except json.JSONDecodeError:
        summary = {}
    if stopped_by_user:
        summary = {**summary, "job": job_id, "ok": False, "stopped": True, "error": "stopped by the user"}
    if not summary:
        if logs is None:
            import boto3
            logs = boto3.client("logs", region_name=settings.aws_region)
        tail = await asyncio.to_thread(task_log_tail, logs, settings, arn)
        reason = crash_reason(tail)
        info["log_tail"] = tail
        summary = {"job": job_id, "ok": False,
                   "error": (f"the task stopped before the editor finished: {reason} " if reason else
                             "the task ended without run_summary.json ")
                            + f"(exit {info['exit_code']}, {info['stopped_reason']})"}
    if timed_out:
        summary["ok"] = False
        summary.setdefault("error", f"stopped after ECS_MAX_MINUTES={settings.ecs_max_minutes:g}")
    summary["ecs"] = info
    if isinstance(summary.get("rate_limits_last"), dict):
        limits.record(settings, summary["rate_limits_last"])   # the pause check runs here, not in the task
    return summary
