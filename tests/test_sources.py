"""Drive video flow through the API and worker steps, with Drive, ffmpeg, Groq and Claude replaced by fakes."""
import asyncio
import json
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import sources
from app.api.main import create_app
from app.clips import audio, pipeline
from app.db import Job, Source, init_db, make_engine, utcnow
from app.drive import DriveError
from tests.test_clips import make_units

DRIVE: list = [None]  # the fake Drive of the running test (run_analyze passes it to the worker step)


@pytest.fixture
def env(studio, monkeypatch, drive):
    client = TestClient(create_app(studio, drive=drive))
    client.drive = drive
    DRIVE[:] = [drive]
    sessions = init_db(make_engine(studio.db_url))
    monkeypatch.setattr(audio, "probe", lambda p: {"duration": 180.0, "width": 1920, "height": 1080, "has_audio": True})

    def fake_copy_cut(src, dest, start, end):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"cut")
        return {"clip": dest.name, "offset": 3.0, "duration": round(end - start, 3)}

    def no_encode(*a, **k):
        raise AssertionError("the server must not re-encode clips (ADR-0020)")
    monkeypatch.setattr(audio, "copy_cut", fake_copy_cut)
    monkeypatch.setattr(audio, "cut_video", no_encode)
    return client, sessions, studio


def upload(client, finder="ai", target=60, requested=3, **extra):
    link = client.drive.add("FILEID_long_video_0001")
    return client.post("/api/sources", json={"link": link, "finder": finder, "target_seconds": target,
                                             "requested": requested, **extra})


def seed_transcript(studio, source_id, n_units=30):
    words, _ = make_units(n_units)  # 30 sentences x 6 s = 180 s
    path = sources.source_dir(studio, source_id) / sources.TRANSCRIPT
    path.write_text(json.dumps({"words": words}), encoding="utf-8")
    return words


def run_analyze(sessions, studio, source_id, moments):
    async def ask(settings, prompt):
        assert "TRANSCRIPT" in prompt
        return {"text": json.dumps({"moments": moments}), "cost_usd": 0.01}
    with sessions() as s:
        assert sources.claim_next(s).id == source_id
    asyncio.run(pipeline.analyze(studio, sessions, source_id, ask=ask, drive=DRIVE[0]))


def test_upload_validates_options_before_saving(env):
    client, _, studio = env
    assert upload(client, target=50).status_code == 400
    assert upload(client, requested=7).status_code == 400
    assert upload(client, finder="magic").status_code == 400
    assert not (studio.root / "sources").exists()


def test_upload_accepts_45_s(env):
    client, _, _ = env
    r = upload(client, target=45)
    assert r.status_code < 300 and r.json()["target_seconds"] == 45


def test_ai_flow_shortlist_then_make_shorts(env):
    client, sessions, studio = env
    r = upload(client, requested=10)
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    assert r.json()["size"] == 4096 and not r.json()["downloaded"]
    seed_transcript(studio, sid)
    run_analyze(sessions, studio, sid, [
        {"start_unit": 0, "end_unit": 9, "score": 9, "title": "First", "hook": "word", "claims": ["5% deposit"]},
        {"start_unit": 10, "end_unit": 19, "score": 5, "title": "Weak"},
        {"start_unit": 5, "end_unit": 14, "score": 8, "title": "Overlaps first"},
    ])
    d = client.get(f"/api/sources/{sid}").json()
    assert d["status"] == "ready", d["error"]
    assert d["downloaded"] and (studio.root / "sources" / sid / "input" / "long.mp4").is_file()
    assert d["message"].startswith("Found 1 strong 60 s moments (you asked for 10).")
    assert [c["title"] for c in d["clips"]] == ["First", "Weak"]
    first = d["clips"][0]
    assert first["shortlisted"] and not d["clips"][1]["shortlisted"] and len(d["transcript"]) == 30

    # she ticks the AI clip, plus one manual clip from 120 s to 172 s
    body = {"style": "explainer", "clips": [{"id": first["id"], "start": first["start"], "end": first["end"]},
                                            {"start": 120, "end": 172, "title": "My pick"}]}
    r = client.post(f"/api/sources/{sid}/make", json=body)
    assert r.status_code == 200 and r.json()["status"] == "cut_requested"
    assert client.post(f"/api/sources/{sid}/make", json=body).status_code == 409  # not twice

    with sessions() as s:
        assert sources.claim_next(s).status == "cutting"
    pipeline.cut_requested(studio, sessions, sid)
    d = client.get(f"/api/sources/{sid}").json()
    made = [c for c in d["clips"] if c.get("job_id")]
    assert d["status"] == "ready" and len(made) == 2 and all(c["job_status"] == "queued" for c in made)
    job_dir = studio.root / "jobs" / made[0]["job_id"]
    brief = (job_dir / "brief.md").read_text(encoding="utf-8")
    assert "~60 s (this cut is" in brief and "Check these claims before posting: 5% deposit" in brief
    assert json.loads((job_dir / "input" / "meta.json").read_text())["src_start"] == made[0]["start"]
    assert (job_dir / "input" / "words.json").is_file()
    trim = json.loads((job_dir / "input" / "trim.json").read_text())   # the worker makes the exact cut
    assert trim == {"clip": "clip.mp4", "offset": 3.0, "duration": round(made[0]["end"] - made[0]["start"], 3)}
    assert "input/trim.json" not in brief
    assert not list((sources.source_dir(studio, sid) / "clips").rglob("trim.json"))   # moved into the job
    manual = next(c for c in made if c["origin"] == "manual")
    assert manual["title"] == "My pick" and manual["start"] <= 120.0 <= manual["start"] + 0.5

    # cutting again (a worker restart) never re-cuts clips that already have a job
    pipeline.cut_requested(studio, sessions, sid)
    with sessions() as s:
        assert s.query(Job).count() == 2


