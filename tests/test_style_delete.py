"""Marketing deletes a style for good (ADR-0018). Default styles are protected; a busy style cannot go."""
import pytest
from fastapi.testclient import TestClient

from app import jobs
from app.api.main import create_app
from app.db import JobStatus, init_db, make_engine


@pytest.fixture
def client(studio):
    return TestClient(create_app(studio))


def _ids(client):
    return [s["id"] for s in client.get("/api/styles").json()]


def _new_approved(client, sid="split-broll"):
    d = client.post("/api/styles", json={"style_id": sid, "name": "Split B-roll"}).json()
    client.post(f"/api/style-versions/{d['id']}/approve", json={})
    return d


def test_a_style_made_in_the_app_is_deleted_with_all_its_versions(client, studio):
    d = _new_approved(client)
    assert "split-broll" in _ids(client)
    assert client.delete("/api/styles/split-broll").status_code == 204
    assert "split-broll" not in _ids(client)
    assert client.get("/api/styles/split-broll").status_code == 404
    assert client.get(f"/api/style-versions/{d['id']}").status_code == 404
    assert client.delete("/api/styles/split-broll").status_code == 404
    # the id is free again
    assert client.post("/api/styles", json={"style_id": "split-broll", "name": "Again"}).status_code == 201


def test_a_git_style_is_hidden_everywhere_and_cannot_be_used(client, studio, clip):
    assert "kinetic-story" in _ids(client)
    assert client.delete("/api/styles/kinetic-story").status_code == 204
    assert "kinetic-story" not in _ids(client)
    assert client.get("/api/styles/kinetic-story").status_code == 404
    assert client.get("/api/styles/kinetic-story/text").status_code == 404
    assert client.post("/api/styles", json={"style_id": "kinetic-story"}).status_code == 409
    sessions = init_db(make_engine(studio.db_url))
    with sessions() as s, pytest.raises(jobs.JobError, match="deleted"):
        jobs.create(s, studio, clip, "kinetic-story", "test")


@pytest.mark.parametrize("sid", ["explainer", "open", "auto"])
def test_default_styles_cannot_be_deleted(client, sid):
    assert client.delete(f"/api/styles/{sid}").status_code == 409


def test_a_style_in_use_by_a_waiting_job_cannot_be_deleted(client, studio, clip):
    _new_approved(client)
    sessions = init_db(make_engine(studio.db_url))
    with sessions() as s:
        job = jobs.create(s, studio, clip, "split-broll", "test")
    r = client.delete("/api/styles/split-broll")
    assert r.status_code == 409 and job.id in r.json()["detail"]
    with sessions() as s:
        s.get(type(job), job.id).status = JobStatus.DONE
        s.commit()
    assert client.delete("/api/styles/split-broll").status_code == 204
    # the finished job keeps its own copy of the rules
    assert "id: split-broll" in (jobs.job_dir(studio, job) / "input" / "style.md").read_text(encoding="utf-8")


def test_unknown_style_is_404(client):
    assert client.delete("/api/styles/no-such-style").status_code == 404
