"""QA 17 (Soumodeep 2026-12-02): layout shares of a short against the style's targets, and the RNNoise denoise step."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audio_master  # noqa: E402
import layout_shares  # noqa: E402

STYLE = """---
id: explainer
---
# Style
```yaml
layout_shares:
  broll: [50, 60]
  broll_full: [25, 35]
  presenter: [20, 30]
```
"""


def job(tmp_path, entries, style=STYLE):
    (tmp_path / "work").mkdir()
    (tmp_path / "input").mkdir()
    (tmp_path / "work" / "layouts.json").write_text(json.dumps(entries), encoding="utf-8")
    (tmp_path / "input" / "style.md").write_text(style, encoding="utf-8")
    return tmp_path


def test_targets_come_from_the_styles_yaml_block():
    assert layout_shares.targets(STYLE) == {"broll": (50, 60), "broll_full": (25, 35), "presenter": (20, 30)}
    assert layout_shares.targets("# no yaml") == {}


def test_shares_and_the_broll_group():
    entries = [{"start": 0, "end": 3, "layout": "presenter"}, {"start": 3, "end": 6, "layout": "broll_full"},
               {"start": 6, "end": 8, "layout": "broll_split"}, {"start": 8, "end": 10, "layout": "visual"}]
    s = layout_shares.shares(entries, 10)
    assert s["percent"]["broll"] == 50.0 and s["percent"]["broll_full"] == 30.0 and s["coverage"] == 1.0


def test_overlaps_are_not_counted_twice_in_coverage():
    entries = [{"start": 0, "end": 6, "layout": "presenter"}, {"start": 4, "end": 8, "layout": "visual"}]
    s = layout_shares.shares(entries, 10)
    assert s["coverage"] == 0.8


def test_unknown_layout_is_refused():
    with pytest.raises(ValueError):
        layout_shares.shares([{"start": 0, "end": 1, "layout": "split"}], 10)


def test_passes_inside_the_targets(tmp_path):
    j = job(tmp_path, [
        {"start": 0, "end": 2.5, "layout": "presenter"}, {"start": 2.5, "end": 5.5, "layout": "broll_full"},
        {"start": 5.5, "end": 8, "layout": "broll_split"}, {"start": 8, "end": 10, "layout": "visual"},
    ])
    ok, text, data = layout_shares.check(j, 10)
    assert ok is True and "broll 55%" in text and data["targets"]["broll"] == [50.0, 60.0]


def test_too_little_broll_fails_like_the_2026_12_02_test(tmp_path):
    j = job(tmp_path, [
        {"start": 0, "end": 3, "layout": "broll_behind"}, {"start": 3, "end": 30, "layout": "presenter"},
    ])
    ok, text, _ = layout_shares.check(j, 30)
    assert ok is False and "broll 10% (target 50-60%)" in text and "presenter 90% (target 20-30%)" in text


def test_short_coverage_fails(tmp_path):
    j = job(tmp_path, [
        {"start": 0, "end": 5.5, "layout": "broll_full"}, {"start": 5.5, "end": 8, "layout": "presenter"},
    ])
    ok, text, _ = layout_shares.check(j, 10)
    assert ok is False and "covers only 80%" in text


def test_missing_file_is_not_measured(tmp_path):
    ok, text, _ = layout_shares.check(tmp_path, 10)
    assert ok is None and "missing" in text


def test_no_targets_is_informational(tmp_path):
    j = job(tmp_path, [{"start": 0, "end": 10, "layout": "presenter"}], style="# no targets")
    ok, text, _ = layout_shares.check(j, 10)
    assert ok is True and "sets no targets" in text


def test_the_rnnoise_model_ships_with_its_licence_note():
    assert audio_master.RNNOISE_MODEL.is_file()
    assert audio_master.RNNOISE_MODEL.read_text(encoding="utf-8").startswith("rnnoise-nu model file version")
    assert (audio_master.RNNOISE_MODEL.parent / "LICENCES.md").is_file()


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_denoise_runs_and_master_reports_it(tmp_path):
    src = tmp_path / "voice.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=3",
                    "-f", "lavfi", "-i", "anoisesrc=amplitude=0.01:duration=3", "-filter_complex",
                    "[0:a]volume=0.05[s];[s][1:a]amix=inputs=2", "-ar", "48000", str(src)], check=True)
    out = audio_master.denoise(src, tmp_path / "clean.wav")
    assert out.is_file() and out != src
    assert audio_master.denoise(src, tmp_path / "x.wav", model=tmp_path / "none.rnnn") == src   # no model: as is
    result = audio_master.master(src, tmp_path / "out.wav")
    # A tone is not speech, so RNNoise may thin it: the plain master is kept only when it fails fewer checks (and the
    # report says why); otherwise the denoised one stays. Either way one output file, no leftovers.
    if result["denoise"] is None:
        assert "RNNoise result failed" in result["denoise_dropped"]
    else:
        assert result["denoise"]["model"] == "sh.rnnn" and "denoise_dropped" not in result
    assert not list(tmp_path.glob("out.*.wav")) and (tmp_path / "out.wav").is_file()


def test_rnnoise_is_mixed_with_the_original():
    assert 0.5 <= audio_master.RNNOISE_MIX < 1.0        # fully wet sounded robotic (Soumodeep, 2026-12-02)


def test_rnnoise_result_is_kept_when_it_passes(tmp_path, monkeypatch):
    calls = []

    def fake(src, out, channels, model):
        calls.append(model)
        return {"failed": [], "denoise": {"model": "sh.rnnn"} if model else None}

    monkeypatch.setattr(audio_master, "_master_once", fake)
    assert audio_master.master(tmp_path / "v.wav", tmp_path / "o.wav")["denoise"] == {"model": "sh.rnnn"}
    assert calls == [audio_master.RNNOISE_MODEL]                     # no second pass when the first one passes
