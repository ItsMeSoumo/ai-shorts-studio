"""ADR-0028: self-made SFX placed on checked cues under the voice (tools/sfx.py, QA 19), and the style's sound settings
(music moods, SFX on or off) that QA 18 and 19 hold every short to."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import music  # noqa: E402
import sfx  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


@pytest.fixture(scope="module")
def sfx_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("sfx")
    subprocess.run([sys.executable, str(ROOT / "assets" / "sfx" / "make_sfx.py"), str(out)], check=True)
    return out


def test_plan_rotates_pops_and_lines_up_a_whoosh_peak(sfx_dir):
    cues = [{"t": 2.0, "kind": "pop"}, {"t": 5.0, "kind": "pop"}, {"t": 9.0, "kind": "whoosh"},
            {"t": 12.0, "kind": "pop"}]
    p = sfx.plan(cues, 30.0, sfx_dir)
    assert [c["file"] for c in p if c["kind"] == "pop"] == ["pop_a", "pop_b", "pop_c"]
    whoosh = next(c for c in p if c["kind"] == "whoosh")
    assert whoosh["start"] == pytest.approx(9.0 - 0.36)                  # its peak lands on the cue


@pytest.mark.parametrize("cues,msg", [
    ([{"t": 1, "kind": "ding"}], "kind must be"),
    ([{"t": 99, "kind": "pop"}], "outside the short"),
    ([{"t": 1.0, "kind": "pop"}, {"t": 1.1, "kind": "tick"}], "closer than"),
    ([{"t": float(i), "kind": "tick"} for i in range(10)], "too busy"),
])
def test_bad_cue_lists_are_refused(sfx_dir, cues, msg):
    with pytest.raises(sfx.SfxError, match=msg):
        sfx.plan(cues, 10.0, sfx_dir)


def test_missing_files_are_named(tmp_path):
    with pytest.raises(sfx.SfxError, match="make_sfx.py"):
        sfx.plan([{"t": 1, "kind": "pop"}], 10.0, tmp_path)


@needs_ffmpeg
def test_mix_keeps_the_voice_at_minus_14(tmp_path, sfx_dir):
    voice = tmp_path / "voice.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=200:duration=8",
                    "-af", "volume=0.2", "-ar", "48000", str(voice)], check=True)
    cues = tmp_path / "sfx.json"
    cues.write_text(json.dumps([{"t": 1.0, "kind": "whoosh"}, {"t": 4.0, "kind": "pop"}]), encoding="utf-8")
    r = sfx.mix(voice, cues, tmp_path / "out.wav", sfx_dir)
    assert len(r["cues"]) == 2 and abs(r["after"]["lufs"] + 14) <= 1 and r["failed"] == []
    assert all(c["gain_db"] < 0 for c in r["cues"])                     # each sound sits under the voice


def test_qa_row_follows_the_style(tmp_path):
    job = tmp_path / "job"
    (job / "qa").mkdir(parents=True)
    assert sfx.qa_row(job, None)[0] is True                             # not set, none used: fine
    assert sfx.qa_row(job, True)[0] is False                            # asked for, missing
    (job / "qa" / "sfx.json").write_text(json.dumps({"cues": [{"kind": "pop"}], "failed": []}), encoding="utf-8")
    assert sfx.qa_row(job, True) == (True, "1 self-made SFX (1 pop)")
    assert sfx.qa_row(job, False)[0] is False                           # switched off, but used


STYLE = "---\nid: explainer\nname: E\nmusic: [\"calm\", \"warm\"]\nsfx: true\n---\n# rules\n"


def test_style_sound_reads_the_header():
    assert music.style_sound(STYLE) == (["calm", "warm"], True)
    assert music.style_sound("---\nid: x\nmusic: none\nsfx: false\n---\n") == ([], False)
    assert music.style_sound("# no header") == (None, None)


def test_music_qa_row_needs_a_bed_only_when_the_library_has_one(tmp_path):
    job = tmp_path / "job"
    (job / "input").mkdir(parents=True)
    (job / "input" / "style.md").write_text(STYLE, encoding="utf-8")
    ok, text = music.qa_row(job, lib=tmp_path)
    assert ok is True and "no licensed calm/warm track" in text         # empty library: no music is right
    (tmp_path / "music.json").write_text(json.dumps([{"id": "pixabay-1", "mood": "calm"}]), encoding="utf-8")
    ok, text = music.qa_row(job, lib=tmp_path)
    assert ok is False and "run tools/music.py mix" in text             # a fitting track exists: use it


def test_api_sound_settings_are_live(studio):
    client = TestClient(create_app(studio))
    r = client.put("/api/styles/explainer/sound", json={"music": ["calm", "hopeful"], "sfx": True})
    assert r.status_code == 200, r.text
    assert client.get("/api/styles/explainer").json()["sound"] == {"music": ["calm", "hopeful"], "sfx": True}
    text = client.get("/api/styles/explainer/text").json()["text"]
    assert music.style_sound(text) == (["calm", "hopeful"], True)
    assert client.put("/api/styles/explainer/sound", json={"music": ["loud"], "sfx": False}).status_code == 409
    client.put("/api/styles/explainer/sound", json={"music": [], "sfx": False})
    assert client.get("/api/styles/explainer").json()["sound"] == {"music": [], "sfx": False}
    assert isinstance(client.get("/api/music").json(), list)


def test_the_explainer_asks_for_calm_music_and_sfx():
    text = (ROOT / "training" / "styles" / "explainer.md").read_text(encoding="utf-8")
    assert music.style_sound(text) == (["calm", "warm", "hopeful"], True)
