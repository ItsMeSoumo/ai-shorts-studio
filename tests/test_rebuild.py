"""ADR-0023 §6: "Rebuild summary" rewrites a style's summary from its references' saved studies; saved live (ADR-0026).
No Claude here: the agent's output (out/STYLE_SUMMARY.md, RESULT.json) is written by the test."""
import json

import pytest
from fastapi.testclient import TestClient

from app import jobs, rebuild, style_store, train
from app.api.main import create_app
from app.config import Settings
from app.db import Job, JobStatus, init_db, make_engine
from app.worker.run_job import agent_prompt, job_kind, run_caps

STYLE = """---
id: explainer
name: Explainer
status: approved
best_for: testing
reference: ["ref_a", "ref_b"]
reference_use: {"ref_a": {"take": "card colours", "avoid": "fast zooms"}}
effects: [open]
---
# Style
## Look
Old rules.
"""


@pytest.fixture
def settings(studio, tmp_path):
    s = Settings(**{**studio.model_dump(), "references_dir": tmp_path / "library"})
    (s.root / "training" / "styles" / "explainer.md").write_text(STYLE, encoding="utf-8")
    for ref in ("ref_a", "ref_b", "ref_c"):
        (s.reference_library / ref).mkdir(parents=True)
        (s.reference_library / ref / "ref.mp4").write_bytes(b"x")
    return s


@pytest.fixture
def sessions(settings):
    return init_db(make_engine(settings.db_url))


@pytest.fixture
def client(settings, sessions):
    return TestClient(create_app(settings))


def study(settings, ref_id, name="MOTION.md", git=False):
    folder = (settings.root / "references" if git else settings.reference_library) / ref_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(f"# {ref_id} study\ncaption 64 px\n", encoding="utf-8")


def finish(sessions, settings, job_id, summary=None, status=JobStatus.DONE):
    """What the worker does when the agent ends: the result decides the status, then the summary is saved."""
    folder = settings.root / "jobs" / job_id
    if summary is not None:
        (folder / rebuild.SUMMARY).write_text(summary, encoding="utf-8")
    with sessions() as s:
        job = s.get(Job, job_id)
        job.status = status
        s.commit()
        v = rebuild.after_rebuild(s, settings, job)
        return (v.id if v else None), job.status, job.error


def test_refused_when_no_reference_has_a_study(client):
    r = client.post("/api/styles/explainer/rebuild", json={})
    assert r.status_code == 409 and "saved study" in r.json()["detail"]


def test_queues_a_job_with_the_studies_copied_in(client, settings):
    study(settings, "ref_a")
    r = client.post("/api/styles/explainer/rebuild", json={})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["job"]["kind"] == "rebuild" and d["job"]["status"] == "queued" and d["saved"] is False
    assert d["references"] == ["ref_a"] and d["not_studied"] == ["ref_b"]
    folder = settings.root / "jobs" / d["job"]["id"]
    assert (folder / "input" / "studies" / "ref_a" / "MOTION.md").is_file()
    assert (folder / rebuild.BASE).read_text(encoding="utf-8") == STYLE
    brief = (folder / "brief.md").read_text(encoding="utf-8")
    assert "- kind: rebuild" in brief and "take from it: card colours" in brief and "leave out: fast zooms" in brief
    assert "`ref_b`" in brief.split("no saved study")[1]
    assert "- scope: the note" in brief                       # ref_a has a specific note
    assert job_kind(folder) == "rebuild"
    assert client.get("/api/styles/explainer/rebuild").json()["job"]["id"] == d["job"]["id"]


def test_git_reference_studies_are_found(settings):
    study(settings, "ref_b", "BREAKDOWN.md", git=True)
    assert [p.name for p in rebuild.study_files(settings, "ref_b")] == ["BREAKDOWN.md"]


def test_one_study_or_rebuild_at_a_time(client, settings, sessions):
    study(settings, "ref_a")
    assert client.post("/api/styles/explainer/rebuild", json={}).status_code == 201
    r = client.post("/api/styles/explainer/rebuild", json={})
    assert r.status_code == 409 and "already running" in r.json()["detail"]
    with sessions() as s, pytest.raises(train.TrainError):
        train._no_running_study(s)          # a study waits for the rebuild too


def test_finished_rebuild_is_live_with_the_header_kept(client, settings, sessions):
    study(settings, "ref_a")
    job_id = client.post("/api/styles/explainer/rebuild", json={}).json()["job"]["id"]
    new = "---\nid: wrong\n---\n# Style\n## Look\nCards in cobalt, 64 px captions (from ref_a).\n"
    vid, status, _ = finish(sessions, settings, job_id, new)
    assert status == JobStatus.DONE and vid is not None
    with sessions() as s:
        v = style_store.get(s, vid)
        assert v.status == "approved" and v.origin == "edit" and v.study_job_id == job_id and v.active
        head = style_store.header(v.text)
        assert head["id"] == "explainer" and head["reference"] == ["ref_a", "ref_b"]
        assert head["reference_use"] == {"ref_a": {"take": "card colours", "avoid": "fast zooms"}}
        assert "Cards in cobalt" in v.text and "Old rules." not in v.text and "id: wrong" not in v.text
        job = s.get(Job, job_id)
        assert rebuild.after_rebuild(s, settings, job).id == vid        # runs once
    assert "Cards in cobalt" in client.get("/api/styles/explainer/text").json()["text"]   # live at once
    assert client.get("/api/styles/explainer/rebuild").json()["saved"] is True


