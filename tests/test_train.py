"""ADR-0018 §4: Train - study a reference, review its draft rule by rule, test it on a clip, approve it."""
import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import jobs, references, style_store, train
from app.api.main import create_app
from app.config import Settings
from app.db import Job, JobStatus, ReferenceLib, init_db, make_engine
from app.worker import queue

DRAFT = (Path(__file__).parent / "data" / "study_style_draft.md").read_text(encoding="utf-8")


@pytest.fixture
def settings(studio, tmp_path):
    return Settings(**{**studio.model_dump(), "references_dir": tmp_path / "library"})


@pytest.fixture
def sessions(settings):
    return init_db(make_engine(settings.db_url))


@pytest.fixture
def ready_ref(settings, sessions):
    folder = settings.reference_library / "app-nice-ref-abc123"
    folder.mkdir(parents=True)
    (folder / "ref.mp4").write_bytes(b"\x00" * 512)
    with sessions() as s:
        s.add(ReferenceLib(id="app-nice-ref-abc123", title="Nice ref", notes="more B-roll", drive_json="{}",
                           status="ready"))
        s.commit()
    return "app-nice-ref-abc123"


def _finish_study(settings, s, job):
    folder = jobs.job_dir(settings, job)
    (folder / "out" / "STYLE_DRAFT.md").write_text(DRAFT, encoding="utf-8")
    (folder / "out" / "BREAKDOWN.md").write_text("# Breakdown\n36 shots", encoding="utf-8")
    (folder / "out" / "MOTION.md").write_text("# motion study\n## (b) Scenes", encoding="utf-8")
    (folder / "study" / "contact_sheet.jpg").write_bytes(b"jpg")
    (folder / "RESULT.json").write_text(json.dumps({"status": "needs_human", "kind": "study",
                                                    "conflicts": [{"topic": "split share"}]}), encoding="utf-8")
    jobs.finish(s, settings, job, {"ok": True})
    train.after_study(s, settings, job)


def test_parse_draft_splits_rules_and_keeps_blocks_whole():
    d = train.parse_draft(DRAFT)
    assert d["header"]["id"] == "draft-study-mkt1"
    titles = [sec["title"] for sec in d["sections"]]
    assert titles[0] == "" and "1. Story" in titles and "2. Look" in titles
    story = next(sec for sec in d["sections"] if sec["title"] == "1. Story")
    assert len(story["rules"]) == 4 and story["rules"][1].startswith("- **Show every concrete noun.**")
    assert "\n  thing, landing" in story["rules"][1]                           # continuation lines stay in the rule
    look = next(sec for sec in d["sections"] if sec["title"] == "2. Look")
    assert look["rules"][0].startswith("| Element") and look["rules"][0].count("\n") >= 5   # one table, one rule
    fences = [r for sec in d["sections"] for r in sec["rules"] if r.startswith("```")]
    assert fences and all(r.rstrip().endswith("```") for r in fences)          # fenced blocks stay whole


def test_build_style_round_trip_keeps_every_rule():
    d = train.parse_draft(DRAFT)
    head = DRAFT[:DRAFT.index("\n---\n", 4) + 5]
    again = train.parse_draft(train.build_style(head, d["sections"]))
    assert again["sections"] == d["sections"]


def test_study_lifecycle_review_and_save(settings, sessions, ready_ref, clip):
    with sessions() as s:
        study = train.start_study(s, settings, ready_ref, author="Priya")
        assert study.kind == "study" and "more B-roll" in (jobs.job_dir(settings, study) / "brief.md").read_text(
            encoding="utf-8")
        assert run_kind(settings, study) == "study"
        with pytest.raises(train.TrainError, match="already running"):
            train.start_study(s, settings, ready_ref)
        _finish_study(settings, s, study)
        assert study.status == JobStatus.NEEDS_HUMAN
        ref_dir = settings.reference_library / ready_ref
        assert (ref_dir / "BREAKDOWN.md").is_file() and (ref_dir / "contact_sheet.jpg").is_file()

        sections = train.parse_draft(DRAFT)["sections"]
        story = next(sec for sec in sections if sec["title"] == "1. Story")
        story["rules"] = [story["rules"][0], "- presenter small in the bottom corner (edited by marketing)"]
        sections = [sec for sec in sections if sec["title"] != "2. Look"]            # drop a whole section
        v = train.save_reviewed(s, settings, study.id, "split-broll", "Split B-roll", sections,
                                author="Priya", note="first try")
        assert v.status == "approved" and v.active and v.reference_id == ready_ref and v.study_job_id == study.id
        assert v.origin == "train" and style_store.active(s, "split-broll").id == v.id
        assert f"reference: {ready_ref}" in v.text and "id: split-broll" in v.text and "status: approved" in v.text
        assert "(edited by marketing)" in v.text and "## 2. Look" not in v.text and "Show every concrete" not in v.text

        made = jobs.create(s, settings, clip, "split-broll")                     # usable at once
        snap = (jobs.job_dir(settings, made) / "input" / "style.md").read_text(encoding="utf-8")
        assert "(edited by marketing)" in snap and made.style_version == v.id


