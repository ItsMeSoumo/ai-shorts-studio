"""ADR-0018 §6, ADR-0026: marketing owns the whole style text; edits and new styles are live at once."""
import pytest
from fastapi.testclient import TestClient

from app import jobs
from app.api.main import create_app
from app.db import init_db, make_engine


@pytest.fixture
def client(studio):
    return TestClient(create_app(studio))


def test_editing_a_style_is_live_for_the_next_video(studio, client, clip):
    before = client.get("/api/styles/explainer/text").json()
    assert before["version"] == 0 and before["text"].startswith("---\nid: explainer")
    new_text = before["text"] + "\n## Captions\n- Yellow key words, 3 words at a time.\n"
    r = client.put("/api/styles/explainer/text", json={"text": new_text, "note": "yellow"})
    assert r.status_code == 200, r.text
    assert r.json()["origin"] == "edit"
    after = client.get("/api/styles/explainer/text").json()
    assert after["version"] == r.json()["version"] and "Yellow key words" in after["text"]

    sessions = init_db(make_engine(studio.db_url))
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        style_md = (jobs.job_dir(studio, job) / "input" / "style.md").read_text(encoding="utf-8")
        assert "Yellow key words" in style_md and "status: approved" in style_md


def test_an_unchanged_edit_is_refused(client):
    text = client.get("/api/styles/explainer/text").json()["text"]
    assert client.put("/api/styles/explainer/text", json={"text": text}).status_code == 409


def test_marketing_creates_a_new_style(client):
    r = client.post("/api/styles", json={"style_id": "split-broll", "name": "Split B-roll",
                                         "best_for": "fast explainers"})
    assert r.status_code == 201, r.text
    text = client.get("/api/styles/split-broll/text").json()["text"]
    assert "id: split-broll" in text and "best_for: fast explainers" in text and "## Captions" in text
    assert "split-broll" in [s["id"] for s in client.get("/api/styles").json()]      # usable at once
    assert client.post("/api/styles", json={"style_id": "split-broll"}).status_code == 409
    assert client.post("/api/styles", json={"style_id": "explainer"}).status_code == 409
    assert client.post("/api/styles", json={"style_id": "Bad Id!"}).status_code == 409
