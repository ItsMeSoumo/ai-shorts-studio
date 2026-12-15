"""ADR-0018 §7: one style from several references, each with what to take from it."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import jobs, references, styles, train
from app.api.main import create_app
from app.config import Settings
from app.db import ReferenceLib, init_db, make_engine

DRAFT = (Path(__file__).parent / "data" / "study_style_draft.md").read_text(encoding="utf-8")


@pytest.fixture
def settings(studio, tmp_path):
    return Settings(**{**studio.model_dump(), "references_dir": tmp_path / "library"})


@pytest.fixture
def refs(settings):
    sessions = init_db(make_engine(settings.db_url))
    with sessions() as s:
        for rid, title in (("opus_split_maps", "Split maps"), ("opus_wood_serif", "Wood serif"),
                           ("opus_fast_paper", "Fast paper")):
            folder = settings.reference_library / rid
            folder.mkdir(parents=True)
            (folder / "ref.mp4").write_bytes(rid.encode())
            s.add(ReferenceLib(id=rid, title=title, drive_json="{}", status="ready"))
        s.commit()
    return sessions


def test_a_combination_study_carries_every_reference_and_its_note(settings, refs):
    client = TestClient(create_app(settings))
    r = client.post("/api/train/studies", json={
        "references": [{"reference_id": "opus_split_maps", "notes": "split screen 90% of the time"},
                       {"reference_id": "opus_wood_serif", "notes": ""}],
        "notes": "calm, clean", "title": "Split + wood", "author": "Priya"})
    assert r.status_code == 201, r.text
    job = r.json()
    folder = settings.root / "jobs" / job["id"]
    assert (folder / "input" / "refs" / "opus_split_maps.mp4").read_bytes() == b"opus_split_maps"
    brief = (folder / "brief.md").read_text(encoding="utf-8")
    assert "- kind: study" in brief and "mode: combine (2 references" in brief
    assert "split screen 90% of the time" in brief and "take its main style" in brief and "calm, clean" in brief
    assert job["clip_name"] == "Split + wood"

    got = client.get(f"/api/train/studies/{job['id']}").json()
    assert [x["id"] for x in got["references"]] == ["opus_split_maps", "opus_wood_serif"]

    with refs() as s:                       # the analyst finishes; marketing keeps the rules and saves a draft
        j = s.get(jobs.Job, job["id"])
        (folder / "out" / "STYLE_DRAFT.md").write_text(DRAFT, encoding="utf-8")
        (folder / "out" / "MOTION").mkdir(parents=True)
        (folder / "out" / "MOTION" / "opus_split_maps.md").write_text("# split maps, frame by frame", encoding="utf-8")
        (folder / "RESULT.json").write_text(json.dumps({"status": "done", "kind": "study"}), encoding="utf-8")
        jobs.finish(s, settings, j, {"ok": True})
        assert train.after_study(s, settings, j) == ["opus_split_maps/MOTION.md"]
        # each reference gets its own scene-by-scene study; one with none written keeps what it had
        assert (settings.reference_library / "opus_split_maps" / "MOTION.md").read_text(encoding="utf-8") \
            == "# split maps, frame by frame"
        assert not (settings.reference_library / "opus_wood_serif" / "MOTION.md").exists()
        sections = train.parse_draft(DRAFT)["sections"]
        v = train.save_reviewed(s, settings, job["id"], "split-wood", "Split wood", sections)
        head = styles._split(v.text)[0]
        assert styles.reference_ids(head) == ["opus_split_maps", "opus_wood_serif"]
        assert v.reference_id == "opus_split_maps,opus_wood_serif"
        assert references.used_by(s, "opus_wood_serif") == ["split-wood"]
        assert references.used_by(s, "opus_fast_paper") == []
        assert not (settings.reference_library / "opus_split_maps" / "BREAKDOWN.md").exists()   # not one ref's


def test_combination_limits(settings, refs):
    client = TestClient(create_app(settings))
    one = client.post("/api/train/studies", json={"references": [{"reference_id": "opus_split_maps"}]})
    assert one.status_code == 409 and "at least two" in one.json()["detail"]
    dup = client.post("/api/train/studies", json={"references": [{"reference_id": "opus_split_maps"}] * 2})
    assert dup.status_code == 409
    many = client.post("/api/train/studies", json={"references": [{"reference_id": f"r{i}"} for i in range(7)]})
    assert many.status_code == 409 and "at most 6" in many.json()["detail"]
    missing = client.post("/api/train/studies", json={"references": [{"reference_id": "opus_split_maps"},
                                                                      {"reference_id": "nope"}]})
    assert missing.status_code == 404
    ok = client.post("/api/train/studies", json={"references": [{"reference_id": "opus_split_maps"},
                                                                {"reference_id": "opus_fast_paper"}]})
    assert ok.status_code == 201
    busy = client.post("/api/train/studies", json={"references": [{"reference_id": "opus_wood_serif"},
                                                                  {"reference_id": "opus_fast_paper"}]})
    assert busy.status_code == 409 and "already running" in busy.json()["detail"]


def test_reference_ids_reads_one_or_a_list():
    assert styles.reference_ids({"reference": "references/ishan/"}) == ["ishan"]
    assert styles.reference_ids({"reference": ["a", "b/"]}) == ["a", "b"]
    assert styles.reference_ids({"reference": "none"}) == [] and styles.reference_id({"reference": ["a", "b"]}) == "a"