def test_manual_mode_skips_ai_and_find_again_keeps_made_clips(env):
    client, sessions, studio = env
    sid = upload(client, finder="manual").json()["id"]
    seed_transcript(studio, sid)
    run_analyze(sessions, studio, sid, moments=[])
    d = client.get(f"/api/sources/{sid}").json()
    assert d["status"] == "ready" and d["clips"] == [] and d["message"].startswith("Add your clips")
    client.post(f"/api/sources/{sid}/make", json={"style": "auto", "clips": [{"start": 0, "end": 58}]})
    with sessions() as s:
        sources.claim_next(s)
    pipeline.cut_requested(studio, sessions, sid)

    r = client.post(f"/api/sources/{sid}/refind", json={"finder": "ai", "target_seconds": 30, "requested": 0})
    assert r.status_code == 200 and r.json()["status"] == "queued"
    run_analyze(sessions, studio, sid, [{"start_unit": 20, "end_unit": 24, "score": 8, "title": "New"}])
    d = client.get(f"/api/sources/{sid}").json()
    assert {c["origin"] for c in d["clips"]} == {"manual", "ai"} and d["target_seconds"] == 30


def test_make_rejects_bad_picks(env):
    client, sessions, studio = env
    sid = upload(client).json()["id"]
    assert client.post(f"/api/sources/{sid}/make", json={"clips": [{"start": 0, "end": 50}]}).status_code == 409
    seed_transcript(studio, sid)
    run_analyze(sessions, studio, sid, [])
    for clips in ([], [{"start": 0, "end": 3}], [{"start": 150, "end": 400}]):
        assert client.post(f"/api/sources/{sid}/make", json={"clips": clips}).status_code == 409
    assert client.post(f"/api/sources/{sid}/make", json={"style": "nope", "clips": [{"start": 0, "end": 50}]}
                       ).status_code == 409
    assert client.post("/api/sources/missing/make", json={"clips": []}).status_code == 404


def test_ai_mode_without_groq_key_fails_clearly(env):
    client, sessions, studio = env
    sid = upload(client).json()["id"]
    run_analyze(sessions, studio, sid, [])
    d = client.get(f"/api/sources/{sid}").json()
    assert d["status"] == "failed" and "GROQ_API_KEY_FILE" in d["error"]


def test_finder_error_fails_and_find_again_works(env):
    client, sessions, studio = env
    sid = upload(client).json()["id"]
    seed_transcript(studio, sid)

    async def broken(settings, prompt):
        return {"text": "sorry, no"}
    with sessions() as s:
        sources.claim_next(s)
    asyncio.run(pipeline.analyze(studio, sessions, sid, ask=broken))
    assert client.get(f"/api/sources/{sid}").json()["status"] == "failed"
    assert client.post(f"/api/sources/{sid}/refind", json={}).status_code == 200


def test_recover_interrupted(env):
    _, sessions, studio = env
    with sessions() as s:
        s.add_all([Source(id="a", file_name="a.mp4", status="analyzing"),
                   Source(id="b", file_name="b.mp4", status="cutting")])
        s.commit()
        assert sources.recover_interrupted(s) == 2
        assert s.get(Source, "a").status == "failed" and s.get(Source, "b").status == "cut_requested"


