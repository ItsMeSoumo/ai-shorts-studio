"""ADR-0018 §8-9: a reference from a YouTube link, and no person's name anywhere."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import references, youtube
from app.api.main import create_app
from app.config import Settings
from app.db import ReferenceLib, StyleVersion, init_db, make_engine
from app.youtube import YouTubeError, YouTubeInfo

LINK = "https://youtube.com/shorts/mADs4AdRSwc?si=abc"


class FakeYouTube:
    def __init__(self, duration=39.0, fail=None):
        self.duration, self.fail, self.downloads = duration, fail, 0

    def probe(self, link):
        if self.fail:
            raise YouTubeError(self.fail)
        return YouTubeInfo(url=link, video_id="mADs4AdRSwc", title="Before You Sign vs After You Settle",
                           duration_s=self.duration)

    def download(self, link, dest: Path):
        self.downloads += 1
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"mp4")


@pytest.fixture
def settings(studio, tmp_path):
    return Settings(**{**studio.model_dump(), "references_dir": tmp_path / "library"})


def test_links_are_recognised():
    assert youtube.is_youtube(LINK) and youtube.is_youtube("https://www.youtube.com/watch?v=abc123")
    assert youtube.is_youtube("https://youtu.be/abc123")
    assert not youtube.is_youtube("https://drive.google.com/file/d/x/view")
    assert not youtube.is_youtube("https://youtube.com.evil.example/shorts/x")


def test_add_a_youtube_reference_and_download_it(settings):
    yt = FakeYouTube()
    client = TestClient(create_app(settings, youtube=yt))
    r = client.post("/api/references", json={"link": LINK, "notes": "the split screen", "author": "Priya"})
    assert r.status_code == 201, r.text
    ref = r.json()
    assert ref["status"] == "queued" and ref["title"] == "Before You Sign vs After You Settle"
    assert ref["url"] == LINK and "author" not in ref

    sessions = init_db(make_engine(settings.db_url))
    with sessions() as s:
        assert references.claim_next(s).id == ref["id"]
        assert s.get(ReferenceLib, ref["id"]).author == ""             # the name sent is never stored
    references.fetch(settings, sessions, ref["id"], youtube=yt)
    got = client.get(f"/api/references/{ref['id']}").json()
    assert got["status"] == "ready" and got["video"] == "ref.mp4" and yt.downloads == 1


def test_youtube_errors_are_one_clear_line(settings):
    client = TestClient(create_app(settings, youtube=FakeYouTube(duration=20 * 60)))
    r = client.post("/api/references", json={"link": LINK})
    assert r.status_code == 400 and "20 min long" in r.json()["detail"]
    client = TestClient(create_app(settings, youtube=FakeYouTube(fail="Video unavailable")))
    assert client.post("/api/references", json={"link": LINK}).json()["detail"] == "Video unavailable"


def test_a_blocked_download_is_recorded_on_the_reference(settings):
    class Blocked(FakeYouTube):
        def download(self, link, dest):
            raise YouTubeError(youtube._clean_error(Exception("ERROR: Sign in to confirm you're not a bot")))

    client = TestClient(create_app(settings, youtube=FakeYouTube()))
    ref = client.post("/api/references", json={"link": LINK}).json()
    sessions = init_db(make_engine(settings.db_url))
    references.fetch(settings, sessions, ref["id"], youtube=Blocked())
    got = client.get(f"/api/references/{ref['id']}").json()
    assert got["status"] == "failed" and "Google Drive" in got["error"]


def test_no_names_are_stored_or_returned_for_styles(settings):
    client = TestClient(create_app(settings))
    text = client.get("/api/styles/explainer/text").json()["text"]
    d = client.put("/api/styles/explainer/text", json={"text": text + "\nmore\n", "author": "Priya"}).json()
    assert "author" not in d
    sessions = init_db(make_engine(settings.db_url))
    with sessions() as s:
        assert {r.author for r in s.query(StyleVersion).all()} == {""}
