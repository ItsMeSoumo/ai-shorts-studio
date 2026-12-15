"""Styles, references and studies belong to one workspace. Open mode is not a style and works in every workspace."""
import pytest
from fastapi.testclient import TestClient

from app import jobs, train, workspaces
from app.api.main import create_app
from app.db import Job, ReferenceLib, init_db, make_engine


@pytest.fixture
def studio_ws(studio):
    brands = studio.root / "training" / "brands"
    brands.mkdir(parents=True, exist_ok=True)
    for wid, name in (("personal", "Personal Studio"), ("second", "Second Brand")):
        (brands / f"{wid}.md").write_text(f"---\nid: {wid}\nname: {name}\n---\n## Brand: {name}\n", encoding="utf-8")
    return studio


@pytest.fixture
def sessions(studio_ws):
    return init_db(make_engine(studio_ws.db_url))


def _ref(s, rid: str, workspace: str | None) -> None:
    s.add(ReferenceLib(id=rid, title=rid, drive_json="{}", status="ready", workspace=workspace))


def test_old_styles_are_default_and_second_starts_empty_but_keeps_open_mode(studio_ws, sessions):
    client = TestClient(create_app(studio_ws))
    ids = lambda ws: [st["id"] for st in client.get(f"/api/styles?workspace={ws}").json()]  # noqa: E731
    assert ids("personal") == ["explainer", "kinetic-story"] and ids("second") == []
    assert len(client.get("/api/styles").json()) == 2
    with sessions() as s:
        assert workspaces.style_in(s, "open", "second") and workspaces.style_in(s, "auto", "other")


def test_a_new_style_joins_the_chosen_workspace_only(studio_ws, sessions):
    client = TestClient(create_app(studio_ws))
    r = client.post("/api/styles", json={"style_id": "second-explainer", "name": "Second explainer",
                                         "workspace": "second"})
    assert r.status_code == 201, r.text
    assert [x["id"] for x in client.get("/api/styles?workspace=second").json()] == ["second-explainer"]
    assert "second-explainer" not in [x["id"] for x in client.get("/api/styles?workspace=personal").json()]
    assert client.post("/api/styles", json={"style_id": "x2", "workspace": "nope"}).status_code == 400


def test_a_short_cannot_use_another_workspaces_style(studio_ws, sessions, clip):
    with sessions() as s:
        with pytest.raises(jobs.JobError, match="another workspace"):
            jobs.create(s, studio_ws, clip, "explainer", workspace="second")
        workspaces.claim_style(s, "kinetic-story", "second")
        s.commit()
        assert jobs.create(s, studio_ws, clip, "kinetic-story", workspace="second").workspace == "second"
        with pytest.raises(jobs.JobError, match="another workspace"):
            jobs.create(s, studio_ws, clip, "kinetic-story", workspace="personal")
        assert jobs.create(s, studio_ws, clip, "explainer").workspace == "personal"


def test_references_and_studies_are_listed_per_workspace(studio_ws, sessions):
    with sessions() as s:
        _ref(s, "old", None)
        _ref(s, "p1", "personal")
        _ref(s, "s1", "second")
        s.add(Job(id="study-a", style="study", clip_name="a", kind="study", status="done"))
        s.add(Job(id="study-b", style="study", clip_name="b", kind="study", status="done", workspace="second"))
        s.commit()
    client = TestClient(create_app(studio_ws))
    refs = lambda ws: {r["id"] for r in client.get(f"/api/references?workspace={ws}").json()}  # noqa: E731
    assert refs("personal") == {"old", "p1"} and refs("second") == {"s1"}
    studies = lambda ws: [j["id"] for j in client.get(f"/api/train?workspace={ws}").json()["studies"]]  # noqa: E731
    assert studies("personal") == ["study-a"] and studies("second") == ["study-b"]


def test_a_study_takes_its_references_workspace_and_cannot_mix_workspaces(studio_ws, sessions, monkeypatch):
    monkeypatch.setattr(train, "create_combo_study", lambda *a, **k: None)
    with sessions() as s:
        _ref(s, "s1", "second")
        _ref(s, "s2", "second")
        _ref(s, "p1", None)
        s.commit()
        for rid in ("s1", "s2", "p1"):
            folder = studio_ws.reference_library / rid
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "ref.mp4").write_bytes(b"x")
        with pytest.raises(train.TrainError, match="one workspace"):
            train.start_combination(s, studio_ws, [{"reference_id": "s1"}, {"reference_id": "p1"}])
        job = train.start_combination(s, studio_ws, [{"reference_id": "s1"}, {"reference_id": "s2"}])
        assert job.workspace == "second"
