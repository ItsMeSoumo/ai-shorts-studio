"""Stop button (ADR-0021): a queued job stops at once, a running one at the worker's next check, and the
folder keeps what was done."""
from __future__ import annotations

import asyncio
import signal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import jobs
from app.api.main import create_app
from app.db import JobStatus, init_db, make_engine
from app.worker import ecs, queue, task
from tests.test_worker_ecs import BUCKET, FakeEcs, FakeLogs, _job, _settings
from tests.test_worker_task import FakeS3


@pytest.fixture
def sessions(studio):
    return init_db(make_engine(studio.db_url))


def test_a_queued_job_stops_at_once(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        stopped = jobs.request_stop(s, job.id)
        assert stopped.status == JobStatus.STOPPED and stopped.error == "Stopped by you before it started"
        assert jobs.claim_next(s) is None                                   # never picked up later
        with pytest.raises(jobs.JobError):
            jobs.request_stop(s, job.id)                                     # not twice


def test_a_running_job_is_marked_and_finish_records_the_stop(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        jobs.claim_next(s)
        marked = jobs.request_stop(s, job.id)
        assert marked.status == JobStatus.RUNNING and jobs.stop_requested(s, job.id)
        assert jobs.to_dict(marked)["stop_requested"] is True
        done = jobs.finish(s, studio, marked, {"ok": False, "stopped": True, "error": "stopped by the user"})
        assert done.status == JobStatus.STOPPED and done.error == "Stopped by you"
        assert jobs.to_dict(done)["stop_requested"] is False and jobs.to_dict(done)["active"] is False


def test_a_result_written_before_the_stop_wins(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        jobs.claim_next(s)
        (jobs.job_dir(studio, job) / "RESULT.json").write_text('{"status": "done", "qa_score": 9}', encoding="utf-8")
        done = jobs.finish(s, studio, job, {"ok": False, "stopped": True})
        assert done.status == JobStatus.DONE


def test_stop_api(studio, sessions, clip):
    client = TestClient(create_app(studio))
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
    r = client.post(f"/api/jobs/{job.id}/stop")
    assert r.status_code == 200 and r.json()["status"] == "stopped"
    assert client.post(f"/api/jobs/{job.id}/stop").status_code == 409
    assert client.post("/api/jobs/nope/stop").status_code == 404


def test_ecs_stops_the_task_once_and_reports_a_stop(tmp_path: Path):
    s3, settings, job = FakeS3(), _settings(tmp_path), _job(tmp_path)
    fake = FakeEcs(s3, states=["RUNNING"] * 5, writes={"EDIT_LOG.md": b"half way"}, exit_code=143)
    asks = iter([False, True, True, True])
    summary = asyncio.run(ecs.run_on_ecs(settings, job, s3=s3, ecs=fake, logs=FakeLogs(),
                                         should_stop=lambda: next(asks), echo=lambda m: None,
                                         sleep=lambda _: asyncio.sleep(0)))
    assert fake.stopped == ["stopped by the user"]
    assert summary["stopped"] is True and summary["ok"] is False and summary["ecs"]["stopped_by_user"] is True
    assert (job / "EDIT_LOG.md").read_text(encoding="utf-8") == "half way"     # what was done comes back
    assert (BUCKET, f"jobs/{job.name}/EDIT_LOG.md") in s3.objects


def test_a_local_run_is_cancelled_when_stop_is_pressed():
    cancelled = []

    async def editor():
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise
        return {"ok": True}

    asks = iter([False, True])
    summary = asyncio.run(queue.run_stoppable(editor(), lambda: next(asks), echo=lambda m: None, every=0.01))
    assert summary == {"ok": False, "stopped": True, "error": "stopped by the user"} and cancelled == [True]


def test_a_local_run_that_finishes_is_returned():
    async def editor():
        return {"ok": True}
    assert asyncio.run(queue.run_stoppable(editor(), lambda: False, every=0.01)) == {"ok": True}


def test_sigterm_becomes_a_clean_exit_so_the_folder_goes_back():
    with pytest.raises(SystemExit) as exc:
        task._on_sigterm(signal.SIGTERM, None)
    assert exc.value.code == 143


def test_task_saves_the_folder_when_stopped(tmp_path: Path):
    from tests.test_worker_task import _seed_job
    from tests.test_worker_task import _settings as task_settings
    s3 = FakeS3()
    job_id = _seed_job(s3)

    async def agent(settings, job: Path, *, echo=print):
        (job / "EDIT_LOG.md").write_text("scene 3 of 7", encoding="utf-8")
        raise SystemExit(143)                                  # what SIGTERM turns into

    with pytest.raises(SystemExit):
        task.run(job_id, settings=task_settings(tmp_path), s3=s3, agent=agent, echo=lambda m: None)
    assert s3.objects[("jobs-bucket", f"jobs/{job_id}/EDIT_LOG.md")] == b"scene 3 of 7"
    log = s3.objects[("jobs-bucket", f"jobs/{job_id}/events.jsonl")].decode()
    assert "task stopped (Stop pressed or time limit)" in log
