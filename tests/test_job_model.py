"""The editor model is picked per short (job), never per style: stored on the job, kept by revise/fix, sent to the
runner (local or Fargate), and limited to EDITOR_MODELS."""
from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from app import jobs, sources
from app.api.main import create_app
from app.clips import pipeline
from app.db import Job, init_db, make_engine
from app.worker import queue
from tests.test_sources import env, run_analyze, seed_transcript, upload  # noqa: F401 - env is a fixture

SONNET, OPUS = "claude-sonnet-5-5", "claude-opus-5-5"


@pytest.fixture
def sessions(studio):
    return init_db(make_engine(studio.db_url))


def test_a_job_keeps_its_own_model_and_none_means_the_default(studio, sessions, clip):
    with sessions() as s:
        picked = jobs.create(s, studio, clip, "explainer", model=SONNET)
        default = jobs.create(s, studio, clip, "explainer")
        assert picked.model == SONNET and default.model is None
        assert jobs.to_dict(picked)["model"] == SONNET


def test_an_unknown_model_is_refused(studio, sessions, clip):
    with sessions() as s, pytest.raises(jobs.JobError, match="unknown model"):
        jobs.create(s, studio, clip, "explainer", model="claude-mythical-9")
    assert jobs.check_model(studio, "  ") is None


def test_the_list_always_contains_the_server_default(studio):
    odd = studio.model_copy(update={"claude_model": "claude-haiku-5-5", "editor_models": f"{SONNET},{OPUS}"})
    assert jobs.editor_models(odd) == ["claude-haiku-5-5", SONNET, OPUS]


def test_revise_keeps_the_model_unless_a_new_one_is_picked(studio, sessions, clip):
    with sessions() as s:
        old = jobs.create(s, studio, clip, "explainer", model=SONNET)
        jobs.claim_next(s)
        jobs.finish(s, studio, old, {"ok": True})
        same = jobs.revise(s, studio, old.id, "bigger captions")
        other = jobs.revise(s, studio, old.id, "try the better model", model=OPUS)
        assert same.model == SONNET and other.model == OPUS


def test_the_worker_runs_each_job_with_its_own_model(studio, sessions, clip, monkeypatch):
    seen = []

    async def fake_ecs(settings, folder, should_stop=lambda: False, echo=print):
        seen.append(settings.claude_model)
        return {"ok": False, "error": "test"}

    monkeypatch.setattr(queue.ecs, "run_on_ecs", fake_ecs)
    settings = studio.model_copy(update={"worker_target": "ecs", "claude_model": SONNET})
    with sessions() as s:
        jobs.create(s, settings, clip, "explainer", model=OPUS)
        jobs.create(s, settings, clip, "explainer")
    assert asyncio.run(queue.run_one(settings, sessions)) and asyncio.run(queue.run_one(settings, sessions))
    assert sorted(seen) == sorted([OPUS, SONNET])          # picked model, then the server default
    assert settings.claude_model == SONNET                 # the shared settings are never changed


def test_make_shorts_picks_a_model_per_clip(env):  # noqa: F811
    client, sessions, studio = env
    sid = upload(client).json()["id"]
    seed_transcript(studio, sid)
    run_analyze(sessions, studio, sid, [{"start_unit": 0, "end_unit": 9, "score": 9, "title": "First"}])
    first = client.get(f"/api/sources/{sid}").json()["clips"][0]
    body = {"style": "explainer", "model": SONNET,
            "clips": [{"id": first["id"], "start": first["start"], "end": first["end"], "model": OPUS},
                      {"start": 120, "end": 172, "title": "Default model"}]}
    bad = client.post(f"/api/sources/{sid}/make", json=dict(body, clips=[dict(body["clips"][0], model="gpt-5")]))
    assert bad.status_code == 409 and "unknown model" in bad.json()["detail"]
    assert client.post(f"/api/sources/{sid}/make", json=body).status_code == 200
    with sessions() as s:
        sources.claim_next(s)
    pipeline.cut_requested(studio, sessions, sid)
    with sessions() as s:
        models = {j.clip_name.split()[-1]: j.model for j in s.query(Job).all()}
    assert sorted(models.values()) == sorted([OPUS, SONNET])


def test_the_ui_reads_the_model_list(studio):
    r = TestClient(create_app(studio)).get("/api/models")
    assert r.status_code == 200
    assert r.json()["default"] == studio.claude_model and SONNET in r.json()["models"]


def test_a_new_version_keeps_the_presenter_speed(studio, sessions, clip):
    """ADR-0031: speed is chosen before editing only; a new version keeps the earlier clip's speed and its record."""
    from app import speed as presenter_speed
    with sessions() as s:
        old = jobs.create(s, studio, clip, "explainer", speed=1.1)
        old_input = jobs.job_dir(studio, old) / "input"
        (old_input / presenter_speed.SPEED_FILE).write_text('{"speed": 1.1, "applied": true}')   # as the worker
        jobs.claim_next(s)
        jobs.finish(s, studio, old, {"ok": True})
        new = jobs.revise(s, studio, old.id, "bigger captions")
        assert presenter_speed.read(jobs.job_dir(studio, new) / "input") == {"speed": 1.1, "applied": True}
        assert presenter_speed.apply(jobs.job_dir(studio, new) / "input") is None   # never sped up twice