def test_video_preview_served(env):
    client, sessions, studio = env
    sid = upload(client, finder="manual").json()["id"]
    assert client.get(f"/api/sources/{sid}/video").status_code == 404  # not downloaded yet
    seed_transcript(studio, sid)
    run_analyze(sessions, studio, sid, [])
    r = client.get(f"/api/sources/{sid}/video", headers={"Range": "bytes=0-9"})
    assert r.status_code == 206 and len(r.content) == 10


# ADR-0009: raw Drive videos are deleted from disk a day after the video goes idle.

def _age(sessions, sid, hours):
    with sessions() as s:
        s.get(Source, sid).updated_at = utcnow() - timedelta(hours=hours)
        s.commit()


def test_purge_deletes_idle_raw_video_but_keeps_clips_and_transcript(env):
    client, sessions, studio = env
    sid = upload(client, finder="manual").json()["id"]
    seed_transcript(studio, sid)
    run_analyze(sessions, studio, sid, [])
    folder = sources.source_dir(studio, sid)
    assert (folder / "input" / "long.mp4").is_file()

    _age(sessions, sid, 23)
    with sessions() as s:
        assert sources.purge_raw_videos(s, studio) == []  # not a day old yet
    _age(sessions, sid, 25)
    with sessions() as s:
        assert sources.purge_raw_videos(s, studio) == [sid]
    assert not (folder / "input").exists() and (folder / sources.TRANSCRIPT).is_file()
    d = client.get(f"/api/sources/{sid}").json()
    assert d["status"] == "ready" and not d["downloaded"] and len(d["transcript"]) == 30


def test_purge_never_touches_active_videos_and_0_turns_it_off(env):
    client, sessions, studio = env
    sid = upload(client, finder="manual").json()["id"]
    video = sources.source_dir(studio, sid) / "input" / "long.mp4.part"
    video.parent.mkdir(parents=True)
    video.write_bytes(b"half")
    for status in ("queued", "analyzing", "cut_requested", "cutting"):
        with sessions() as s:
            s.get(Source, sid).status = status
            s.commit()
        _age(sessions, sid, 48)
        with sessions() as s:
            assert sources.purge_raw_videos(s, studio) == [], status
    with sessions() as s:
        s.get(Source, sid).status = "failed"
        s.commit()
    _age(sessions, sid, 48)
    with sessions() as s:
        assert sources.purge_raw_videos(s, studio.model_copy(update={"raw_video_keep_hours": 0})) == []
        assert sources.purge_raw_videos(s, studio) == [sid]  # a half download of a failed video goes too
    assert not video.exists()


def test_cut_after_purge_downloads_from_drive_again(env):
    client, sessions, studio = env
    sid = upload(client, finder="manual").json()["id"]
    seed_transcript(studio, sid)
    run_analyze(sessions, studio, sid, [])
    assert client.drive.downloads == 1
    _age(sessions, sid, 30)
    with sessions() as s:
        sources.purge_raw_videos(s, studio)
    r = client.post(f"/api/sources/{sid}/make", json={"style": "auto", "clips": [{"start": 0, "end": 58}]})
    assert r.status_code == 200
    with sessions() as s:
        sources.claim_next(s)
    pipeline.cut_requested(studio, sessions, sid, drive=client.drive)
    d = client.get(f"/api/sources/{sid}").json()
    assert client.drive.downloads == 2 and d["downloaded"] and d["status"] == "ready"
    assert [c["state"] for c in d["clips"]] == ["queued"]


def test_cut_after_purge_fails_clearly_when_drive_access_is_gone(env):
    client, sessions, studio = env
    sid = upload(client, finder="manual").json()["id"]
    seed_transcript(studio, sid)
    run_analyze(sessions, studio, sid, [])
    _age(sessions, sid, 30)
    with sessions() as s:
        sources.purge_raw_videos(s, studio)
    client.post(f"/api/sources/{sid}/make", json={"style": "auto", "clips": [{"start": 0, "end": 58}]})
    with sessions() as s:
        sources.claim_next(s)
    client.drive.files.clear()  # the file was unshared or deleted in Drive

    class Gone:
        def download(self, *a, **k):
            raise DriveError("Drive can't open this file")
    pipeline.cut_requested(studio, sessions, sid, drive=Gone())
    d = client.get(f"/api/sources/{sid}").json()
    assert d["status"] == "ready" and d["error"].startswith("could not fetch the video again")
    assert d["clips"][0]["state"] == "failed"  # she can tick it again once the file is shared back


