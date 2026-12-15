"""Targeted fixes (ADR-0022): notes pinned to moments, a copy of the earlier project, and a frame check that the
rest of the video did not change."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import fixes, jobs
from app.api.main import create_app
from app.db import JobStatus, init_db, make_engine
from app.worker.run_job import agent_prompt, create_fix, job_kind

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def make_video(path: Path, seconds: float = 6.0, box: tuple[float, float] | None = None) -> Path:
    """A test pattern; `box` draws a white box between two times (what a fix would change)."""
    vf = "null" if box is None else (
        f"drawbox=x=20:y=20:w=200:h=120:color=white:t=fill:enable='between(t,{box[0]},{box[1]})'")
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size=270x480:rate=30:d={seconds}",
                    "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


@pytest.fixture
def sessions(studio):
    return init_db(make_engine(studio.db_url))


def test_notes_are_checked_and_sorted():
    notes = fixes.clean_notes([{"at": 12, "text": " text too late "}, {"at": 3.04, "text": "typo"}], 40.0)
    assert notes == [{"at": 3.04, "text": "typo"}, {"at": 12.0, "text": "text too late"}]
    for bad in ([], [{"at": 50, "text": "x"}], [{"at": 1, "text": " "}], [{"text": "no time"}],
                [{"at": 1, "text": "x" * 501}], [{"at": i, "text": "x"} for i in range(13)]):
        with pytest.raises(fixes.FixError):
            fixes.clean_notes(bad, 40.0)


def test_note_windows_merge_when_they_overlap():
    notes = [{"at": 2.0, "text": "a"}, {"at": 3.5, "text": "b"}, {"at": 20.0, "text": "c"}]
    assert fixes.windows(notes, pad=1.0) == [(1.0, 4.5), (19.0, 21.0)]
    assert fixes.windows([{"at": 0.3, "text": "a"}], pad=1.0) == [(0.0, 1.3)]


@needs_ffmpeg
def test_a_change_at_the_note_passes(tmp_path: Path):
    old = make_video(tmp_path / "old.mp4")
    new = make_video(tmp_path / "new.mp4", box=(2.2, 2.8))
    report = fixes.check(old, new, [{"at": 2.5, "text": "add a label"}])
    assert report["ok"] is True and report["checked"] == 5 and report["changed_at"] == []
    assert report["max_diff"] < 1.0                                         # an unchanged frame is (nearly) equal


@needs_ffmpeg
def test_a_change_away_from_the_notes_fails(tmp_path: Path):
    old = make_video(tmp_path / "old.mp4")
    new = make_video(tmp_path / "new.mp4", box=(4.4, 5.6))
    report = fixes.check(old, new, [{"at": 1.0, "text": "typo"}])
    assert report["ok"] is False and 5.0 in report["changed_at"] and "outside the notes at" in report["reason"]


@needs_ffmpeg
def test_a_different_length_fails(tmp_path: Path):
    report = fixes.check(make_video(tmp_path / "a.mp4", 6), make_video(tmp_path / "b.mp4", 5), [{"at": 1, "text": "x"}])
    assert report["ok"] is False and "length changed" in report["reason"]


def earlier_job(root: Path, job_id: str = "j-old") -> Path:
    job = root / "jobs" / job_id
    for d in ("input", "work/open", "gfx/.studio", "gfx/.hyperframes/cache", "gfx/compositions", "edit", "out", "qa"):
        (job / d).mkdir(parents=True, exist_ok=True)
    (job / "input" / "clip.mp4").write_bytes(b"clip")
    (job / "input" / "style.md").write_text("style", encoding="utf-8")
    (job / "input" / "trim.json").write_text("{}", encoding="utf-8")
    (job / "work" / "plan.json").write_text('{"frame": "open"}', encoding="utf-8")
    (job / "work" / "open" / "index.html").write_text("<html>", encoding="utf-8")
    (job / "gfx" / "compositions" / "gfx.html").write_text("<div>", encoding="utf-8")
    (job / "gfx" / ".studio" / "gate.json").write_text('{"failed_checks": 3, "locked": true}', encoding="utf-8")
    (job / "edit" / "words_final.json").write_text("{}", encoding="utf-8")
    (job / "EDIT_LOG.md").write_text("scene 2 at 12 s is the list", encoding="utf-8")
    (job / "qa" / "VERIFY.md").write_text("verify", encoding="utf-8")
    (job / "qa" / "hf_gate.json").write_text('{"locked": true}', encoding="utf-8")
    (job / "out" / "short_v1.mp4").write_bytes(b"video")
    return job


def test_create_fix_copies_the_project_but_not_the_gate_or_caches(tmp_path: Path):
    old = earlier_job(tmp_path)
    notes = [{"at": 12.0, "text": "the list | comes in too late"}]
    job = create_fix(tmp_path, "j-fix", old, notes, "explainer", "test", "hyperframes")
    assert (job / "work" / "open" / "index.html").is_file() and (job / "gfx" / "compositions" / "gfx.html").is_file()
    assert (job / "edit" / "words_final.json").is_file() and (job / "input" / "clip.mp4").is_file()
    assert not (job / "gfx" / ".studio").exists() and not (job / "gfx" / ".hyperframes").exists()
    assert not (job / "qa" / "hf_gate.json").exists() and not (job / "input" / "trim.json").exists()
    assert (job / "input" / "previous" / "short_v1.mp4").read_bytes() == b"video"
    prev = job / "input" / "previous"
    assert (prev / "EDIT_LOG.md").is_file() and (prev / "VERIFY.md").is_file()
    assert not (job / "out" / "short_v1.mp4").exists()                     # the fix renders its own
    assert json.loads((job / "input" / "fix_notes.json").read_text(encoding="utf-8")) == notes
    brief = (job / "brief.md").read_text(encoding="utf-8")
    assert "- kind: fix" in brief and "- fix of: j-old" in brief
    assert "| 12.0 s | the list / comes in too late |" in brief
    assert "style file: input/style.md" in brief and "renderer: hyperframes" in brief
    assert job_kind(job) == "fix" and "training/FIX.md" in agent_prompt("jobs/j-fix", "fix")


def test_create_fix_needs_the_earlier_video(tmp_path: Path):
    old = earlier_job(tmp_path)
    (old / "out" / "short_v1.mp4").unlink()
    with pytest.raises(FileNotFoundError):
        create_fix(tmp_path, "j-fix", old, [{"at": 1, "text": "x"}], "explainer", "test")


@needs_ffmpeg
def test_fix_api_makes_a_fix_job_and_rejects_the_earlier_one(studio, sessions, clip):
    with sessions() as s:
        old = jobs.create(s, studio, clip, "explainer")
        jobs.claim_next(s)
        folder = jobs.job_dir(studio, old)
        make_video(folder / "out" / "short_v1.mp4", 6)
        (folder / "RESULT.json").write_text('{"status": "done", "qa_score": 8}', encoding="utf-8")
        jobs.finish(s, studio, old, {"ok": True})
    client = TestClient(create_app(studio))
    r = client.post(f"/api/jobs/{old.id}/fix", json={"notes": [{"at": 2.5, "text": "typo in the title"}]})
    assert r.status_code == 201, r.text
    new = r.json()
    assert new["kind"] == "fix" and new["parent_id"] == old.id and new["status"] == "queued"
    assert "2.5 s: typo in the title" in new["notes"]
    assert client.get(f"/api/jobs/{old.id}").json()["status"] == "rejected"
    bad = client.post(f"/api/jobs/{old.id}/fix", json={"notes": [{"at": 30, "text": "after the end"}]})
    assert bad.status_code == 409 and "outside the video" in bad.json()["detail"]


def test_fix_refuses_a_job_without_a_finished_video(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        with pytest.raises(jobs.JobError, match="only a finished video"):
            jobs.fix(s, studio, job.id, [{"at": 1, "text": "x"}])


def test_a_fix_that_changed_too_much_needs_a_person(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        jobs.claim_next(s)
        (jobs.job_dir(studio, job) / "RESULT.json").write_text('{"status": "done", "qa_score": 9}', encoding="utf-8")
        guard = {"ok": False, "reason": "the video also changed outside the notes at 31.0 s"}
        done = jobs.finish(s, studio, job, {"ok": True, "fix_guard": guard})
        assert done.status == JobStatus.NEEDS_HUMAN and "31.0 s" in done.error


@needs_ffmpeg
def test_run_guard_writes_its_report(tmp_path: Path):
    job = tmp_path / "jobs" / "j-fix"
    make_video(job / fixes.PREVIOUS_VIDEO)
    make_video(job / "out" / "short_v1.mp4", box=(2.2, 2.8))
    report = fixes.run_guard(job, [{"at": 2.5, "text": "x"}])
    assert report["ok"] is True
    assert json.loads((job / fixes.GUARD_FILE).read_text(encoding="utf-8"))["ok"] is True
    assert fixes.run_guard(tmp_path / "nothing", [{"at": 1, "text": "x"}]) is None
