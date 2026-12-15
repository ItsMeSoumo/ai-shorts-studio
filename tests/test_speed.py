"""ADR-0031: presenter speed, applied once to the clip, its word times and its duration."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app import speed

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


def duration(p: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True, check=True).stdout
    return float(out)


def make_clip(folder: Path, seconds: float = 4.0) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    clip = folder / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=30:d={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-shortest",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip)], check=True)
    (folder / "words.json").write_text(json.dumps({"words": [{"w": "Hello", "s": 1.1, "e": 2.2}]}), encoding="utf-8")
    (folder / "meta.json").write_text(json.dumps({"id": "c01", "duration": seconds}), encoding="utf-8")
    return clip


def test_check_allows_only_the_listed_steps():
    assert speed.check(None) is None and speed.check("") is None
    assert speed.check(1.0) is None                      # normal speed: nothing to do
    assert speed.check("1.1") == 1.1 and speed.check(1.25) == 1.25 and speed.check(1.5) == 1.5
    for bad in (0.9, 1.35, 1.6, 2, "fast"):
        with pytest.raises(speed.SpeedError):
            speed.check(bad)


def test_scale_words_divides_every_time():
    out = speed.scale_words({"words": [{"w": "a", "s": 1.1, "e": 2.2}], "lang": "en"}, 1.1)
    assert out == {"words": [{"w": "a", "s": 1.0, "e": 2.0}], "lang": "en"}


def test_nothing_happens_without_a_choice(tmp_path):
    speed.write(tmp_path, None)
    assert not (tmp_path / speed.SPEED_FILE).exists()
    assert speed.apply(tmp_path) is None


@needs_ffmpeg
def test_apply_speeds_up_once(tmp_path):
    folder = tmp_path / "input"
    clip = make_clip(folder, 4.0)
    speed.write(folder, 1.25)
    assert speed.apply(folder) == {"clip": "clip.mp4", "speed": 1.25}
    assert abs(duration(clip) - 3.2) < 0.1
    assert json.loads((folder / "words.json").read_text())["words"][0] == {"w": "Hello", "s": 0.88, "e": 1.76}
    meta = json.loads((folder / "meta.json").read_text())
    assert meta["duration"] == 3.2 and meta["presenter_speed"] == 1.25
    assert json.loads((folder / speed.SPEED_FILE).read_text()) == {"speed": 1.25, "applied": True}
    assert sorted(p.name for p in folder.iterdir()) == ["clip.mp4", "meta.json", "speed.json", "words.json"]
    assert speed.apply(folder) is None                  # a retry or a revision never speeds up twice
    assert abs(duration(clip) - 3.2) < 0.1


@needs_ffmpeg
def test_a_crash_midway_is_redone_from_the_originals(tmp_path):
    folder = tmp_path / "input"
    make_clip(folder, 4.0)
    speed.write(folder, 1.25)
    # as if an earlier attempt died after keeping the originals and scaling the words once
    shutil.copy2(folder / "clip.mp4", folder / "clip.prespeed.mp4")
    shutil.copy2(folder / "words.json", folder / "words.prespeed.json")
    (folder / "words.json").write_text(json.dumps({"words": [{"w": "Hello", "s": 0.88, "e": 1.76}]}))
    speed.apply(folder)
    assert json.loads((folder / "words.json").read_text())["words"][0]["s"] == 0.88   # not 0.704
    assert abs(duration(folder / "clip.mp4") - 3.2) < 0.1