def test_worker_purges_at_most_once_an_hour(env, monkeypatch):
    from app.worker import queue
    _, sessions, studio = env
    calls = []
    monkeypatch.setattr(sources, "purge_raw_videos", lambda s, settings: calls.append(1) or ["x"])
    monkeypatch.setattr(queue, "_last_purge", [0.0])
    assert queue.purge_due_raw_videos(studio, sessions, force=True) == ["x"]
    assert queue.purge_due_raw_videos(studio, sessions) == []  # within the hour: skipped
    assert len(calls) == 1

    def boom(s, settings):
        raise RuntimeError("disk")
    monkeypatch.setattr(sources, "purge_raw_videos", boom)
    assert queue.purge_due_raw_videos(studio, sessions, force=True) == []  # a cleanup error never stops the worker


def test_presenter_speed_per_clip_reaches_the_job(env):
    """ADR-0031: a speed per ticked clip (or the default) lands in input/speed.json; 1.0 writes nothing; 1.6 fails."""
    client, sessions, studio = env
    sid = upload(client, finder="manual").json()["id"]
    seed_transcript(studio, sid)
    run_analyze(sessions, studio, sid, moments=[])
    bad = {"style": "auto", "speed": 1.6, "clips": [{"start": 0, "end": 58}]}
    assert client.post(f"/api/sources/{sid}/make", json=bad).status_code == 409
    body = {"style": "auto", "speed": 1.1, "clips": [{"start": 0, "end": 58},
                                                    {"start": 120, "end": 172, "speed": 1.0}]}
    assert client.post(f"/api/sources/{sid}/make", json=body).status_code == 200
    with sessions() as s:
        sources.claim_next(s)
    pipeline.cut_requested(studio, sessions, sid)
    made = sorted((c for c in client.get(f"/api/sources/{sid}").json()["clips"] if c.get("job_id")),
                  key=lambda c: c["start"])
    first, second = (studio.root / "jobs" / c["job_id"] / "input" for c in made)
    assert json.loads((first / "speed.json").read_text()) == {"speed": 1.1}
    assert not (second / "speed.json").exists()
    assert client.get(f"/api/jobs/{made[0]['job_id']}").json()["speed"] == 1.1
    assert client.get(f"/api/jobs/{made[1]['job_id']}").json()["speed"] is None


def test_deleting_a_short_frees_its_clip(env):
    """A deleted short no longer leaves its clip on "Starting…": an AI clip goes back to the list, a manual one goes."""
    client, sessions, studio = env
    sid = upload(client, requested=10).json()["id"]
    seed_transcript(studio, sid)
    run_analyze(sessions, studio, sid, [{"start_unit": 0, "end_unit": 9, "score": 9, "title": "First"}])
    ai = client.get(f"/api/sources/{sid}").json()["clips"][0]
    body = {"style": "explainer", "clips": [{"id": ai["id"], "start": ai["start"], "end": ai["end"]},
                                            {"start": 120, "end": 172, "title": "Mine"}]}
    assert client.post(f"/api/sources/{sid}/make", json=body).status_code == 200
    with sessions() as s:
        sources.claim_next(s)
    pipeline.cut_requested(studio, sessions, sid)
    made = {c["origin"]: c["job_id"] for c in client.get(f"/api/sources/{sid}").json()["clips"] if c.get("job_id")}
    with sessions() as s:                                    # finished shorts, so they may be deleted
        for jid in made.values():
            s.get(Job, jid).status = "needs_human"
        s.commit()
    assert client.delete(f"/api/jobs/{made['ai']}").status_code == 204
    clips = client.get(f"/api/sources/{sid}").json()["clips"]
    back = next(c for c in clips if c["id"] == ai["id"])
    assert back["state"] == "suggested" and not back.get("job_id")
    assert client.post(f"/api/sources/{sid}/make",                          # and it can be made again
                       json={"style": "explainer", "clips": [{"id": ai["id"], "start": ai["start"],
                                                              "end": ai["end"]}]}).status_code == 200

    # an orphan left by an older build (job row gone, clip still linked) is freed when the worker starts
    with sessions() as s:
        s.delete(s.get(Job, made["manual"]))
        s.commit()
        assert sources.release_jobs(s) == 1
        assert sources.release_jobs(s) == 0
    assert not [c for c in client.get(f"/api/sources/{sid}").json()["clips"] if c["origin"] == "manual"]
