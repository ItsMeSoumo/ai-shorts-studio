"""Small helpers shared by the job tools (intake, cut_silence, qa_check, deliver): ffprobe, ffmpeg PCM, paths.

Every job tool is run as `python -I tools/<tool>.py ...`; -I drops the script folder and the cwd from sys.path, so
`use_repo_paths()` puts tools/ and the repo root back (see the isolated-python-script-imports skill).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
FPS = 30
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".mkv", ".webm")


def use_repo_paths() -> None:
    for p in (str(TOOLS), str(ROOT)):
        if p not in sys.path:
            sys.path.insert(0, p)


def find_clip(job: Path) -> Path:
    clips = sorted(p for p in (job / "input").iterdir() if p.suffix.lower() in VIDEO_EXT)
    if not clips:
        raise SystemExit(f"no video in {job / 'input'}")
    return clips[0]


def probe(path: Path, count_frames: bool = True) -> dict:
    """Format facts of a media file; `fps_real` = counted frames / duration (the header can lie)."""
    args = ["ffprobe", "-v", "error", "-show_entries",
            "format=duration:stream=index,codec_type,codec_name,width,height,pix_fmt,avg_frame_rate,sample_rate,"
            "channels,nb_read_frames", "-of", "json"]
    if count_frames:
        args.insert(3, "-count_frames")
    data = json.loads(subprocess.run([*args, str(path)], capture_output=True, text=True, check=True).stdout)
    out: dict = {"duration": round(float(data.get("format", {}).get("duration") or 0.0), 3)}
    for s in data.get("streams", []):
        if s.get("codec_type") == "video" and "video" not in out:
            num, _, den = (s.get("avg_frame_rate") or "0/1").partition("/")
            frames = int(s["nb_read_frames"]) if str(s.get("nb_read_frames", "")).isdigit() else None
            out["video"] = {"codec": s.get("codec_name"), "width": s.get("width"), "height": s.get("height"),
                            "pix_fmt": s.get("pix_fmt"), "fps_header": round(float(num) / float(den or 1), 3),
                            "frames": frames}
        elif s.get("codec_type") == "audio" and "audio" not in out:
            out["audio"] = {"codec": s.get("codec_name"), "sample_rate": int(s.get("sample_rate") or 0),
                            "channels": s.get("channels")}
    v = out.get("video")
    if v and v["frames"] and out["duration"]:
        v["fps_real"] = round(v["frames"] / out["duration"], 3)
    return out


def pcm(path: Path, sr: int = 16000, start: float = 0.0, dur: float | None = None) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}", "-i", str(path)]
    if dur is not None:
        cmd += ["-t", f"{dur:.4f}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32)


def rms_db(x: np.ndarray) -> float:
    return round(float(20 * np.log10(np.sqrt(np.mean(np.square(x, dtype=np.float64))) + 1e-9)), 1) if len(x) else -120.0


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
