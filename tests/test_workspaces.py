"""Workspaces are the top layer: shorts and long videos of one workspace are listed only there; every job
gets its workspace's brand between the style and the fixed rules; old rows belong to the default workspace."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import jobs, workspaces
from app.api.main import create_app
from app.db import Job, init_db, make_engine

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def studio_ws(studio):
    brands = studio.root / "training" / "brands"
    brands.mkdir(parents=True, exist_ok=True)
    for wid, name, body in (("personal", "Personal Studio", "## Brand: Personal\n- Orange.\n"),
                            ("second", "Second Brand", "## Brand: Second\n- Green.\n")):
        (brands / f"{wid}.md").write_text(f"---\nid: {wid}\nname: {name}\n---\n{body}", encoding="utf-8")
    (studio.root / "training" / "styles" / "_FIXED.md").write_text("## Fixed rules\n- No logo.\n", encoding="utf-8")
    return studio


@pytest.fixture
def sessions(studio_ws):
    made = init_db(make_engine(studio_ws.db_url))
    with made() as s:
        workspaces.claim_style(s, "kinetic-story", "second")
        s.commit()
    return made


def test_workspaces_come_from_the_brand_files_default_first(studio_ws):
    assert [w["id"] for w in workspaces.all_workspaces(studio_ws.root)] == ["personal", "second"]
    assert workspaces.check(studio_ws.root, None) == "personal"
    with pytest.raises(workspaces.WorkspaceError):
        workspaces.check(studio_ws.root, "unknown")


def test_a_job_gets_its_workspaces_brand_between_style_and_fixed_rules(studio_ws, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio_ws, clip, "kinetic-story", workspace="second")
        style_md = (jobs.job_dir(studio_ws, job) / "input" / "style.md").read_text(encoding="utf-8")
        assert job.workspace == "second" and "## Brand: Second" in style_md and "Personal" not in style_md
        assert style_md.index("## Brand: Second") < style_md.index("## Fixed rules")
        with pytest.raises(jobs.JobError, match="unknown workspace"):
            jobs.create(s, studio_ws, clip, "explainer", workspace="nope")


def test_revise_keeps_the_workspace(studio_ws, sessions, clip):
    with sessions() as s:
        old = jobs.create(s, studio_ws, clip, "kinetic-story", workspace="second")
        (jobs.job_dir(studio_ws, old) / "RESULT.json").write_text('{"status": "done"}', encoding="utf-8")
        old.status = "done"
        s.commit()
        assert jobs.revise(s, studio_ws, old.id, "shorter").workspace == "second"


def test_lists_show_only_the_chosen_workspace_and_old_rows_are_default(studio_ws, sessions, clip):
    client = TestClient(create_app(studio_ws))
    with sessions() as s:
        p_id = jobs.create(s, studio_ws, clip, "explainer").id
        sec_id = jobs.create(s, studio_ws, clip, "kinetic-story", workspace="second").id
        legacy = jobs.create(s, studio_ws, clip, "explainer")
        legacy.workspace = None
        s.commit()
        legacy_id = legacy.id
    ids = lambda ws: {j["id"] for j in client.get(f"/api/jobs?workspace={ws}").json()}  # noqa: E731
    assert ids("personal") == {p_id, legacy_id} and ids("second") == {sec_id}
    assert len(client.get("/api/jobs").json()) == 3
    assert client.get(f"/api/jobs/{legacy_id}").json()["workspace"] == "personal"
    assert [w["id"] for w in client.get("/api/workspaces").json()] == ["personal", "second"]
    with sessions() as s:
        assert s.get(Job, sec_id).workspace == "second"


def test_the_repo_has_the_personal_brand():
    text = (ROOT / "training" / "brands" / "personal.md").read_text(encoding="utf-8")
    assert "Personal Studio" in text
    assert [w["id"] for w in workspaces.all_workspaces(ROOT)][0] == "personal"


def test_every_font_is_in_the_repo_with_a_licence_record():
    licences = (ROOT / "assets" / "fonts" / "LICENCES.md").read_text(encoding="utf-8")
    for f in ("Manrope[wght].ttf", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "PlayfairDisplay[wght].ttf"):
        assert (ROOT / "assets" / "fonts" / f).is_file() and f"`{f}`" in licences, f
