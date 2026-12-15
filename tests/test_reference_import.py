"""The references studied before the app come into the References page (app/reference_import.py)."""
import pytest
from fastapi.testclient import TestClient

from app import reference_import
from app.api.main import create_app
from app.config import Settings
from app.db import ReferenceLib, init_db, make_engine

CATALOG = """
ishan_sharma_SN1pPQg-5PU:
  title: "Have you tried this? (Ishan Sharma)"
  notes: I want the infographic style seen at 0:03.
opus_split_maps:
  title: Split maps
  notes: |-
    Two split screens at least 90% of the time.
    Leave out the signs.
opus_lamp_money: {skip: true}
"""


@pytest.fixture
def settings(studio, tmp_path):
    text = tmp_path / "references" / "ishan_sharma_SN1pPQg-5PU"
    text.mkdir(parents=True)
    (tmp_path / "references" / "catalog.yaml").write_text(CATALOG, encoding="utf-8")
    (text / "source.yaml").write_text("title: Have you tried this?\nurl: https://youtube.com/shorts/x\n",
                                      encoding="utf-8")
    (text / "BREAKDOWN.md").write_text("# measured", encoding="utf-8")
    (text / "MOTION.md").write_text("# frame by frame", encoding="utf-8")
    return Settings(**{**studio.model_dump(), "references_dir": tmp_path / "library"})


@pytest.fixture
def sources(tmp_path):
    lib = tmp_path / "old-library"
    (lib / "ishan_sharma_SN1pPQg-5PU").mkdir(parents=True)
    (lib / "ishan_sharma_SN1pPQg-5PU" / "ref.mp4").write_bytes(b"v1")
    (lib / "opus_blurred_serif").mkdir()
    (lib / "opus_blurred_serif" / "blurred_serif.mp4").write_bytes(b"v2")
    (lib / "opus_blurred_serif" / "blurred_serif.jpg").write_bytes(b"c2")
    (lib / "opus_blurred_serif" / "study_grid_2fps.jpg").write_bytes(b"g2")
    (lib / "empty").mkdir()
    flat = tmp_path / "flat"
    flat.mkdir()
    (flat / "split_maps.mp4").write_bytes(b"v3")
    (flat / "split_maps.jpg").write_bytes(b"c3")
    (flat / "blurred_serif.mp4").write_bytes(b"dup")      # same id as the library one: the first source wins
    (flat / "lamp_money.mp4").write_bytes(b"rejected")
    return [(lib, None), (flat, "opus_")]


def test_import_adds_rows_media_text_and_notes(settings, sources):
    res = reference_import.run(settings, sources)
    assert sorted(res["added"]) == ["ishan_sharma_SN1pPQg-5PU", "opus_blurred_serif", "opus_split_maps"]
    assert res["skipped"] == ["opus_lamp_money"]
    assert not (settings.reference_library / "opus_lamp_money").exists()
    lib = settings.reference_library
    assert (lib / "opus_blurred_serif" / "ref.mp4").read_bytes() == b"v2"
    assert (lib / "opus_blurred_serif" / "cover.jpg").read_bytes() == b"c2"
    assert (lib / "opus_blurred_serif" / "study_grid_2fps.jpg").is_file()
    assert (lib / "ishan_sharma_SN1pPQg-5PU" / "BREAKDOWN.md").read_text(encoding="utf-8") == "# measured"
    assert (sources[0][0] / "opus_blurred_serif" / "blurred_serif.mp4").is_file()     # copied, never moved

    sessions = init_db(make_engine(settings.db_url))
    with sessions() as s:
        split = s.get(ReferenceLib, "opus_split_maps")
        assert split.status == "ready" and split.title == "Split maps" and split.author == ""
        assert split.notes == "Two split screens at least 90% of the time.\nLeave out the signs."
        ishan = s.get(ReferenceLib, "ishan_sharma_SN1pPQg-5PU")
        assert ishan.url == "https://youtube.com/shorts/x" and "infographic style" in ishan.notes
        blurred = s.get(ReferenceLib, "opus_blurred_serif")           # not in the catalog: no notes, a plain title
        assert blurred.notes == "" and blurred.title == "opus blurred serif"

    client = TestClient(create_app(settings))
    got = {r["id"]: r for r in client.get("/api/references").json()}
    assert got["opus_split_maps"]["video"] == "ref.mp4" and got["opus_split_maps"]["cover"] == "cover.jpg"
    texts = client.get("/api/references/ishan_sharma_SN1pPQg-5PU").json()["texts"]
    assert texts == {"MOTION.md": "# frame by frame", "BREAKDOWN.md": "# measured"}


