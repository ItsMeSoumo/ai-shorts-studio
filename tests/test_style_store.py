"""ADR-0026: a style edit in the app is live at once (no drafts, no house instructions); jobs keep their snapshot;
revise uses the live style."""
import json

import pytest
from fastapi.testclient import TestClient

from app import jobs, style_store
from app.api.main import create_app
from app.db import JobStatus, StyleVersion, init_db, make_engine


@pytest.fixture
def sessions(studio):
    return init_db(make_engine(studio.db_url))


def _brief(studio, job):
    return (jobs.job_dir(studio, job) / "brief.md").read_text(encoding="utf-8")


def _style(studio, job):
    return (jobs.job_dir(studio, job) / "input" / "style.md").read_text(encoding="utf-8")


def _edit(studio, s, rule: str):
    """Add one rule to the live explainer text and save it."""
    text = style_store.resolve(s, studio.root, "explainer").text.rstrip() + f"\n\n- {rule}\n"
    return style_store.save_edit(s, studio.root, "explainer", text)


def test_a_job_snapshots_the_git_style_when_no_version_exists(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        folder = jobs.job_dir(studio, job)
        assert (folder / "input" / "style.md").read_text(encoding="utf-8") == \
            (studio.root / "training" / "styles" / "explainer.md").read_text(encoding="utf-8")
        assert "- style file: input/style.md (the git file" in _brief(studio, job)
        assert "House instructions" not in _brief(studio, job)
        assert job.style_version is None and job.kind == "edit"


def test_an_edit_is_live_at_once(studio, sessions, clip):
    with sessions() as s:
        v1 = _edit(studio, s, "Less presenter.")
        assert (v1.version, v1.active, v1.status, v1.origin) == (1, True, "approved", "edit")
        assert "status: approved" in v1.text
        job = jobs.create(s, studio, clip, "explainer", notes="Hook on the deposit line")
        assert "Less presenter." in _style(studio, job) and job.style_version == v1.id
        assert "## Notes\nHook on the deposit line" in _brief(studio, job) and "(version 1;" in _brief(studio, job)
        assert "Less presenter." in _style(studio, jobs.create(s, studio, clip, "auto"))    # auto means explainer

        v2 = _edit(studio, s, "Music bed under the voice.")
        assert v2.version == 2 and v2.active and not s.get(StyleVersion, v1.id).active    # v1 stays as history
        with pytest.raises(style_store.StyleError, match="did not change"):
            style_store.save_edit(s, studio.root, "explainer", v2.text)


def test_a_running_job_keeps_its_snapshot(studio, sessions, clip):
    with sessions() as s:
        _edit(studio, s, "Old rule.")
        job = jobs.create(s, studio, clip, "explainer")
        _edit(studio, s, "New rule.")
        assert "Old rule." in _style(studio, job) and "New rule." not in _style(studio, job)


def test_text_is_capped(studio, sessions, clip):
    with sessions() as s:
        with pytest.raises(jobs.JobError, match="under 2000"):
            jobs.create(s, studio, clip, "explainer", notes="x" * 2001)


def test_a_new_style_is_usable_at_once(studio, sessions, clip):
    with sessions() as s:
        v = style_store.save_version(s, studio.root, "broll-heavy", "B-roll heavy",
                                     "---\nid: x\nname: x\nstatus: draft\nreference: none\n---\n# Rules\n")
        assert v.status == "approved" and v.active and "id: broll-heavy" in v.text and "status: approved" in v.text
        assert jobs.create(s, studio, clip, "broll-heavy").style_version == v.id
        assert "broll-heavy" in [x["id"] for x in __import__("app.styles", fromlist=["x"]).list_styles(studio, s)]


def test_style_ids_are_checked(studio, sessions):
    with sessions() as s:
        for bad in ("auto", "Open Style", "a", ""):
            with pytest.raises(style_store.StyleError):
                style_store.save_version(s, studio.root, bad, "n", "---\nid: x\nname: x\n---\n")


def _finished(studio, s, job, status=JobStatus.DONE):
    folder = jobs.job_dir(studio, job)
    (folder / "EDIT_LOG.md").write_text("cut at 3 s, split screen 70 %", encoding="utf-8")
    (folder / "RESULT.json").write_text(json.dumps({"status": "done"}), encoding="utf-8")
    job.status = status
    s.commit()


def test_revise_makes_a_child_job_with_the_note_and_the_earlier_notes(studio, sessions, clip):
    with sessions() as s:
        old = jobs.create(s, studio, clip, "explainer", notes="first try")
        _finished(studio, s, old)
        new = jobs.revise(s, studio, old.id, "Less split screen, more B-roll")
        assert new.parent_id == old.id and new.status == JobStatus.QUEUED and new.notes == "first try"
        assert old.status == JobStatus.REJECTED and old.review_note == "Less split screen, more B-roll"
        folder = jobs.job_dir(studio, new)
        assert (folder / "input" / "previous" / "EDIT_LOG.md").read_text(encoding="utf-8").startswith("cut at 3 s")
        assert (folder / "input" / clip.name).is_file()
        brief = _brief(studio, new)
        assert f"## Revision of {old.id} (marketing)" in brief and "Less split screen, more B-roll" in brief
        assert "do not copy files from the earlier job" in brief


def test_revise_uses_the_live_style(studio, sessions, clip):
    with sessions() as s:
        _edit(studio, s, "Old rule.")
        old = jobs.create(s, studio, clip, "explainer")
        _finished(studio, s, old)
        _edit(studio, s, "New rule.")
        assert "New rule." in _style(studio, jobs.revise(s, studio, old.id, "shorter hook"))


def test_revise_refuses_running_jobs_and_empty_notes(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        with pytest.raises(jobs.JobError, match="still being made"):
            jobs.revise(s, studio, job.id, "x")
        _finished(studio, s, job)
        with pytest.raises(jobs.JobError, match="say what to change"):
            jobs.revise(s, studio, job.id, "  ")
        with pytest.raises(KeyError):
            jobs.revise(s, studio, "nope", "x")


def test_api_edit_shows_last_edited_and_revise(studio, clip):
    client = TestClient(create_app(studio))
    before = {x["id"]: x for x in client.get("/api/styles").json()}
    assert before["explainer"]["last_edited"] is None                       # the git file
    text = client.get("/api/styles/explainer/text").json()["text"] + "\n- Less presenter.\n"
    r = client.put("/api/styles/explainer/text", json={"text": text})
    assert r.status_code == 200 and r.json()["version"] == 1
    after = {x["id"]: x for x in client.get("/api/styles").json()}["explainer"]
    assert after["version"] == 1 and after["last_edited"] and "house" not in after
    live = client.get("/api/styles/explainer/text").json()["text"]
    assert client.put("/api/styles/explainer/text", json={"text": live}).status_code == 409    # unchanged
    for gone in ("/api/styles/explainer/versions", "/api/styles/explainer/house"):
        assert client.post(gone, json={}).status_code in (404, 405)

    sessions = init_db(make_engine(studio.db_url))
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        _finished(studio, s, job)
        job_id = job.id
    r = client.post(f"/api/jobs/{job_id}/revise", json={"note": "More B-roll"})
    assert r.status_code == 201 and r.json()["parent_id"] == job_id
    assert client.post(f"/api/jobs/{r.json()['id']}/revise", json={"note": "x"}).status_code == 409
    assert client.get(f"/api/jobs/{job_id}").json()["status"] == "rejected"
