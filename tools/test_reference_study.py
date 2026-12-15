"""tools/reference_study.py (ADR-0017): the measurements a style is trained from."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_study as rs  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def test_shots_from_cuts_merges_flashes_and_reports_pacing():
    res = rs.shots_from_cuts([2.0, 2.1, 4.5, 0.0, 9.9, 12.0], duration=10.0)
    assert [s["start"] for s in res["shots"]] == [0.0, 2.0, 4.5, 9.9]      # 2.1 is a flash, 0/12 are outside
    assert res["count"] == 4 and res["cuts"] == 3
    assert res["longest"] == 5.4 and res["shortest"] == 0.1
    assert res["average"] == 2.5 and res["cuts_per_second"] == 0.3


def test_frame_signals_finds_the_dominant_colour():
    f = np.zeros((40, 40, 3), np.uint8)
    f[:, :30] = (30, 60, 200)                      # 75 % blue
    sig = rs.frame_signals(f)
    assert sig["colours"][0]["share"] == 0.75
    assert sig["colours"][0]["hex"] == "#1030d0"   # quantised to 8 levels per channel
    assert sig["saturation"] > 100


def test_text_probe_measures_ink_in_1080_pixels():
    f = np.full((216, 384, 3), 20, np.uint8)        # 1920x1080 scaled by 0.2
    f[40:60, 50:150] = 240                          # one line of "text", 20 px tall
    f[80:90, 50:120] = 240                          # a second, smaller line
    res = rs.text_probe(f, mode="light")
    assert res["found"] and res["ink_hex"] == "#f0f0f0"
    assert res["box_1080"] == [141, 112, 281, 141]  # scaled to a 1080-wide frame (x 2.8125; 112.5 rounds to even)
    assert res["line_heights_1080"] == [56, 28]
    assert rs.text_probe(np.full((50, 50, 3), 20, np.uint8))["found"] is False


def test_bed_under_voice_and_cut_bursts():
    db = np.array([-60.0] * 30 + [-18.0] * 60 + [-80.0] * 10)       # bed, voice, digital silence
    res = rs.bed_under_voice(db)
    assert res == {"voice_dbfs": -18.0, "bed_dbfs": -60.0, "bed_under_voice_db": 42.0}
    assert rs.bed_under_voice(np.array([-90.0] * 5))["bed_under_voice_db"] is None
    hf = np.full(100, -50.0)
    hf[20] = -38.0                                  # burst at 2.0 s
    res = rs.bursts_at_cuts(hf, [2.0, 6.0])
    assert res["cuts_with_burst"] == 1 and res["times"] == [2.0]


def _texture(w=360, h=200, seed=1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    small = rng.integers(0, 255, (h // 8, w // 8), np.uint8)
    return np.asarray(Image.fromarray(small).resize((w, h), Image.NEAREST))


def _zoom(g: np.ndarray, s: float) -> np.ndarray:
    H, W = g.shape
    w, h = W / s, H / s
    x0, y0 = (W - w) / 2, (H - h) / 2
    return np.asarray(Image.fromarray(g).crop((x0, y0, x0 + w, y0 + h)).resize((W, H), Image.BILINEAR))


def test_camera_measures_a_push_in_and_a_still_shot():
    pytest.importorskip("cv2")
    base = _texture()
    push = [_zoom(base, 1.0 + 0.01 * i) for i in range(11)]          # 1 % per frame -> about 10.5 % in total
    res = rs.camera_move(push, fps=10)
    assert res["kind"] == "push in" and 1.08 < res["scale"] < 1.13 and res["unsure_steps"] == 0
    still = rs.camera_move([base] * 6, fps=10)
    assert still["kind"] == "static" and still["scale"] == 1.0
    flat = rs.camera_move([np.full((200, 360), 128, np.uint8)] * 4, fps=10)
    assert flat["kind"] == "unclear"                                  # nothing to track is not "static"


@pytest.mark.skipif(not HAS_FFMPEG, reason="needs ffmpeg")
def test_run_measures_a_two_shot_video(tmp_path: Path):
    video = tmp_path / "ref.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc=size=320x180:rate=25:duration=2",
                    "-f", "lavfi", "-i", "color=c=red:size=320x180:rate=25:duration=2",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
                    "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(video)], check=True)
    res = rs.run(video, tmp_path / "out")
    assert res["probe"]["orientation"] == "landscape" and res["probe"]["has_audio"]
    assert res["shots"]["count"] == 2 and abs(res["shots"]["shots"][1]["start"] - 2.0) < 0.1
    assert len(res["per_second"]) == 4
    assert res["per_second"][3]["colours"][0]["hex"] in ("#f01010", "#f01030", "#d01010")   # the red shot
    assert "integrated_lufs" in res["audio"]
    out = tmp_path / "out"
    assert json.loads((out / "measurements.json").read_text(encoding="utf-8"))["shots"]["count"] == 2
    assert (out / "contact_sheet.jpg").is_file() and (out / "shots" / "shot_01.jpg").is_file()


@pytest.mark.skipif(not HAS_FFMPEG, reason="needs ffmpeg")
def test_cli_runs_under_isolated_python(tmp_path: Path):
    """`python -I` must work: the tool imports nothing from the repo."""
    out = subprocess.run([sys.executable, "-I", str(Path(rs.__file__)), "--help"], capture_output=True, text=True)
    assert out.returncode == 0 and "run" in out.stdout
