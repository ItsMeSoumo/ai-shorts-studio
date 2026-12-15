"""ADR-0023: marketing controls a style's references (what to take / avoid, remove), references go to a 30-day trash,
and every job's style carries the fixed rules."""
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import jobs, references, style_refs, style_store
from app.api.main import create_app
from app.config import Settings
from app.db import ReferenceLib, init_db, make_engine, utcnow

MULTI = """---
id: explainer
name: Explainer
status: approved
best_for: testing
reference:   # every reference this style learned from
  - ref_a
  - ref_b
effects: [open]   # comment
---
# Style
Rules here.
"""


@pytest.fixture
def settings(studio, tmp_path):
    s = Settings(**{**studio.model_dump(), "references_dir": tmp_path / "library"})
    (s.root / "training" / "styles" / "explainer.md").write_text(MULTI, encoding="utf-8")
    for ref in ("ref_a", "ref_b", "ref_c"):
        (s.reference_library / ref).mkdir(parents=True)
        (s.reference_library / ref / "ref.mp4").write_bytes(b"x")
    return s


@pytest.fixture
def sessions(settings):
    return init_db(make_engine(settings.db_url))


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings))


def put_refs(client, refs, **extra):
    return client.put("/api/styles/explainer/references", json={"references": refs, **extra})


def test_set_header_replaces_a_block_list():
    out = style_store.set_header(MULTI, reference='["ref_b"]')
    head = style_store.header(out)
    assert head["reference"] == ["ref_b"] and head["effects"] == ["open"] and head["name"] == "Explainer"
    assert "  - ref_a" not in out and out.endswith("# Style\nRules here.\n")


def test_detail_lists_every_reference_with_its_notes(client):
    refs = client.get("/api/styles/explainer").json()["references"]
    assert [(r["id"], r["take"], r["avoid"], r["available"]) for r in refs] == [
        ("ref_a", "", "", True), ("ref_b", "", "", True)]


def test_changing_references_is_live_at_once(client, settings, clip):
    r = put_refs(client, [{"id": "ref_b", "take": "card colours", "avoid": "fast zooms"},
                          {"id": "ref_c", "take": "pace"}], note="drop A")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["origin"] == "edit" and d["note"] == "drop A"
    head = style_store.header(d["text"])
    assert head["reference"] == ["ref_b", "ref_c"]
    assert head["reference_use"] == {"ref_b": {"take": "card colours", "avoid": "fast zooms"},
                                     "ref_c": {"take": "pace"}}
    assert "Rules here." in d["text"]
    live = client.get("/api/styles/explainer").json()["references"]
    assert [(x["id"], x["take"]) for x in live] == [("ref_b", "card colours"), ("ref_c", "pace")]


def test_removing_every_reference_leaves_none(client):
    d = put_refs(client, []).json()
    assert style_store.header(d["text"])["reference"] == "none"


@pytest.mark.parametrize("refs,msg", [
    ([{"id": "ref_a"}, {"id": "ref_b"}], "did not change"),
    ([{"id": "nope"}], "unknown reference: nope"),
    ([{"id": "ref_a"}, {"id": "ref_a"}], "listed twice"),
    ([{"id": "ref_a", "take": "x" * 501}], "keep it under 500"),
])
def test_bad_reference_lists_are_refused(client, refs, msg):
    r = put_refs(client, refs)
    assert r.status_code == 409 and msg in r.json()["detail"]


def test_a_listed_reference_without_media_can_stay(client, settings):
    """Removing one reference never fails because another one's media is missing on this server."""
    import shutil
    shutil.rmtree(settings.reference_library / "ref_b")
    assert put_refs(client, [{"id": "ref_b"}]).status_code == 200


def app_reference(sessions, settings, ref_id="app-ref-1") -> str:
    with sessions() as s:
        s.add(ReferenceLib(id=ref_id, title="App ref", drive_json="{}", status="ready"))
        s.commit()
    (settings.reference_library / ref_id).mkdir(parents=True)
    (settings.reference_library / ref_id / "ref.mp4").write_bytes(b"x")
    return ref_id


def test_a_reference_in_a_live_style_must_be_removed_first(client, sessions, settings):
    ref_id = app_reference(sessions, settings)
    put_refs(client, [{"id": "ref_a"}, {"id": ref_id}])
    r = client.delete(f"/api/references/{ref_id}")                     # the live style uses it
    assert r.status_code == 409 and "explainer" in r.json()["detail"] and "remove it" in r.json()["detail"]

    put_refs(client, [{"id": "ref_a"}])
    assert client.delete(f"/api/references/{ref_id}").status_code == 204  # only an old text had it


def test_a_trained_style_no_longer_pins_a_reference_it_dropped(client, sessions, settings):
    """Before ADR-0023 a reference a style was once trained from could never be deleted."""
    ref_id = app_reference(sessions, settings)
    with sessions() as s:
        style_store.save_version(s, settings.root, "trained", "Trained",
                                 f"---\nid: trained\nname: Trained\nreference: [{ref_id}]\n---\n# r\n",
                                 reference_id=ref_id, origin="train")
    assert client.delete(f"/api/references/{ref_id}").status_code == 409
    assert client.put("/api/styles/trained/references", json={"references": []}).status_code == 200
    assert client.delete(f"/api/references/{ref_id}").status_code == 204


