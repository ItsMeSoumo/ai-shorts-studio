"""ADR-0018 §3: marketing adds references from Drive; the worker downloads them into the reference library."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from app import references, style_store
from app.api.main import create_app
from app.config import Settings
from app.db import ReferenceLib, init_db, make_engine
from app.worker import queue


@pytest.fixture
def settings(studio, tmp_path):
    return Settings(**{**studio.model_dump(), "references_dir": tmp_path / "library"})


@pytest.fixture
def sessions(settings):
    return init_db(make_engine(settings.db_url))


def test_add_download_and_list_a_reference(settings, sessions, drive):
    client = TestClient(create_app(settings, drive=drive))
    link = drive.add("FILEID_ref1_reference_0001", name="Great short.mp4", duration=48.0)
    r = client.post("/api/references", json={"link": link, "title": "B-roll heavy explainer",
                                             "notes": "constant visuals", "author": "Priya"})
    assert r.status_code == 201, r.text
    ref = r.json()
    assert ref["status"] == "queued" and ref["id"].startswith("app-b-roll-heavy-explainer-")

    with sessions() as s:
        claimed = references.claim_next(s)
        assert claimed.id == ref["id"] and claimed.status == "downloading"
        assert references.claim_next(s) is None
    references.fetch(settings, sessions, ref["id"], drive=drive)

    got = client.get(f"/api/references/{ref['id']}").json()
    assert got["status"] == "ready" and got["video"] == "ref.mp4" and got["error"] is None
    folder = settings.reference_library / ref["id"]
    assert (folder / "ref.mp4").is_file() and not (folder / "ref.mp4.part").exists()
    assert "constant visuals" in (folder / "source.yaml").read_text(encoding="utf-8")
    assert client.get(f"/api/references/{ref['id']}/files/ref.mp4").status_code == 200
    for bad in ("source.yaml", "..%2Ft.db", "nope.mp4"):
        assert client.get(f"/api/references/{ref['id']}/files/{bad}").status_code == 404
    assert [x["id"] for x in client.get("/api/references").json()] == [ref["id"]]


def test_bad_links_and_long_videos_are_refused(settings, drive):
    client = TestClient(create_app(settings, drive=drive))
    assert client.post("/api/references", json={"link": "https://example.com/x"}).status_code == 400
    long = drive.add("FILEID_long1_reference_0001", duration=40 * 60.0)
    r = client.post("/api/references", json={"link": long})
    assert r.status_code == 400 and "under 15 min" in r.json()["detail"]


def test_a_failed_download_is_recorded(settings, sessions, drive):
    link = drive.add("FILEID_ref2_reference_0001")
    client = TestClient(create_app(settings, drive=drive))
    ref_id = client.post("/api/references", json={"link": link}).json()["id"]
    drive.files.clear()                       # the file disappears from Drive before the worker gets to it
    references.fetch(settings, sessions, ref_id, drive=drive)
    got = client.get(f"/api/references/{ref_id}").json()
    assert got["status"] == "failed" and "KeyError" in got["error"]


def test_the_worker_lane_downloads_references_first(settings, sessions, drive, monkeypatch):
    link = drive.add("FILEID_ref3_reference_0001")
    client = TestClient(create_app(settings, drive=drive))
    ref_id = client.post("/api/references", json={"link": link}).json()["id"]
    monkeypatch.setattr(references, "make_drive", lambda _settings: drive)
    assert asyncio.run(queue.run_one_source(settings, sessions)) is True
    with sessions() as s:
        assert s.get(ReferenceLib, ref_id).status == "ready"


def test_interrupted_downloads_restart(settings, sessions, drive):
    with sessions() as s:
        s.add(ReferenceLib(id="r1", title="t", drive_json="{}", status="downloading"))
        s.commit()
        assert references.recover_interrupted(s) == 1
        assert s.get(ReferenceLib, "r1").status == "queued"


def test_a_reference_used_by_a_style_cannot_be_deleted(settings, sessions, drive):
    link = drive.add("FILEID_ref4_reference_0001")
    client = TestClient(create_app(settings, drive=drive))
    ref_id = client.post("/api/references", json={"link": link}).json()["id"]
    references.fetch(settings, sessions, ref_id, drive=drive)
    with sessions() as s:
        style_store.save_version(s, settings.root, "trained-one", "Trained",
                                 f"---\nid: x\nname: x\nreference: [{ref_id}]\n---\n# r\n", reference_id=ref_id)
    r = client.delete(f"/api/references/{ref_id}")
    assert r.status_code == 409 and "trained-one" in r.json()["detail"]


def test_delete_removes_the_files(settings, sessions, drive):
    link = drive.add("FILEID_ref5_reference_0001")
    client = TestClient(create_app(settings, drive=drive))
    ref_id = client.post("/api/references", json={"link": link}).json()["id"]
    references.fetch(settings, sessions, ref_id, drive=drive)
    assert client.delete(f"/api/references/{ref_id}").status_code == 204
    assert not (settings.reference_library / ref_id).exists()
    assert client.get(f"/api/references/{ref_id}").status_code == 404


def test_upload_to_s3_only_on_ecs(settings, tmp_path):
    class S3:
        def __init__(self):
            self.put = []

        def list_objects_v2(self, **kw):
            return {"Contents": []}

        def get_paginator(self, _name):
            outer = self

            class P:
                def paginate(self, **kw):
                    return [{"Contents": []}]
            return P() if outer else None

        def upload_file(self, src, bucket, key, **kw):
            self.put.append((bucket, key))

    (settings.reference_library / "r9").mkdir(parents=True)
    (settings.reference_library / "r9" / "ref.mp4").write_bytes(b"x")
    s3 = S3()
    assert references.upload(settings, "r9", s3) == []
    ecs = Settings(**{**settings.model_dump(), "worker_target": "ecs", "jobs_bucket": "b"})
    assert references.upload(ecs, "r9", s3) == ["references/r9/ref.mp4"]
    assert s3.put == [("b", "references/r9/ref.mp4")]


def test_a_style_can_show_an_app_reference(settings, sessions, drive):
    """reference_info falls back to the library folder for source.yaml (references added in the app)."""
    from app.styles import reference_info
    link = drive.add("FILEID_ref6_reference_0001")
    client = TestClient(create_app(settings, drive=drive))
    ref_id = client.post("/api/references", json={"link": link, "title": "Nice one"}).json()["id"]
    references.fetch(settings, sessions, ref_id, drive=drive)
    info = reference_info(settings, ref_id)
    assert info["title"] == "Nice one" and info["video"] == "ref.mp4" and info["available"]
