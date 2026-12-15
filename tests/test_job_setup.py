from pathlib import Path

import pytest

from app.worker.run_job import available_styles, create_job, to_jsonable


def test_create_job_copies_clip_and_sidecars(tmp_path: Path):
    root = tmp_path / "studio"
    src = tmp_path / "src"
    src.mkdir()
    (src / "clip.mp4").write_bytes(b"\x00\x01")
    (src / "words.json").write_text("{}", encoding="utf-8")
    job = create_job(root, "j1", src / "clip.mp4", "explainer", "test", "keep it calm")
    assert (job / "input" / "clip.mp4").read_bytes() == b"\x00\x01"
    assert (job / "input" / "words.json").is_file()
    assert not (job / "input" / "meta.json").exists()
    for sub in ("work", "qa", "out"):
        assert (job / sub).is_dir()
    brief = (job / "brief.md").read_text(encoding="utf-8")
    assert "style: explainer" in brief and "mode: test" in brief and "keep it calm" in brief
    assert "input/words.json" in brief


def test_create_job_copies_trim_but_does_not_name_it_in_the_brief(tmp_path: Path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "clip.mp4").write_bytes(b"padded")
    (src / "trim.json").write_text('{"clip": "clip.mp4", "offset": 3, "duration": 50}', encoding="utf-8")
    job = create_job(tmp_path / "studio", "j1", src / "clip.mp4", "explainer", "test")
    assert (job / "input" / "trim.json").is_file()
    assert "trim.json" not in (job / "brief.md").read_text(encoding="utf-8")


def test_create_job_records_renderer(tmp_path: Path):
    src = tmp_path / "clip.mp4"
    src.write_bytes(b"x")
    job = create_job(tmp_path, "j1", src, "explainer", "test", renderer="hyperframes")
    assert "renderer: hyperframes" in (job / "brief.md").read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        create_job(tmp_path, "j2", src, "explainer", "test", renderer="flash")


def test_create_job_refuses_existing(tmp_path: Path):
    src = tmp_path / "clip.mp4"
    src.write_bytes(b"x")
    create_job(tmp_path, "j1", src, "explainer", "test")
    with pytest.raises(FileExistsError):
        create_job(tmp_path, "j1", src, "explainer", "test")


def test_available_styles_real_repo():
    root = Path(__file__).resolve().parent.parent
    styles = available_styles(root)
    assert {"explainer", "kinetic-story", "open"} <= set(styles)
    assert "README" not in styles and "EFFECTS" not in styles and "_TEMPLATE" not in styles


def test_to_jsonable_truncates_and_handles_objects():
    out = to_jsonable({"a": "x" * 5000, "b": object(), "c": [1, None]}, limit=10)
    assert out["a"].startswith("x" * 10) and "+4990 chars" in out["a"]
    assert isinstance(out["b"], str) and out["c"] == [1, None]


def test_brief_renderer_and_gate_report(tmp_path: Path):
    import json

    from app.worker.run_job import brief_renderer, gate_report

    src = tmp_path / "clip.mp4"
    src.write_bytes(b"x")
    job = create_job(tmp_path, "j1", src, "explainer", "test", renderer="hyperframes")
    assert brief_renderer(job) == "hyperframes"
    assert gate_report(job) is None                       # the gate never ran
    (job / "qa" / "hf_gate.json").write_text(json.dumps({
        "version": "0.9.97", "checks": 2, "failed_checks": 1, "locked": False,
        "last_check": {"ok": True, "errors": 0, "warnings": 4, "warning_codes": {"outside_safe_zone": 4}},
        "snapshots": 1, "last_snapshot": {"out_dir": "jobs/j1/qa/snapshots"},
        "rendered_via_gate": True, "render_seconds": 241.0}), encoding="utf-8")
    g = gate_report(job)
    assert g["rendered_via_gate"] is True and g["last_check_ok"] is True and g["warnings"] == 4
    assert g["snapshot_dir"] == "jobs/j1/qa/snapshots" and g["render_seconds"] == 241.0
    (job / "qa" / "hf_gate.json").write_text("{broken", encoding="utf-8")
    assert gate_report(job) == {"unreadable": True, "rendered_via_gate": False}
