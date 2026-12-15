"""ffmpeg helpers: probe the long video, extract 16 kHz mono FLAC, split it at silences into upload-sized chunks.

Why silences: Whisper hears 30 s windows anyway, so a chunk boundary only hurts when it cuts a word. Splitting
in the middle of a pause means no word is cut and no overlap is needed. When a stretch has no pause long enough
we fall back to a hard split with a short overlap, and keep each word from exactly one side (Chunk.keep_*).
"""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MB = 1_000_000                 # Groq states limits in MB; use decimal bytes to stay on the safe side
TARGET_CHUNK_BYTES = 20 * MB   # aim here ...
MAX_CHUNK_BYTES = 22 * MB      # ... never upload above this (free-tier limit is 25 MB, plus multipart overhead)
HARD_SPLIT_OVERLAP = 2.0       # seconds, only when no silence is found
SILENCE_NOISE = "-35dB"
SILENCE_MIN = 0.35             # seconds


@dataclass(frozen=True)
class Chunk:
    start: float        # cut range in source seconds
    end: float
    keep_start: float   # words whose midpoint falls in [keep_start, keep_end) are kept from this chunk
    keep_end: float


def run(cmd: list[str], timeout: float | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, check=True)


def probe(path: Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
              timeout=120).stdout
    data = json.loads(out)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    audio = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    return {"duration": float(data.get("format", {}).get("duration") or 0.0),
            "width": video.get("width"), "height": video.get("height"), "has_audio": audio is not None}


def extract_flac(src: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "flac", str(dest)])
    return dest


def detect_silences(audio: Path) -> list[tuple[float, float]]:
    """(start, end) of each pause, from ffmpeg silencedetect (it reports on stderr)."""
    res = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(audio), "-af",
                          f"silencedetect=noise={SILENCE_NOISE}:d={SILENCE_MIN}", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    return parse_silences(res.stderr)


def parse_silences(stderr: str) -> list[tuple[float, float]]:
    out, start = [], None
    for line in stderr.splitlines():
        m = re.search(r"silence_start:\s*(-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
            continue
        m = re.search(r"silence_end:\s*([\d.]+)", line)
        if m and start is not None:
            out.append((start, float(m.group(1))))
            start = None
    return out


def plan_chunks(lo: float, hi: float, bytes_per_sec: float, silences: list[tuple[float, float]],
                target_bytes: int = TARGET_CHUNK_BYTES) -> list[Chunk]:
    """Split [lo, hi] into chunks of about target_bytes, cutting in the middle of the nearest earlier pause."""
    target_sec = max(30.0, target_bytes / max(bytes_per_sec, 1.0))
    mids = sorted((a + b) / 2 for a, b in silences if lo < (a + b) / 2 < hi)
    chunks: list[Chunk] = []
    start, keep_start = lo, lo
    while hi - start > target_sec:
        ideal = start + target_sec
        options = [m for m in mids if start + target_sec * 0.5 <= m <= ideal]
        if options:
            cut = options[-1]
            chunks.append(Chunk(start, cut, keep_start, cut))
            start, keep_start = cut, cut
        else:
            half = HARD_SPLIT_OVERLAP / 2
            chunks.append(Chunk(start, ideal + half, keep_start, ideal))
            start, keep_start = ideal - half, ideal
    chunks.append(Chunk(start, hi, keep_start, hi + 1.0))
    return chunks


def cut_audio(src: Path, dest: Path, start: float, end: float) -> Path:
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(src),
         "-c:a", "flac", str(dest)])
    return dest


# Same settings as the tested tools/cut_clips.py.
ENCODE = ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
          "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart"]

# Seconds kept before and after a copy cut (ADR-0020). The copy starts at a keyframe, so the exact cut is made later.
CUT_PAD = 3.0
TRIM_FILE = "trim.json"


def cut_video(src: Path, dest: Path, start: float, end: float) -> Path:
    """Frame-accurate re-encode."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{end - start:.3f}",
         *ENCODE, str(dest)])
    return dest


def copy_cut(src: Path, dest: Path, start: float, end: float, pad: float = CUT_PAD) -> dict[str, float]:
    """Cut without re-encoding (about a second for a long video, ADR-0020): `start - pad` to `end + pad`.

    Returns the trim that turns `dest` into the exact clip: from `offset` for `duration` seconds. The worker does
    that re-encode (`finish_trim`) before the editor starts, so the clip it reads is the same as `cut_video` makes.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    begin = max(0.0, start - pad)
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{begin:.3f}", "-i", str(src), "-t", f"{end + pad - begin:.3f}",
         "-c", "copy", "-movflags", "+faststart", str(dest)])
    return {"clip": dest.name, "offset": round(start - begin, 3), "duration": round(end - start, 3)}


def finish_trim(folder: Path) -> dict[str, Any] | None:
    """Make the exact cut of a copy-cut clip in place, if `folder` has a trim.json. Returns the trim, or None
    when there is nothing to do (an exact clip, or a retry after the trim was already made)."""
    trim_file = folder / TRIM_FILE
    if not trim_file.is_file():
        return None
    trim = json.loads(trim_file.read_text(encoding="utf-8"))
    clip = folder / Path(str(trim.get("clip") or "clip.mp4")).name
    offset, duration = float(trim["offset"]), float(trim["duration"])
    tmp = clip.with_name(f"{clip.stem}.trimming{clip.suffix}")
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{offset:.3f}", "-i", str(clip), "-t", f"{duration:.3f}",
         *ENCODE, str(tmp)])
    tmp.replace(clip)
    trim_file.unlink()  # last: a crash before this line leaves the padded clip and its trim, so a retry redoes it
    return {"clip": clip.name, "offset": offset, "duration": duration}
