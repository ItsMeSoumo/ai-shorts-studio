"""Every finished short of a workspace can get its logo bottom-right and its outro at the end, made by the
worker. The editor's own file is never changed; the stamped copy is what the player and the download pick."""
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from app import branding

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")


def _probe(video: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                          "-of", "default=nw=1", str(video)], capture_output=True, text=True, check=True).stdout
    lines = dict(x.split("=", 1) for x in out.splitlines() if "=" in x and not x.startswith("codec_type"))
    return {"duration": float(lines["duration"]), "width": int(lines["width"]), "height": int(lines["height"]),
            "audio": "codec_type=audio" in out}


def _frame(video: Path, t: float) -> bytes:
    return subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t}", "-i", str(video), "-frames:v", "1",
                           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout


def _changed(a: bytes, b: bytes, box: tuple[int, int, int, int]) -> float:
    x0, y0, x1, y1 = box
    n = hits = 0
    for y in range(y0, y1, 4):
        for x in range(x0, x1, 4):
            i = (y * 1080 + x) * 3
            n += 1
            hits += max(abs(a[i + k] - b[i + k]) for k in range(3)) > 40
    return hits / n


def _short(path: Path, seconds: float = 2.0, audio: bool = True, color: str = "0x1A2B3C") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    args = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=1080x1920:r=30:d={seconds}"]
    if audio:
        args += ["-f", "lavfi", "-i", f"sine=f=440:r=48000:d={seconds}", "-c:a", "aac"]
    subprocess.run(args + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest", str(path)], check=True)
    return path


def _brand_base(tmp_path: Path, ws: str = "personal") -> Path:
    base = tmp_path / "brand_assets"
    d = base / ws
    d.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (260, 170), (240, 140, 40, 255)).save(d / "logo.png")
    _short(d / "outro.mp4", seconds=3.0, audio=True, color="0x101413")
    return base


def test_personal_has_no_default_stamp_in_repo():
    assert branding.assets("personal") == (None, None)
    assert branding.assets(None) == (None, None)


def test_the_editor_video_is_the_newest_short_never_a_stamped_copy_or_the_preview(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    for name in ("short_v1.mp4", "preview.mp4", "short_v1_branded.mp4", "short_v1_branded.tmp.mp4"):
        (out / name).write_bytes(b"x")
    assert branding.editor_video(tmp_path).name == "short_v1.mp4"
    assert branding.editor_video(tmp_path / "missing") is None


def test_nothing_happens_without_a_stamp_or_a_short(tmp_path):
    assert branding.apply(tmp_path, "other", base=tmp_path) is None
    assert branding.apply(tmp_path, "personal", base=tmp_path) is None


def test_the_player_picks_the_stamped_copy():
    names = sorted(["out/short_v1.mp4", "out/short_v1_branded.mp4"])
    assert names[-1] == "out/short_v1_branded.mp4"


@needs_ffmpeg
def test_a_branded_short_gets_the_logo_bottom_right_and_the_3s_outro(tmp_path):
    base = _brand_base(tmp_path)
    src = _short(tmp_path / "job" / "out" / "short_v1.mp4", 2.0)
    before = src.read_bytes()
    made = branding.apply(tmp_path / "job", "personal", base=base)
    assert made == tmp_path / "job" / "out" / "short_v1_branded.mp4"
    assert src.read_bytes() == before
    info = _probe(made)
    assert (info["width"], info["height"], info["audio"]) == (1080, 1920, True)
    assert info["duration"] == pytest.approx(5.0, abs=0.15)
    before_f, after_f = _frame(src, 1.0), _frame(made, 1.0)
    right, bottom = 1080 - branding.MARGIN_X, 1920 - branding.MARGIN_Y
    logo_box = (right - branding.LOGO_W, bottom - 170, right, bottom)
    assert _changed(before_f, after_f, logo_box) > 0.15
    assert _changed(before_f, after_f, (0, 0, 1080, 1500)) == 0
    mtime = made.stat().st_mtime
    assert branding.apply(tmp_path / "job", "personal", base=base) == made and made.stat().st_mtime == mtime


@needs_ffmpeg
def test_a_short_without_sound_still_gets_the_outro_with_its_sound(tmp_path):
    base = _brand_base(tmp_path)
    _short(tmp_path / "job" / "out" / "short_v1.mp4", 1.5, audio=False)
    info = _probe(branding.apply(tmp_path / "job", "personal", base=base))
    assert info["audio"] and info["duration"] == pytest.approx(4.5, abs=0.15)
