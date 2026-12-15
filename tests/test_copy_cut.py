"""Copy cut on the server, exact cut on the worker (ADR-0020): the clip the editor reads must not change."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.api.progress import progress_item
from app.clips import audio

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def ff(*args: str) -> bytes:
    return subprocess.run(["ffmpeg", "-v", "error", *args], check=True, capture_output=True).stdout


def frame_hashes(path: Path, *seek: str) -> list[str]:
    out = ff(*seek, "-i", str(path), "-an", "-f", "framemd5", "-").decode()
    return [line.split(",")[-1].strip() for line in out.splitlines() if line and not line.startswith("#")]


def samples(path: Path, *seek: str) -> bytes:
    return ff(*seek, "-i", str(path), "-vn", "-ac", "1", "-ar", "48000", "-f", "s16le", "-")


@pytest.fixture(scope="module")
def source(tmp_path_factory) -> Path:
    """12 s test video with a keyframe only every 4 s, so a copy cut cannot start at the cut point."""
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not installed")
    src = tmp_path_factory.mktemp("src") / "long.mp4"
    ff("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=25",
       "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
       "-t", "12", "-c:v", "libx264", "-g", "100", "-keyint_min", "100", "-sc_threshold", "0",
       "-c:a", "aac", "-shortest", str(src))
    return src


@needs_ffmpeg
def test_copy_cut_keeps_the_exact_clip_inside(source: Path, tmp_path: Path):
    start, end = 5.32, 9.1
    trim = audio.copy_cut(source, tmp_path / "clip.mp4", start, end, pad=1.0)
    assert trim == {"clip": "clip.mp4", "offset": 1.0, "duration": 3.78}
    dur = f"{trim['duration']:.3f}"
    exact = frame_hashes(source, "-ss", f"{start:.3f}", "-t", dur)
    from_copy = frame_hashes(tmp_path / "clip.mp4", "-ss", f"{trim['offset']:.3f}", "-t", dur)
    assert len(exact) > 80
    assert from_copy[:len(exact)] == exact                 # same pictures; at most one extra frame at the end
    assert len(from_copy) - len(exact) <= 1
    assert samples(source, "-ss", f"{start:.3f}", "-t", dur) == samples(
        tmp_path / "clip.mp4", "-ss", f"{trim['offset']:.3f}", "-t", dur)   # same sound, sample for sample


@needs_ffmpeg
def test_copy_cut_near_the_start_pads_only_what_exists(source: Path, tmp_path: Path):
    trim = audio.copy_cut(source, tmp_path / "clip.mp4", 0.4, 2.0, pad=3.0)
    assert trim["offset"] == 0.4 and trim["duration"] == 1.6


@needs_ffmpeg
def test_finish_trim_makes_the_exact_clip_once(source: Path, tmp_path: Path):
    folder = tmp_path / "input"
    trim = audio.copy_cut(source, folder / "clip.mp4", 5.32, 9.1, pad=1.0)
    (folder / audio.TRIM_FILE).write_text(json.dumps(trim), encoding="utf-8")
    assert audio.finish_trim(folder) == trim
    assert not (folder / audio.TRIM_FILE).exists() and not (folder / "clip.trimming.mp4").exists()
    got = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(folder / "clip.mp4")], check=True, capture_output=True, text=True).stdout)
    assert abs(got - 3.78) < 0.1
    before = (folder / "clip.mp4").read_bytes()
    assert audio.finish_trim(folder) is None               # a retry does nothing
    assert (folder / "clip.mp4").read_bytes() == before


def test_finish_trim_without_trim_file_is_a_no_op(tmp_path: Path):
    (tmp_path / "clip.mp4").write_bytes(b"exact")
    assert audio.finish_trim(tmp_path) is None
    assert (tmp_path / "clip.mp4").read_bytes() == b"exact"


def test_failed_trim_keeps_the_trim_for_a_retry(tmp_path: Path, monkeypatch):
    (tmp_path / "clip.mp4").write_bytes(b"padded")
    (tmp_path / audio.TRIM_FILE).write_text(json.dumps({"clip": "clip.mp4", "offset": 3, "duration": 50}))

    def boom(cmd):
        raise RuntimeError("ffmpeg failed")
    monkeypatch.setattr(audio, "run", boom)
    with pytest.raises(RuntimeError):
        audio.finish_trim(tmp_path)
    assert (tmp_path / audio.TRIM_FILE).is_file() and (tmp_path / "clip.mp4").read_bytes() == b"padded"


def test_trim_shows_in_the_progress_feed():
    item = progress_item(json.dumps({"type": "clip_trim", "ts": "t", "duration": 56.8, "seconds": 41.2}))
    assert item == {"ts": "t", "kind": "start", "text": "clip cut exactly (56.8 s) in 41.2 s"}
