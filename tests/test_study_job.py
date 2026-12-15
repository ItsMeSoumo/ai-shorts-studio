"""ADR-0017 phase 2: a study is a job folder whose brief says `kind: study`, run by the analyst prompt."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app.worker import run_job

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import reference_study as rs  # noqa: E402


def test_create_study_makes_a_study_job(tmp_path: Path):
    ref = tmp_path / "ref.mp4"
    ref.write_bytes(b"\x00" * 16)
    job = run_job.create_study(tmp_path, "study-1", ref, "more B-roll, less presenter")
    assert (job / "input" / "ref.mp4").is_file()
    assert (job / "study").is_dir() and (job / "out").is_dir()
    brief = (job / "brief.md").read_text(encoding="utf-8")
    assert "- kind: study" in brief and "- reference: input/ref.mp4" in brief and "less presenter" in brief
    assert run_job.job_kind(job) == "study"
    with pytest.raises(FileExistsError):
        run_job.create_study(tmp_path, "study-1", ref)


def test_edit_jobs_keep_the_editor_prompt(tmp_path: Path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"\x00" * 16)
    job = run_job.create_job(tmp_path, "edit-1", clip, "explainer", "test")
    assert run_job.job_kind(job) == "edit"
    assert run_job.job_kind(tmp_path / "missing") == "edit"
    edit = run_job.agent_prompt("jobs/edit-1", "edit")
    study = run_job.agent_prompt("jobs/study-1", "study")
    assert "short-editor skill" in edit and "training/STUDY.md" not in edit
    assert "training/STUDY.md" in study and "not the editing runbook" in study
    assert "jobs/study-1/RESULT.json" in study


def test_the_study_runbook_and_claude_md_point_at_each_other():
    root = Path(__file__).resolve().parents[1]
    assert (root / "training" / "STUDY.md").is_file()
    assert "training/STUDY.md" in (root / "CLAUDE.md").read_text(encoding="utf-8")


SHOTS = [{"start": 0.0, "end": 2.0, "length": 2.0}, {"start": 2.0, "end": 5.0, "length": 3.0},
         {"start": 5.0, "end": 9.0, "length": 4.0}, {"start": 9.0, "end": 10.0, "length": 1.0}]


def test_layout_shares_does_the_arithmetic():
    labels = [{"shot": 0, "layout": "speaker_text", "speaker_visible": True},
              {"shot": 1, "layout": "broll", "speaker_visible": False},
              {"shot": 2, "layout": "broll"},
              {"shot": 3, "layout": "end_card", "speaker_visible": False}]
    res = rs.layout_shares(SHOTS, labels)
    assert res["share_percent"]["broll"] == 70.0 and res["share_percent"]["speaker_text"] == 20.0
    assert res["share_percent"]["split"] == 0.0 and res["speaker_visible_percent"] == 20.0
    assert res["visual_changes"] == 3 and res["longest_without_change"] == 4.0


def test_layout_shares_refuses_gaps_and_unknown_layouts():
    with pytest.raises(ValueError, match="no label for shots"):
        rs.layout_shares(SHOTS, [{"shot": 0, "layout": "broll"}])
    labels = [{"shot": i, "layout": "broll"} for i in range(4)]
    labels[2]["layout"] = "talking_head"
    with pytest.raises(ValueError, match="unknown layouts"):
        rs.layout_shares(SHOTS, labels)
