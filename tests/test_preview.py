"""ADR-0029: a light 720p copy of a finished short for the in-app player; the full short stays for download."""
import shutil
import subprocess
import time

import pytest

from app import preview

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


def short(path, seconds=2):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=1080x1920:rate=30:d={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=300:duration={seconds}", "-c:v", "libx264", "-pix_fmt",
                    "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
    return path


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout.strip()
    return tuple(int(x) for x in out.split(","))


def test_no_short_means_no_preview(tmp_path):
    assert preview.make(tmp_path) is None


@needs_ffmpeg
def test_preview_is_720p_with_moov_first_and_is_remade_for_a_newer_short(tmp_path):
    short(tmp_path / "out" / "short_v1.mp4")
    made = preview.make(tmp_path)
    assert made == tmp_path / "out" / "preview.mp4" and probe(made) == (720, 1280)
    head = made.read_bytes()[:4096]
    assert head.find(b"moov") != -1 and head.find(b"moov") < max(head.find(b"mdat"), 4096)   # faststart
    first = made.stat().st_mtime
    assert preview.make(tmp_path).stat().st_mtime == first                # up to date: not redone
    time.sleep(1.1)
    short(tmp_path / "out" / "short_v2.mp4")
    assert preview.source_video(tmp_path).name == "short_v2.mp4"
    assert preview.make(tmp_path).stat().st_mtime > first                 # a newer short: redone
