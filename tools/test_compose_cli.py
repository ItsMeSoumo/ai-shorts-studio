"""The compose CLI: a valid plan writes <job>/gfx; a bad plan exits 2 with the reason."""
import json

import compose as cli


def setup(tmp_path, monkeypatch):
    root = tmp_path / "studio"
    (root / "assets" / "fonts").mkdir(parents=True)
    (root / "assets" / "fonts" / "Inter[opsz,wght].ttf").write_bytes(b"font")
    (root / "assets" / "fonts" / "PlayfairDisplay-Italic[wght].ttf").write_bytes(b"serif")
    job = root / "jobs" / "j1"
    (job / "work").mkdir(parents=True)
    (job / "brief.md").write_text("# Brief", encoding="utf-8")
    (job / "work" / "words.json").write_text(json.dumps({"words": [{"w": "Hi", "s": 0.2, "e": 0.5}]}), encoding="utf-8")
    (job / "work" / "presenter.webm").write_bytes(b"v")
    (job / "work" / "voice.wav").write_bytes(b"a")
    (job / "work" / "open").mkdir()
    (job / "work" / "open" / "index.html").write_text(
        '<div id="main" data-composition-id="main" data-duration="2.0" data-width="1080" data-height="1920"></div>'
        '<script src="assets/gsap.min.js"></script><script>window.__timelines["main"]=gsap.timeline();</script>',
        encoding="utf-8")
    gsap = tmp_path / "gsap.min.js"
    gsap.write_text("//", encoding="utf-8")
    monkeypatch.setenv("STUDIO_ROOT", str(root))
    monkeypatch.setenv("GSAP_JS_FILE", str(gsap))
    plan = {"style": "kinetic-story", "duration": 2.0, "words": "work/words.json",
            "media": {"presenter": "work/presenter.webm", "voice": "work/voice.wav"}}
    return job, plan


def test_cli_composes_into_job_gfx(tmp_path, monkeypatch, capsys):
    job, plan = setup(tmp_path, monkeypatch)
    (job / "work" / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    assert cli.main([str(job / "work" / "plan.json")]) == 0
    assert (job / "gfx" / "index.html").is_file()
    assert "hf_gate.py check" in capsys.readouterr().out


def test_cli_reports_plan_errors(tmp_path, monkeypatch, capsys):
    job, plan = setup(tmp_path, monkeypatch)
    (job / "work" / "plan.json").write_text(json.dumps({**plan, "duration": 2.01}), encoding="utf-8")
    assert cli.main([str(job / "work" / "plan.json")]) == 2
    assert "PLAN ERROR" in capsys.readouterr().out


def test_cli_missing_plan_is_a_plan_error(tmp_path, monkeypatch, capsys):
    job, _ = setup(tmp_path, monkeypatch)
    assert cli.main([str(job / "work" / "nope.json")]) == 2
    assert "plan file not found" in capsys.readouterr().out
