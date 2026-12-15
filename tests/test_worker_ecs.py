"""ADR-0016: the web server's side of an ECS job (RunTask, wait, folder back), with fake AWS clients."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

from app.config import Settings
from app.worker import ecs, limits
from tests.test_worker_task import FakeS3

BUCKET = "jobs-bucket"
JOB = "20261130-explainer-abc123"


class FakeEcs:
    """RunTask returns a PENDING task; each DescribeTasks moves it along `states`. On the step to STOPPED it acts
    as the task: writes `writes` into S3 under the job prefix."""

    def __init__(self, s3: FakeS3, states=("RUNNING", "STOPPED"), writes: dict[str, bytes] | None = None,
                 exit_code: int | None = 0, failures: list[dict[str, str]] | None = None):
        self.s3, self.states, self.writes = s3, list(states), writes or {}
        self.exit_code, self.failures = exit_code, failures
        self.requests: list[dict[str, Any]] = []
        self.stopped: list[str] = []

    def _task(self, status: str) -> dict[str, Any]:
        return {"taskArn": "arn:aws:ecs:ap-southeast-2:1:task/shorts-studio/t1", "lastStatus": status,
                "stoppedReason": "Essential container in task exited" if status == "STOPPED" else None,
                "containers": [{"name": "worker", "exitCode": self.exit_code if status == "STOPPED" else None}]}

    def run_task(self, **req):
        self.requests.append(req)
        if self.failures:
            return {"tasks": [], "failures": self.failures}
        return {"tasks": [self._task("PENDING")], "failures": []}

    def describe_tasks(self, cluster: str, tasks: list[str]):
        status = self.states.pop(0) if self.states else "RUNNING"
        if status == "STOPPED":
            for name, data in self.writes.items():
                self.s3.put(f"jobs/{JOB}/{name}", data)
        return {"tasks": [self._task(status)]}

    def stop_task(self, cluster: str, task: str, reason: str):
        self.stopped.append(reason)
        self.states = ["STOPPED"]


def _settings(tmp_path: Path, **kw) -> Settings:
    base = {"jobs_bucket": BUCKET, "ecs_subnets": "subnet-a, subnet-b", "ecs_security_groups": "sg-1",
            "ecs_poll_seconds": 15.0}
    return Settings(_env_file=None, studio_root=tmp_path, worker_target="ecs", **{**base, **kw})


def _job(tmp_path: Path) -> Path:
    job = tmp_path / "jobs" / JOB
    job.mkdir(parents=True)
    (job / "brief.md").write_text("# brief", encoding="utf-8")
    return job


async def _no_sleep(_: float) -> None:
    return None


class FakeLogs:
    """CloudWatch Logs get_log_events for one task stream."""

    def __init__(self, lines: list[str] | None = None):
        self.lines, self.asked = lines or [], []

    def get_log_events(self, logGroupName: str, logStreamName: str, limit: int, startFromHead: bool):
        self.asked.append((logGroupName, logStreamName))
        return {"events": [{"message": m} for m in self.lines[-limit:]]}


def _run(settings: Settings, job: Path, s3: FakeS3, fake: FakeEcs, clock=None, logs=None,
         sleep=_no_sleep) -> dict[str, Any]:
    kw = {"clock": clock} if clock else {}
    return asyncio.run(ecs.run_on_ecs(settings, job, s3=s3, ecs=fake, logs=logs or FakeLogs(), echo=lambda m: None,
                                      sleep=sleep, **kw))


def test_a_finished_task_brings_back_the_result_and_the_limit_reading(tmp_path: Path):
    s3, settings, job = FakeS3(), _settings(tmp_path), _job(tmp_path)
    limit = {"type": "seven_day", "utilization": 0.81, "resets_at": 9_999_999_999}
    fake = FakeEcs(s3, writes={"RESULT.json": b'{"status": "done"}',
                               "run_summary.json": json.dumps({"ok": True, "rate_limits_last": limit}).encode()})
    summary = _run(settings, job, s3, fake)

    assert (BUCKET, f"jobs/{JOB}/brief.md") in s3.objects                   # folder went up first
    req = fake.requests[0]
    assert req["launchType"] == "FARGATE"
    assert req["overrides"]["containerOverrides"][0]["command"] == ["python", "-m", "app.worker.task", JOB]
    assert req["networkConfiguration"]["awsvpcConfiguration"] == {
        "subnets": ["subnet-a", "subnet-b"], "securityGroups": ["sg-1"], "assignPublicIp": "ENABLED"}
    assert summary["ok"] is True and summary["ecs"]["exit_code"] == 0 and summary["ecs"]["timed_out"] is False
    assert (job / "RESULT.json").read_text(encoding="utf-8") == '{"status": "done"}'
    assert limits.last(settings)["utilization"] == 0.81                     # the pause check sees the task's reading


def test_the_task_gets_the_servers_claude_model(tmp_path: Path):
    settings = _settings(tmp_path, claude_model="claude-sonnet-5-5")
    override = ecs.run_task_request(settings, JOB)["overrides"]["containerOverrides"][0]
    assert override["environment"] == [{"name": "CLAUDE_MODEL", "value": "claude-sonnet-5-5"}]
    assert override["name"] == settings.ecs_container                       # still the worker container


def test_runtask_failure_is_a_failed_summary(tmp_path: Path):
    s3, settings, job = FakeS3(), _settings(tmp_path), _job(tmp_path)
    fake = FakeEcs(s3, failures=[{"reason": "RESOURCE:MEMORY"}])
    summary = _run(settings, job, s3, fake)
    assert summary == {"job": JOB, "ok": False, "error": "ECS RunTask failed: RESOURCE:MEMORY"}


def test_a_task_that_dies_without_a_summary_reports_why(tmp_path: Path):
    s3, settings, job = FakeS3(), _settings(tmp_path), _job(tmp_path)
    summary = _run(settings, job, s3, FakeEcs(s3, exit_code=137))
    assert summary["ok"] is False
    assert "exit 137" in summary["error"] and summary["ecs"]["exit_code"] == 137


def test_a_crash_before_the_editor_shows_the_python_error(tmp_path: Path):
    s3, settings, job = FakeS3(), _settings(tmp_path), _job(tmp_path)
    logs = FakeLogs(["secrets set: CLAUDE_CODE_OAUTH_TOKEN_FILE", "Traceback (most recent call last):",
                     '  File "/srv/studio/app/worker/task.py", line 87, in run',
                     "PermissionError: [Errno 13] Permission denied: '/srv/references'"])
    summary = _run(settings, job, s3, FakeEcs(s3, exit_code=1), logs=logs)
    assert summary["error"] == ("the task stopped before the editor finished: PermissionError: [Errno 13] Permission "
                                "denied: '/srv/references' (exit 1, Essential container in task exited)")
    assert logs.asked == [("/ecs/shorts-studio-worker", "worker/worker/t1")]
    assert summary["ecs"]["log_tail"][-1].startswith("PermissionError")


def test_the_job_page_gets_the_task_log_while_it_runs(tmp_path: Path):
    s3, settings, job = FakeS3(), _settings(tmp_path), _job(tmp_path)
    key = f"jobs/{JOB}/events.jsonl"
    seen: list[str] = []

    async def sleep(_: float) -> None:      # the task appends a line between polls; the server copies it down
        n = len(seen) + 1
        s3.put(key, b"".join(b'{"type": "task_step", "text": "line %d"}\n' % i for i in range(1, n + 1)))
        local = job / "events.jsonl"
        seen.append(local.read_text(encoding="utf-8") if local.is_file() else "")

    fake = FakeEcs(s3, states=["RUNNING", "RUNNING", "STOPPED"], writes={"run_summary.json": b'{"ok": true}'})
    _run(settings, job, s3, fake, sleep=sleep)
    lines = [text.count("\n") for text in seen]
    assert lines == [0, 1, 2]                                                # grew poll by poll
    assert (job / "events.jsonl").read_text(encoding="utf-8").count("\n") == 3
    assert not (job / "events.jsonl.part").exists()


def test_pull_events_never_shrinks_the_file_and_ignores_errors(tmp_path: Path):
    s3, dest = FakeS3(), tmp_path / "events.jsonl"
    assert ecs.pull_events(s3, BUCKET, "jobs/x/events.jsonl", dest) is False   # not uploaded yet
    dest.write_text("a\nb\n", encoding="utf-8")
    s3.put("jobs/x/events.jsonl", b"a\n", BUCKET)
    assert ecs.pull_events(s3, BUCKET, "jobs/x/events.jsonl", dest) is False   # older, smaller copy
    assert dest.read_text(encoding="utf-8") == "a\nb\n"


@pytest.mark.parametrize(("tail", "reason"), [
    (["x", "ValueError: bad", "done"], "ValueError: bad"),
    (["just a line"], "just a line"),
    ([], None),
])
def test_crash_reason(tail, reason):
    assert ecs.crash_reason(tail) == reason


def test_a_long_task_is_stopped_once_and_fails(tmp_path: Path):
    s3, settings, job = FakeS3(), _settings(tmp_path, ecs_max_minutes=1.0), _job(tmp_path)
    fake = FakeEcs(s3, states=["RUNNING"] * 10, writes={"run_summary.json": b'{"ok": true}'}, exit_code=143)
    ticks = iter(range(0, 10_000, 30))                                      # 30 s per poll
    summary = _run(settings, job, s3, fake, clock=lambda: float(next(ticks)))
    assert len(fake.stopped) == 1 and "ECS_MAX_MINUTES=1" in fake.stopped[0]
    assert summary["ok"] is False and summary["ecs"]["timed_out"] is True


def test_a_retry_never_reads_the_previous_summary(tmp_path: Path):
    s3, settings, job = FakeS3(), _settings(tmp_path), _job(tmp_path)
    (job / "run_summary.json").write_text('{"ok": true, "old": 1}', encoding="utf-8")
    s3.put(f"jobs/{JOB}/run_summary.json", b'{"ok": true, "old": 1}')
    summary = _run(settings, job, s3, FakeEcs(s3, exit_code=1))              # this attempt wrote no summary
    assert summary["ok"] is False and "old" not in summary


@pytest.mark.parametrize("missing", ["jobs_bucket", "ecs_subnets", "ecs_security_groups"])
def test_ecs_needs_its_settings(tmp_path: Path, missing: str):
    settings = _settings(tmp_path, **{missing: "" if missing != "jobs_bucket" else None})
    with pytest.raises(ecs.EcsConfigError, match=missing.upper()):
        ecs.check_config(settings)


def test_the_queue_sends_a_job_to_ecs_only_when_asked(studio: Settings, monkeypatch, clip: Path):
    from app import jobs
    from app.db import init_db, make_engine
    from app.worker import queue

    calls = []

    async def fake_ecs(settings, folder, should_stop=lambda: False, echo=print):
        assert should_stop() is False
        calls.append(("ecs", folder.name))
        return {"ok": False, "error": "test"}

    async def fake_local(settings, folder, echo=print):
        calls.append(("local", folder.name))
        return {"ok": False, "error": "test"}

    monkeypatch.setattr(queue.ecs, "run_on_ecs", fake_ecs)
    monkeypatch.setattr(queue, "run_agent", fake_local)
    sessions = init_db(make_engine(studio.db_url))
    for target in ("local", "ecs"):
        settings = studio.model_copy(update={"worker_target": target})
        with sessions() as s:
            job = jobs.create(s, settings, clip, "explainer")
        assert asyncio.run(queue.run_one(settings, sessions)) is True
        assert calls[-1] == (target, job.id)
