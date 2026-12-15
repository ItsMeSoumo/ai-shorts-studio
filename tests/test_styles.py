"""Styles page (ADR-0008): reference text from git, media from the shared reference library."""
import pytest
from fastapi.testclient import TestClient

from app import jobs
from app.api.main import create_app
from app.config import Settings
from app.db import init_db, make_engine

STYLE = """---
id: {id}
name: {name}
status: approved
best_for: testing
avoid_for: nothing
reference: {ref}
effects: [generic]
---
# Style: {name}

## Our rules
Keep it calm.
"""


@pytest.fixture
def lib(tmp_path, studio):
    styles = studio.root / "training" / "styles"
    (styles / "explainer.md").write_text(STYLE.format(id="explainer", name="Explainer",
                                                      ref="references/ishan_x/"), encoding="utf-8")
    (styles / "open.md").write_text(STYLE.format(id="open", name="Open", ref="none"), encoding="utf-8")
    text = studio.root / "references" / "ishan_x"
    text.mkdir(parents=True)
    (text / "source.yaml").write_text("title: Have you tried this?\ncreator: Ishan Sharma\n"
                                      "url: https://www.youtube.com/shorts/x\nadded: 2026-11-25\n", encoding="utf-8")
    (text / "BREAKDOWN.md").write_text("# Breakdown\nfast cuts", encoding="utf-8")
    media = tmp_path / "library" / "ishan_x"
    (media / "frames").mkdir(parents=True)
    for name in ("motion_0s.jpg", "techniques_sheet.jpg", "ref.mp4", "notes.txt"):
        (media / name).write_bytes(b"x" * 10)
    (media / "frames" / "f1.jpg").write_bytes(b"x")
    settings = Settings(**{**studio.model_dump(), "references_dir": tmp_path / "library"})
    return TestClient(create_app(settings)), settings


def test_list_shows_reference_and_no_status(lib):
    client, _ = lib
    by_id = {s["id"]: s for s in client.get("/api/styles").json()}
    assert "status" not in by_id["explainer"]
    ref = by_id["explainer"]["reference"]
    assert ref["creator"] == "Ishan Sharma" and ref["video"] == "ref.mp4" and ref["frames"] == 1
    assert ref["images"] == ["motion_0s.jpg", "techniques_sheet.jpg"]  # sheets first, frames/ not listed
    assert by_id["open"]["reference"] is None


def test_detail_has_breakdown_and_rules(lib):
    client, _ = lib
    d = client.get("/api/styles/explainer").json()
    assert d["reference"]["breakdown"].startswith("# Breakdown") and "Keep it calm." in d["notes"]
    assert client.get("/api/styles/nope").status_code == 404


def test_reference_files_served_safely(lib):
    client, _ = lib
    assert client.get("/api/styles/explainer/reference/ref.mp4").content == b"x" * 10
    for bad in ("notes.txt", "..%2F..%2Ft.db", "frames%2Ff1.jpg", "missing.jpg"):
        assert client.get(f"/api/styles/explainer/reference/{bad}").status_code == 404
    assert client.get("/api/styles/open/reference/ref.mp4").status_code == 404


def test_brief_names_the_reference_library(lib, clip):
    _, settings = lib
    sessions = init_db(make_engine(settings.db_url))
    with sessions() as s:
        job = jobs.create(s, settings, clip, "explainer")
    brief = (settings.root / "jobs" / job.id / "brief.md").read_text(encoding="utf-8")
    assert f"- reference library: {settings.reference_library}" in brief


def test_notes_next_to_the_styles_are_not_styles():
    """explainer-taste.md / explainer-digest.md have no `id`/`name` header: never a style in the UI or a job."""
    from pathlib import Path

    from app.jobs import list_styles as job_styles
    from app.styles import style_files
    from app.worker.run_job import available_styles

    root = Path(__file__).resolve().parent.parent
    names = {p.stem for p in style_files(root)}
    assert "explainer" in names and not names & {"explainer-taste", "explainer-digest", "README", "EFFECTS"}
    assert set(available_styles(root)) == names == {s["id"] for s in job_styles(root)}