def run_kind(settings, job):
    from app.worker.run_job import job_kind
    return job_kind(jobs.job_dir(settings, job))


def test_a_study_needs_a_ready_reference(settings, sessions):
    with sessions() as s:
        s.add(ReferenceLib(id="r-q", title="t", drive_json="{}", status="queued"))
        s.commit()
        with pytest.raises(train.TrainError, match="not downloaded"):
            train.start_study(s, settings, "r-q")
        with pytest.raises(KeyError):
            train.start_study(s, settings, "missing")


def test_keep_at_least_one_rule(settings, sessions, ready_ref):
    with sessions() as s:
        study = train.start_study(s, settings, ready_ref)
        _finish_study(settings, s, study)
        with pytest.raises(train.TrainError, match="at least one rule"):
            train.save_reviewed(s, settings, study.id, "empty-one", "Empty", [{"title": "x", "rules": [" "]}])


def test_the_api_flow_and_studies_stay_off_the_shorts_list(settings, sessions, ready_ref, clip):
    client = TestClient(create_app(settings))
    r = client.post("/api/train/studies", json={"reference_id": ready_ref})
    assert r.status_code == 201, r.text
    study_id = r.json()["id"]
    assert study_id not in [j["id"] for j in client.get("/api/jobs").json()]
    with sessions() as s:
        _finish_study(settings, s, s.get(Job, study_id))
    got = client.get(f"/api/train/studies/{study_id}").json()
    assert got["reference_id"] == ready_ref and got["breakdown"].startswith("# Breakdown")
    assert got["result"]["conflicts"] == [{"topic": "split share"}] and got["draft"]["sections"]

    r = client.post(f"/api/train/studies/{study_id}/save",
                    json={"style_id": "split-broll", "name": "Split B-roll", "sections": got["draft"]["sections"]})
    assert r.status_code == 201, r.text
    vid = r.json()["id"]
    assert "drafts" not in client.get("/api/train").json()
    assert [x["id"] for x in client.get(f"/api/train/studies/{study_id}").json()["saved"]] == [vid]
    assert "split-broll" in [x["id"] for x in client.get("/api/styles").json()]
    assert client.get("/api/train/studies/nope").status_code == 404


def test_the_worker_copies_study_results_after_finishing(settings, sessions, ready_ref, monkeypatch):
    with sessions() as s:
        study = train.start_study(s, settings, ready_ref)
        folder = jobs.job_dir(settings, study)

    async def fake_agent(_settings, job_folder, echo=print):
        (job_folder / "out" / "BREAKDOWN.md").write_text("# B", encoding="utf-8")
        (job_folder / "RESULT.json").write_text(json.dumps({"status": "done", "kind": "study"}), encoding="utf-8")
        return {"ok": True}

    monkeypatch.setattr(queue, "run_agent", fake_agent)
    monkeypatch.setattr(queue, "limit_pause", lambda _s: None)
    assert asyncio.run(queue.run_one(settings, sessions)) is True
    assert (settings.reference_library / ready_ref / "BREAKDOWN.md").read_text(encoding="utf-8") == "# B"
    assert folder.is_dir()


def test_references_list_shows_the_breakdown_after_a_study(settings, sessions, ready_ref):
    with sessions() as s:
        study = train.start_study(s, settings, ready_ref)
        _finish_study(settings, s, study)
        d = references.to_dict(s, settings, s.get(ReferenceLib, ready_ref), detail=True)
        assert d["texts"]["BREAKDOWN.md"].startswith("# Breakdown") and "contact_sheet.jpg" in d["images"]
        assert d["texts"]["MOTION.md"].startswith("# motion study")      # the scene-by-scene study (OpenMotion)


def test_the_study_runbook_follows_openmotion():
    """training/STUDY.md makes OpenMotion's reference method mandatory, not optional, and every path it names exists."""
    root = Path(__file__).resolve().parents[1]
    text = (root / "training" / "STUDY.md").read_text(encoding="utf-8")
    for needed in ("hyperframes measure cuts", "hyperframes measure events $R --map", "--range a,b",
                   "hyperframes measure curve", "hyperframes measure ink", "hyperframes measure look",
                   "hyperframes measure face", "every_nth_frame", "navigation only", "out/MOTION.md",
                   "out/MOTION/<id>.md"):
        assert needed in text, needed
    assert "Optional guidance" not in text
    for rel in ("third_party/openmotion/skills/openmotion-production/references/reference-video.md",
                "references/ishan_sharma_SN1pPQg-5PU/MOTION.md", "training/design/motion-tokens.md"):
        assert rel in text and (root / rel).is_file(), rel