def test_no_summary_means_failed(client, settings, sessions):
    study(settings, "ref_a")
    job_id = client.post("/api/styles/explainer/rebuild", json={}).json()["job"]["id"]
    vid, status, error = finish(sessions, settings, job_id, None)
    assert vid is None and status == JobStatus.FAILED and "without writing" in error


def test_failed_job_saves_nothing(client, settings, sessions):
    study(settings, "ref_a")
    job_id = client.post("/api/styles/explainer/rebuild", json={}).json()["job"]["id"]
    vid, status, _ = finish(sessions, settings, job_id, "# x\n", status=JobStatus.FAILED)
    assert vid is None and status == JobStatus.FAILED


def test_rebuild_uses_the_references_saved_just_before(client, settings):
    study(settings, "ref_c")
    saved = client.put("/api/styles/explainer/references",
                       json={"references": [{"id": "ref_c", "take": "pace"}]}).json()
    r = client.post("/api/styles/explainer/rebuild")
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["references"] == ["ref_c"] and d["job"]["style_version"] == saved["id"]
    base = (settings.root / "jobs" / d["job"]["id"] / rebuild.BASE).read_text(encoding="utf-8")
    assert style_store.header(base)["reference"] == ["ref_c"]


def test_rebuild_has_its_own_prompt_and_tighter_caps(settings):
    assert "training/REBUILD.md" in agent_prompt("jobs/x", "rebuild")
    assert run_caps(settings, "rebuild") == (settings.rebuild_max_turns, settings.rebuild_budget_usd)
    assert run_caps(settings, "edit") == (settings.max_turns, settings.max_job_budget_usd)
    assert settings.rebuild_budget_usd < (settings.max_job_budget_usd or 0)


def test_rebuild_jobs_stay_off_the_videos_list(client, settings):
    study(settings, "ref_a")
    client.post("/api/styles/explainer/rebuild", json={})
    assert client.get("/api/jobs").json() == []


def test_cost_cap_message_names_the_rebuild_cap(client, settings, sessions):
    study(settings, "ref_a")
    job_id = client.post("/api/styles/explainer/rebuild", json={}).json()["job"]["id"]
    with sessions() as s:
        job = jobs.finish(s, settings, s.get(Job, job_id), {"result_subtype": "error_max_budget_usd", "ok": False})
        assert "REBUILD_BUDGET_USD" in job.error


@pytest.mark.parametrize("note,expected", [
    ("", "whole video"), ("   ", "whole video"), ("the whole video", "whole video"),
    ("mujhe pura video acha laga", "whole video"), ("Everything about it", "whole video"),
    ("sab kuch", "whole video"), ("card colours", "the note"), ("the full-screen visuals", "the note"),
])
def test_scope_from_the_note(note, expected):
    assert rebuild.scope(note) == expected


def test_whole_video_scope_reaches_the_brief(client, settings):
    study(settings, "ref_a")
    study(settings, "ref_b")
    client.put("/api/styles/explainer/references",
               json={"references": [{"id": "ref_a", "take": "pura video"}, {"id": "ref_b", "take": "pace"}]})
    d = client.post("/api/styles/explainer/rebuild").json()
    brief = (settings.root / "jobs" / d["job"]["id"] / "brief.md").read_text(encoding="utf-8")
    a, b = brief.split("### `ref_b`")
    assert "- scope: whole video" in a and "- scope: the note" in b


def test_status_names_the_references_no_rule_came_from(client, settings, sessions):
    study(settings, "ref_a")
    job_id = client.post("/api/styles/explainer/rebuild", json={}).json()["job"]["id"]
    with sessions() as s:
        job = s.get(Job, job_id)
        job.result_json = json.dumps({"status": "done", "conflicts": ["caption colour: kept navy (from ref_a)"],
                                      "references_used": ["ref_a"], "references_unused": ["ref_b"]})
        s.commit()
    d = client.get("/api/styles/explainer/rebuild").json()
    assert d["unused"] == ["ref_b"] and "conflicts" not in d


def test_runbook_follows_openmotion_video_to_template():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "training" / "REBUILD.md").read_text(encoding="utf-8")
    for must in ("Read every study whole", "Scope: whole video", "needs_restudy", "references_unused",
                 "measured)", "inferred)"):
        assert must in text, must
    for gone in ("## Choices to confirm", "## Taken from each reference"):   # kept out of what the editor reads
        assert gone not in text, gone


def test_runbook_exists():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "training" / "REBUILD.md").read_text(encoding="utf-8")
    assert "out/STYLE_SUMMARY.md" in text and "no YAML header" in text and json.dumps("rebuild") in text