def test_trash_restore_and_purge(client, sessions, settings):
    ref_id = app_reference(sessions, settings)
    assert client.delete(f"/api/references/{ref_id}").status_code == 204
    assert not (settings.reference_library / ref_id).exists()
    assert (references.trash_folder(settings, ref_id) / "ref.mp4").is_file()
    assert client.get(f"/api/references/{ref_id}").status_code == 404
    assert [x["id"] for x in client.get("/api/references").json()] == []
    assert [x["id"] for x in client.get("/api/references?trash=true").json()] == [ref_id]
    assert put_refs(client, [{"id": "ref_a"}, {"id": ref_id}]).status_code == 409   # not addable from the trash

    r = client.post(f"/api/references/{ref_id}/restore")
    assert r.status_code == 200 and r.json()["deleted_at"] is None
    assert (settings.reference_library / ref_id / "ref.mp4").is_file()
    assert client.post(f"/api/references/{ref_id}/restore").status_code == 404

    client.delete(f"/api/references/{ref_id}")
    with sessions() as s:
        assert references.purge_trash(s, settings) == []                  # still inside 30 days
        later = utcnow() + timedelta(days=references.TRASH_DAYS + 1)
        assert references.purge_trash(s, settings, now=later) == [ref_id]
        assert s.get(ReferenceLib, ref_id) is None
    assert not references.trash_folder(settings, ref_id).exists()


def test_purge_removes_the_s3_copy_on_ecs(sessions, settings):
    class S3:
        deleted: list = []

        def get_paginator(self, _name):
            class P:
                def paginate(self, **kw):
                    assert kw["Prefix"] == "references/app-ref-1/"
                    from datetime import datetime
                    return [{"Contents": [{"Key": "references/app-ref-1/ref.mp4", "Size": 1,
                                           "LastModified": datetime(2026, 1, 1)}]}]
            return P()

        def delete_object(self, Bucket, Key):
            S3.deleted.append((Bucket, Key))

    ecs = Settings(**{**settings.model_dump(), "worker_target": "ecs", "jobs_bucket": "b"})
    ref_id = app_reference(sessions, settings)
    with sessions() as s:
        references.delete(s, ecs, ref_id)
        later = utcnow() + timedelta(days=references.TRASH_DAYS + 1)
        assert references.purge_trash(s, ecs, now=later, s3=S3()) == [ref_id]
    assert S3.deleted == [("b", "references/app-ref-1/ref.mp4")]


def test_a_queued_reference_in_the_trash_is_not_downloaded(sessions, settings):
    with sessions() as s:
        s.add(ReferenceLib(id="q1", title="q", drive_json="{}", status="queued", deleted_at=utcnow()))
        s.commit()
        assert references.claim_next(s) is None


def test_every_job_style_carries_the_fixed_rules(settings, sessions, clip):
    fixed = settings.root / "training" / "styles" / "_FIXED.md"
    fixed.write_text("## Fixed rules\n- No logo.\n", encoding="utf-8")
    with sessions() as s:
        job = jobs.create(s, settings, clip, "explainer", "test")
        style_md = (jobs.job_dir(settings, job) / "input" / "style.md").read_text(encoding="utf-8")
    assert style_md.startswith("---\nid: explainer") and style_md.rstrip().endswith("- No logo.")
    assert "fixed" not in [x["id"] for x in TestClient(create_app(settings)).get("/api/styles").json()]


def test_the_repo_has_the_fixed_rules_file():
    root = Path(__file__).resolve().parents[1]
    text = (root / "training" / "styles" / "_FIXED.md").read_text(encoding="utf-8")
    assert "06_compliance.md" in text and "reference_use" in text


def test_entries_ignore_a_bad_reference_use():
    assert style_refs.entries({"reference": ["a"], "reference_use": "oops"}) == [{"id": "a", "take": "", "avoid": ""}]


def test_summary_edit_keeps_the_header_and_is_live(client):
    put_refs(client, [{"id": "ref_a", "take": "captions"}])
    r = client.put("/api/styles/explainer/summary", json={"summary": "# Style\r\nNew rules.\r\n", "note": "tidy"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["note"] == "tidy"
    head = style_store.header(d["text"])
    assert head["name"] == "Explainer" and head["reference"] == ["ref_a"]            # the header stays
    assert head["reference_use"] == {"ref_a": {"take": "captions"}}
    assert d["text"].rstrip().endswith("---\n# Style\nNew rules.") and "Rules here." not in d["text"]
    assert client.get("/api/styles/explainer").json()["notes"] == "# Style\nNew rules."


@pytest.mark.parametrize("summary, msg", [("  ", "empty"), ("# Style\nRules here.", "did not change"),
                                          ("x" * 40_001, "characters")],
                         ids=["empty", "same", "too-long"])
def test_bad_summaries_are_refused(client, summary, msg):
    r = client.put("/api/styles/explainer/summary", json={"summary": summary})
    assert r.status_code == 409 and msg in r.json()["detail"]


def test_fixed_rules_are_readable(client):
    assert client.get("/api/style-rules/fixed").json() == {"text": ""}     # the test repo has no file


def test_fixed_rules_come_from_the_repo_file(settings, client):
    (settings.root / "training" / "styles" / "_FIXED.md").write_text("## Fixed\n- rule\n", encoding="utf-8")
    assert client.get("/api/style-rules/fixed").json()["text"] == "## Fixed\n- rule\n"