def test_import_twice_changes_nothing(settings, sources):
    reference_import.run(settings, sources)
    sessions = init_db(make_engine(settings.db_url))
    with sessions() as s:
        s.get(ReferenceLib, "opus_split_maps").notes = "edited by marketing"
        s.commit()
    res = reference_import.run(settings, sources)
    assert res["added"] == [] and len(res["exists"]) == 3
    with sessions() as s:
        assert s.get(ReferenceLib, "opus_split_maps").notes == "edited by marketing"


def test_cli_needs_existing_folders(settings, tmp_path, capsys):
    with pytest.raises(SystemExit):
        reference_import.main(["--source", str(tmp_path / "missing")])


def test_marketing_edits_name_and_notes(settings, sources):
    reference_import.run(settings, sources)
    client = TestClient(create_app(settings))
    r = client.patch("/api/references/opus_split_maps", json={"title": "Split screen B-roll", "notes": "split 90%"})
    assert r.status_code == 200 and r.json()["title"] == "Split screen B-roll" and r.json()["notes"] == "split 90%"
    assert client.patch("/api/references/opus_split_maps", json={"notes": "x" * 2001}).status_code == 400
    assert client.patch("/api/references/nope", json={"notes": "a"}).status_code == 404


def test_a_reference_without_video_uses_its_contact_sheet_as_cover(settings, tmp_path):
    lib = tmp_path / "only-sheets"
    (lib / "run2_clip01").mkdir(parents=True)
    (lib / "run2_clip01" / "v4_contact_sheet.jpg").write_bytes(b"sheet")
    assert reference_import.run(settings, [(lib, None)])["added"] == ["run2_clip01"]
    assert (settings.reference_library / "run2_clip01" / "cover.jpg").read_bytes() == b"sheet"


def test_a_git_style_that_lists_a_reference_counts_as_using_it(settings, sources):
    reference_import.run(settings, sources)
    style = settings.root / "training" / "styles" / "explainer.md"
    style.write_text(style.read_text(encoding="utf-8").replace(
        "reference: none", "reference:\n  - ishan_sharma_SN1pPQg-5PU\n  - opus_split_maps"), encoding="utf-8")
    client = TestClient(create_app(settings))
    assert client.get("/api/references/opus_split_maps").json()["used_by"] == ["explainer"]
    assert client.delete("/api/references/opus_split_maps").status_code == 409     # kept for the record
    detail = client.get("/api/styles/explainer").json()
    assert [detail["reference"]["id"], *[r["id"] for r in detail["also_references"]]] == \
        ["ishan_sharma_SN1pPQg-5PU", "opus_split_maps"]
    assert client.get("/api/references/opus_blurred_serif").json()["used_by"] == []


def test_every_reference_explainer_names_has_its_text_in_git():
    """The real repo: each reference in explainer.md has notes in the catalog and a MOTION.md or BREAKDOWN.md."""
    from pathlib import Path

    import yaml

    from app.styles import _split, reference_ids
    root = Path(__file__).resolve().parents[1]
    head, _ = _split((root / "training" / "styles" / "explainer.md").read_text(encoding="utf-8"))
    ids = reference_ids(head)
    catalog = yaml.safe_load((root / "references" / "catalog.yaml").read_text(encoding="utf-8"))
    assert len(ids) == 15 and ids[0] == "ishan_sharma_SN1pPQg-5PU"
    for ref in ids:
        assert ref in catalog and not catalog[ref].get("skip"), ref
        if ref != "opus_split_maps":       # studied before the frame-by-frame round; its notes are in the catalog
            assert (root / "references" / ref / "MOTION.md").is_file(), ref
    for motion in (root / "references").glob("*/MOTION.md"):
        assert "Soumodeep" not in motion.read_text(encoding="utf-8"), motion