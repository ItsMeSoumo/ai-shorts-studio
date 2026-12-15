"""Tests for the job tools: intake, cut_silence, qa_check, deliver. Media round trips need ffmpeg."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import cut_silence as cs
import deliver
import pytest
import qa_check as qa

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
TOOLS = Path(__file__).resolve().parent
FPS = 30


def W(w, s, e, **kw):
    return {"w": w, "s": s, "e": e, **kw}


# ---- cut_silence: pure logic --------------------------------------------------------------------------------------
def test_long_pauses_are_trimmed_short_ones_kept():
    words = [W("one", 0.50, 0.80), W("two", 0.90, 1.20), W("three", 2.50, 2.90)]   # 0.1 s gap kept, 1.3 s cut
    keep = cs.plan_ranges(words, duration=4.0)
    assert keep == [[11, 42], [70, 101]]            # 0.37-1.40 s and 2.33-3.37 s, on the frame grid
    assert cs.out_time(2.5, keep) == pytest.approx(42 / FPS - 11 / FPS + 2.5 - 70 / FPS, abs=1e-3)
    assert cs.out_time(1.8, keep) is None           # inside the cut


def test_measured_pauses_decide_and_close_ones_merge():
    words = [W("a", 0.2, 0.6), W("b", 1.0, 1.3), W("c", 2.4, 2.8)]
    silences = [[0.6, 0.95], [1.3, 1.7], [1.75, 2.35], [2.8, 3.5]]   # 1.3-2.35 is one pause; the tail is not a cut
    keep = cs.plan_ranges(words, duration=3.5, silences=silences)
    assert len(keep) == 2 and keep[0][1] == cs._ceil(1.3 + cs.PAD_OUT) and keep[1][0] == cs._floor(2.35 - cs.PAD_IN)


def test_drop_removes_a_restart_and_forces_a_cut():
    words = [W("the", 0.5, 0.7), W("uh", 0.8, 0.9), W("the", 1.0, 1.2), W("home", 1.25, 1.6)]
    keep = cs.plan_ranges(words, duration=3.0, drops=[(0.45, 0.95)])
    assert keep[0][0] == cs._floor(1.0 - cs.HEAD)      # starts at the second "the"
    assert len(keep) == 1


def test_words_in_a_cut_are_reported_not_moved():
    keep = [[0, 30], [60, 90]]
    words = [W("a", 0.2, 0.5), W("b", 0.9, 1.1), W("c", 2.2, 2.5)]   # b straddles the cut at 1.0 s
    final, cut = cs.remap(words, keep, ["a", "b", "c"])
    assert [w["w"] for w in final] == ["a", "c"] and cut[0]["w"] == "b"
    assert final[1]["s"] == pytest.approx(1.0 + 0.2, abs=1e-3)


def test_caption_text_comes_from_the_first_transcript():
    merged = [W("first", 0, 1), W("the", 1, 2), W("person", 2, 3)]
    ref = [W("First", 0, 1), W("The", 1, 2), W("person,", 2, 3)]
    assert cs.first_transcript_text(merged, ref) == ["First", "The", "person,"]
    assert cs.first_transcript_text(merged, [W("x", 0, 1)]) == ["first", "the", "person"]   # no clean match


# ---- qa_check: file-based checks ----------------------------------------------------------------------------------
def _gfx(tmp: Path, frame: str = "open") -> Path:
    comp = tmp / "gfx" / "compositions"
    comp.mkdir(parents=True)
    (comp / "s1.html").write_text(".t { font-size: 96px; } .s { font-size: 40px; }\n"
                                  "tl.fromTo('.t',{opacity:0},{opacity:1,duration:0.13,ease:'power2.out'},0);",
                                  encoding="utf-8")
    (tmp / "gfx" / "index.html").write_text("tl.fromTo('#sp',{scale:1},{scale:1.04,duration:4,ease:'none'},0);",
                                            encoding="utf-8")
    (tmp / "gfx" / "compose.json").write_text(json.dumps({"style": "explainer", "frame": frame}), encoding="utf-8")
    return tmp / "gfx"


def test_sizes_and_motion_are_reported_not_judged(tmp_path):
    gfx = _gfx(tmp_path)
    sizes, motion = qa.check_sizes(gfx), qa.check_motion(gfx)
    assert sizes["ok"] is True and "s1 40-96" in sizes["result"]
    assert motion["ok"] is True and "none" in motion["result"] and "power2.out" in motion["result"]


def test_style_accepts_only_the_open_frame(tmp_path):
    assert qa.check_style(_gfx(tmp_path))["ok"] is True
    style = qa.check_style(_gfx(tmp_path / "old", frame="letterbox"))
    assert style["ok"] is False and "only frame 'open'" in style["result"]


def test_gate_and_safe_zone_rows(tmp_path):
    (tmp_path / "qa").mkdir()
    (tmp_path / "qa" / "hf_gate.json").write_text(json.dumps({
        "rendered_via_gate": True, "last_check": {"ok": True, "errors": 0, "warnings": 2,
                                                  "warning_codes": {"outside_safe_zone": 2}}}), encoding="utf-8")
    gate, safe = qa.check_gate(tmp_path)
    assert gate["ok"] is True and safe["ok"] is False


def test_markdown_rows():
    md = qa.markdown([qa.row("2", "Loudness", True, "-14.1 LUFS"), qa.row("3", "A/V sync", None, "no voice")], "v.mp4")
    assert "| 2 | Loudness | -14.1 LUFS | ✓ |" in md and "not measured" in md


# ---- deliver ------------------------------------------------------------------------------------------------------
def test_srt_and_post_copy(tmp_path, monkeypatch):
    (tmp_path / "edit").mkdir()
    (tmp_path / "work").mkdir()
    (tmp_path / "out").mkdir()
    words = [W("Same", 0.2, 0.5), W("home,", 0.55, 0.9), W("different", 1.4, 1.9), W("risk.", 1.95, 2.3)]
    (tmp_path / "edit" / "words_final.json").write_text(json.dumps({"words": words}), encoding="utf-8")
    (tmp_path / "work" / "plan.json").write_text(json.dumps({
        "duration": 3.0, "frame": "open", "title": "Same home, different risk"}), encoding="utf-8")
    assert deliver.write_srt(tmp_path) == 2
    srt = (tmp_path / "out" / "captions.srt").read_text(encoding="utf-8")
    assert "00:00:00,200 -->" in srt and "Same home," in srt
    monkeypatch.setattr(deliver, "DISCLAIMER_FILE", tmp_path / "none.txt")
    assert deliver.post_copy(tmp_path) is True
    text = (tmp_path / "out" / "post_copy_draft.md").read_text(encoding="utf-8")
    assert "Same home, different risk" in text and "TODO (06_compliance.md rule 3)" in text
    assert deliver.post_copy(tmp_path) is False          # never overwrites the editor's draft


def test_close_listen_words_share_a_snippet():
    items = [W("term", 23.9, 24.1), W("bet", 24.15, 24.3), W("a", 29.9, 30.0), W("place", 30.0, 30.1),
             W("One", 3.6, 3.8)]
    assert [len(g) for g in deliver.listen_groups(items)] == [1, 2, 2]


# ---- media round trip ----------------------------------------------------------------------------------------------
def _make_clip(path: Path, seconds: float = 4.0) -> None:
    """Grey test picture; a 440 Hz tone at 0.5-1.2 s and 2.5-3.2 s over -70 dB noise (speech-like bursts)."""
    tone = "0.3*sin(2*PI*440*t)*(between(t,0.5,1.2)+between(t,2.5,3.2))+0.0003*(random(0)-0.5)"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=gray:s=320x180:r={FPS}:d={seconds}",
                    "-f", "lavfi", "-i", f"aevalsrc='{tone}':s=48000:d={seconds}", "-shortest", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)


@pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")
def test_intake_then_cut_round_trip(tmp_path):
    job = tmp_path / "job"
    (job / "input").mkdir(parents=True)
    (job / "edit").mkdir()
    _make_clip(job / "input" / "clip.mp4")
    run = [sys.executable, "-I", str(TOOLS / "intake.py"), "run", str(job), "--no-words"]
    out = subprocess.run(run, capture_output=True, text=True, check=True).stdout
    assert "fps 30.0 real" in out and (job / "qa" / "contact_sheet.png").is_file()
    intake = json.loads((job / "qa" / "intake.json").read_text(encoding="utf-8"))
    assert intake["green_screen"] is False and intake["video"]["frames"] == 120

    words = [W("hello", 0.5, 1.2), W("again", 2.5, 3.2)]
    (job / "edit" / "words_src.json").write_text(json.dumps({"words": words, "listen": []}), encoding="utf-8")
    subprocess.run([sys.executable, "-I", str(TOOLS / "cut_silence.py"), "plan", str(job)], check=True,
                   capture_output=True)
    res = subprocess.run([sys.executable, "-I", str(TOOLS / "cut_silence.py"), "apply", str(job)],
                         capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr
    cut = json.loads((job / "work" / "plan_cut.json").read_text(encoding="utf-8"))
    assert cut["picture_frames"] == cut["frames"] < 120 and all(e["quiet"] for e in cut["edges"])
    final = json.loads((job / "edit" / "words_final.json").read_text(encoding="utf-8"))["words"]
    assert final[1]["s"] < 2.5 and final[1]["src_s"] == 2.5


@pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")
def test_a_dim_teal_backdrop_is_a_green_screen(tmp_path):
    """the presenter's backdrop is about rgb(25, 88, 72): a plain "g > r + 40" rule found 0 % on it (job 02abca)."""
    import intake
    clip = tmp_path / "teal.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x195848:s=320x180:r={FPS}:d=2",
                    "-pix_fmt", "yuv420p", str(clip)], check=True)
    assert intake.green_share(clip, 2.0) > 0.9
    grey = tmp_path / "grey.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=gray:s=320x180:r={FPS}:d=2",
                    "-pix_fmt", "yuv420p", str(grey)], check=True)
    assert intake.green_share(grey, 2.0) == 0.0


@pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")
def test_frame_fill_finds_an_empty_band(tmp_path):
    video = tmp_path / "v.mp4"
    # top 1300 px textured, bottom 620 px flat navy for 2 s
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=1080x1300:r={FPS}:d=2",
                    "-f", "lavfi", "-i", f"color=c=0x0B1B3A:s=1080x620:r={FPS}:d=2", "-filter_complex",
                    "[0][1]vstack", "-pix_fmt", "yuv420p", str(video)], check=True)
    fill = qa.check_fill(video)
    assert fill["ok"] is False and "y~13" in fill["result"]
