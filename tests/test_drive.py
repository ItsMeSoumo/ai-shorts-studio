"""Drive import (ADR-0007): links, clear errors, resumable download, one-clip path, delete."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from app import sources
from app.api.main import create_app
from app.clips import audio, pipeline
from app.db import Job, Source, init_db, make_engine
from app.drive import DriveError, DriveFile, GoogleDrive, check_video, parse_link


@pytest.mark.parametrize("link, expected", [
    ("https://drive.google.com/file/d/1AbCdEfGhIjKlMnOp/view?usp=sharing", ("file", "1AbCdEfGhIjKlMnOp")),
    ("https://drive.google.com/open?id=1AbCdEfGhIjKlMnOp", ("file", "1AbCdEfGhIjKlMnOp")),
    ("https://drive.google.com/uc?export=download&id=1AbCdEfGhIjKlMnOp", ("file", "1AbCdEfGhIjKlMnOp")),
    ("https://drive.google.com/drive/folders/1FoLdErIdXyZ123?usp=drive_link", ("folder", "1FoLdErIdXyZ123")),
    ("  1AbCdEfGhIjKlMnOp  ", ("file", "1AbCdEfGhIjKlMnOp")),
])
def test_parse_link(link, expected):
    assert parse_link(link) == expected


@pytest.mark.parametrize("link", ["", "https://youtube.com/watch?v=x", "https://docs.google.com/document/d/x/edit"])
def test_parse_link_rejects(link):
    with pytest.raises(DriveError):
        parse_link(link)


def vid(**kw):
    base = {"id": "1AbCdEfGhIjKlMnOp", "name": "a.mp4", "mime": "video/mp4", "size": 100, "can_download": True}
    return DriveFile(**{**base, **kw})


@pytest.mark.parametrize("f, words", [
    (vid(mime="application/pdf"), "not a video"),
    (vid(mime="application/vnd.google-apps.shortcut"), "shortcut"),
    (vid(can_download=False), "turned off downloads"),
    (vid(size=10**10), "the limit is"),
])
def test_check_video_explains_the_fix(f, words):
    with pytest.raises(DriveError, match=words):
        check_video(f, 8192 * 1024 * 1024)


class Res:
    def __init__(self, code, body=b"", js=None):
        self.status_code, self.body, self._js = code, body, js

    def json(self):
        return self._js

    def iter_content(self, n):
        yield from (self.body[i:i + n] for i in range(0, len(self.body), n))

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class DroppingIter(Res):
    """Sends part of the file, then the connection drops."""

    def iter_content(self, n):
        yield self.body[:6]
        raise ConnectionError("reset by peer")


class Http:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def get(self, url, **kw):
        self.calls.append(kw)
        return self.replies.pop(0)


def test_download_resumes_with_range_after_a_drop(tmp_path):
    data = b"0123456789ABCDEF"
    http = Http([DroppingIter(200, data), Res(206, data[6:])])
    gd = GoogleDrive(tmp_path / "k.json", session=http, sleep=lambda s: None)
    out = gd.download(vid(size=len(data)), tmp_path / "v.mp4")
    assert out.read_bytes() == data and not (tmp_path / "v.mp4.part").exists()
    assert http.calls[1]["headers"] == {"Range": "bytes=6-"}


def test_not_shared_names_the_service_account(tmp_path):
    gd = GoogleDrive(tmp_path / "k.json", session=Http([Res(404)]), sleep=lambda s: None)
    with pytest.raises(DriveError, match="Share it .Viewer. with service-account@"):
        gd.file("1AbCdEfGhIjKlMnOp")


@pytest.fixture
def env(studio, drive, monkeypatch):
    monkeypatch.setattr(audio, "probe", lambda p: {"duration": 45.0, "width": 1920, "height": 1080, "has_audio": True})
    return TestClient(create_app(studio, drive=drive)), init_db(make_engine(studio.db_url)), studio, drive


def run(studio, sessions, drive, sid):
    with sessions() as s:
        sources.claim_next(s)
    asyncio.run(pipeline.analyze(studio, sessions, sid, drive=drive))


def test_check_endpoint_and_errors(env):
    client, _, _, drive = env
    link = drive.add("1AbCdEfGhIjKlMnOp", name="presenter long.mp4")
    assert client.post("/api/drive/check", json={"link": link}).json()["name"] == "presenter long.mp4"
    r = client.post("/api/drive/check", json={"link": "https://drive.google.com/file/d/1NotSharedWithUs/view"})
    assert r.status_code == 400 and "robot@test" in r.json()["detail"]
    r = client.post("/api/drive/check", json={"link": "https://drive.google.com/drive/folders/1FoLdErIdXyZ123"})
    assert r.status_code == 400 and "folder" in r.json()["detail"]


def test_drive_not_configured_is_clear(studio):
    client = TestClient(create_app(studio))
    assert client.get("/api/drive/status").json()["configured"] is False
    r = client.post("/api/drive/check", json={"link": "https://drive.google.com/file/d/1AbCdEfGhIjKlMnOp/view"})
    assert r.status_code == 503 and "GOOGLE_SERVICE_ACCOUNT_FILE" in r.json()["detail"]


def test_single_clip_downloads_then_queues_one_job(env):
    client, sessions, studio, drive = env
    link = drive.add("1AbCdEfGhIjKlMnOp", name="clip one.mp4", duration=45.0)
    sid = client.post("/api/sources", json={"link": link, "finder": "single", "style": "explainer"}).json()["id"]
    run(studio, sessions, drive, sid)
    d = client.get(f"/api/sources/{sid}").json()
    assert d["status"] == "ready" and d["job_id"], d["error"]
    with sessions() as s:
        job = s.get(Job, d["job_id"])
        assert job.style == "explainer" and job.status == "queued"
    assert (studio.root / "jobs" / job.id / "input" / "clip one.mp4").is_file()
    assert not (sources.source_dir(studio, sid) / "input" / "clip one.mp4").exists()  # no second copy kept


def test_single_clip_refuses_a_long_video(env):
    client, _, _, drive = env
    link = drive.add("1AbCdEfGhIjKlMnOp", duration=1500.0)
    r = client.post("/api/sources", json={"link": link, "finder": "single"})
    assert r.status_code == 400 and "Long video" in r.json()["detail"]


def test_delete_removes_files_and_stops_work(env):
    client, sessions, studio, drive = env
    link = drive.add("1AbCdEfGhIjKlMnOp")
    sid = client.post("/api/sources", json={"link": link, "finder": "manual"}).json()["id"]
    folder = sources.source_dir(studio, sid)
    assert folder.is_dir()
    assert client.delete(f"/api/sources/{sid}").status_code == 204
    assert not folder.exists() and client.get(f"/api/sources/{sid}").status_code == 404
    assert client.delete(f"/api/sources/{sid}").status_code == 404

    # deleted while the worker downloads: the download stops and nothing is left behind
    sid = client.post("/api/sources", json={"link": link, "finder": "manual"}).json()["id"]
    with sessions() as s:
        sources.claim_next(s)
    with sessions() as s:
        s.delete(s.get(Source, sid))
        s.commit()
    asyncio.run(pipeline.analyze(studio, sessions, sid, drive=drive))
    assert not sources.source_dir(studio, sid).exists()


def test_delete_refused_while_cutting(env):
    client, sessions, _, drive = env
    sid = client.post("/api/sources", json={"link": drive.add("1AbCdEfGhIjKlMnOp"), "finder": "manual"}).json()["id"]
    with sessions() as s:
        s.get(Source, sid).status = "cutting"
        s.commit()
    assert client.delete(f"/api/sources/{sid}").status_code == 409
