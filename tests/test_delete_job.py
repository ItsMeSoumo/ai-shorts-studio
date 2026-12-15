"""Delete a short: a finished or stopped short goes with its folder; one still being made must be stopped first."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import jobs
from app.api.main import create_app
from app.db import Job, init_db, make_engine


@pytest.fixture
def sessions(studio):
    return init_db(make_engine(studio.db_url))


def test_a_stopped_short_is_deleted_with_its_folder(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        jobs.request_stop(s, job.id)
        folder = jobs.job_dir(studio, job)
        assert folder.is_dir()
        jobs.delete(s, studio, job.id)
        assert s.get(Job, job.id) is None
    assert not folder.exists()


def test_a_short_being_made_is_not_deleted(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        with pytest.raises(jobs.JobError):
            jobs.delete(s, studio, job.id)
        assert s.get(Job, job.id) is not None


def test_delete_api(studio, sessions, clip):
    client = TestClient(create_app(studio))
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
    assert client.delete(f"/api/jobs/{job.id}").status_code == 409          # queued: stop first
    client.post(f"/api/jobs/{job.id}/stop")
    assert client.delete(f"/api/jobs/{job.id}").status_code == 204
    assert client.get(f"/api/jobs/{job.id}").status_code == 404
    assert client.delete("/api/jobs/nope").status_code == 404
