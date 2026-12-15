import json

import pytest
from fastapi.testclient import TestClient

from app import jobs
from app.api.main import create_app
from app.api.progress import progress_item
from app.db import init_db, make_engine


@pytest.fixture
def client(studio):
    app = create_app(studio)
    app.state.studio = studio
    return TestClient(app)


class _Up:
    """Jobs are created by the Drive flow now (tests/test_sources.py); here a job is made directly."""

    def __init__(self, job_id: str):
        self._id = job_id

    def json(self):
        return {"id": self._id}


def upload(client, style="explainer"):
    studio = client.app.state.studio
    src = studio.root / "src_clip"
    src.mkdir(exist_ok=True)
    (src / "clip.mp4").write_bytes(b"\x00" * 2048)
    sessions = init_db(make_engine(studio.db_url))
    with sessions() as s:
        return _Up(jobs.create(s, studio, src / "clip.mp4", style).id)


def test_health_and_styles(client):
    assert client.get("/healthz").json() == {"ok": True}
    assert [s["id"] for s in client.get("/api/styles").json()] == ["explainer", "kinetic-story"]


def test_upload_endpoint_is_gone(client):
    """Videos come in only as Drive links (ADR-0007): there is no file upload anywhere."""
    assert client.post("/api/jobs", files={"file": ("c.mp4", b"x", "video/mp4")}).status_code == 405
    r = client.post("/api/sources", files={"file": ("c.mp4", b"x", "video/mp4")})
    assert r.status_code == 422


def test_job_listed(client):
    job_id = upload(client).json()["id"]
    assert client.get("/api/jobs").json()[0]["id"] == job_id


def test_files_only_from_out_and_qa(client, studio):
    job_id = upload(client).json()["id"]
    folder = studio.root / "jobs" / job_id
    (folder / "out" / "short_v1.mp4").write_bytes(b"video")
    (folder / "qa" / "VERIFY.md").write_text("score 9.5", encoding="utf-8")
    assert client.get(f"/api/jobs/{job_id}/files/out/short_v1.mp4").content == b"video"
    detail = client.get(f"/api/jobs/{job_id}").json()
    assert "out/short_v1.mp4" in detail["files"] and detail["texts"]["qa/VERIFY.md"] == "score 9.5"
    for bad in ("brief.md", "input/clip.mp4", "../../t.db", "out/../brief.md"):
        assert client.get(f"/api/jobs/{job_id}/files/{bad}").status_code == 404


def test_snapshots_listed_and_served(client, studio):
    job_id = upload(client).json()["id"]
    snaps = studio.root / "jobs" / job_id / "qa" / "snapshots"
    snaps.mkdir(parents=True)
    for name in ("frame-01-at-3s.png", "contact-sheet-2.jpg", "contact-sheet-1.jpg", "notes.txt"):
        (snaps / name).write_bytes(b"img")
    detail = client.get(f"/api/jobs/{job_id}").json()
    assert detail["snapshots"] == ["qa/snapshots/contact-sheet-1.jpg", "qa/snapshots/contact-sheet-2.jpg",
                                   "qa/snapshots/frame-01-at-3s.png"]
    assert client.get(f"/api/jobs/{job_id}/files/qa/snapshots/contact-sheet-1.jpg").content == b"img"


def test_snapshots_empty_without_gate(client):
    job_id = upload(client).json()["id"]
    assert client.get(f"/api/jobs/{job_id}").json()["snapshots"] == []


def test_review_endpoint(client, studio):
    job_id = upload(client).json()["id"]
    assert client.post(f"/api/jobs/{job_id}/review", json={"decision": "approve"}).status_code == 409
    sessions = init_db(make_engine(studio.db_url))
    with sessions() as s:
        job = jobs.claim_next(s)
        (jobs.job_dir(studio, job) / "RESULT.json").write_text(json.dumps({"status": "done"}), encoding="utf-8")
        jobs.finish(s, studio, job, {"ok": True})
    r = client.post(f"/api/jobs/{job_id}/review", json={"decision": "approve", "note": "ship it"})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert client.post("/api/jobs/nope/review", json={"decision": "approve"}).status_code == 404


def test_events_stream_replays_and_ends(client, studio):
    job_id = upload(client).json()["id"]
    sessions = init_db(make_engine(studio.db_url))
    with sessions() as s:
        job = jobs.claim_next(s)
        log = jobs.job_dir(studio, job) / "events.jsonl"
        lines = [
            {"ts": "t1", "type": "run_start"},
            {"ts": "t2", "type": "AssistantMessage",
             "message": {"content": [{"_type": "TextBlock", "text": "Reading the brief"}]}},
            {"ts": "t3", "type": "guard_deny", "reason": "outside the job folder"},
        ]
        log.write_bytes(("\r\n".join(json.dumps(x) for x in lines) + "\r\n").encode())  # Windows line endings
        jobs.finish(s, studio, job, {"ok": False, "error": "stopped"})
    body = client.get(f"/api/jobs/{job_id}/events").text
    assert "Reading the brief" in body and "blocked: outside the job folder" in body
    assert body.rstrip().endswith('{"status": "failed"}')


def test_ui_served_when_built_and_api_still_wins(studio):
    dist = studio.root / "web" / "dist"
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("<div id=root></div>", encoding="utf-8")
    c = TestClient(create_app(studio))
    assert "id=root" in c.get("/").text
    assert c.get("/healthz").json() == {"ok": True}
    assert c.get("/api/styles").status_code == 200


def test_no_ui_mount_without_build(client):
    assert client.get("/").status_code == 404


def test_progress_item_hides_tool_output_and_allowed_limits():
    tool = {"type": "AssistantMessage", "message": {"content": [
        {"_type": "ToolUseBlock", "name": "Bash", "input": {"command": "ffprobe a.mp4\nsecond line"}}]}}
    assert progress_item(json.dumps(tool))["text"] == "Bash ffprobe a.mp4"
    ok_limit = {"type": "RateLimitEvent", "message": {"rate_limit_info": {"status": "allowed"}}}
    assert progress_item(json.dumps(ok_limit)) is None
    assert progress_item(json.dumps({"type": "UserMessage", "message": {"content": "tool output"}})) is None
    assert progress_item("not json") is None
