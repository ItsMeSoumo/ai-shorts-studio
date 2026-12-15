"""Presenter speed (ADR-0031): play the presenter a little faster, chosen per short.

The worker applies it once, right after the exact trim and before the editor starts, so every later step (cut,
keying, captions, music, QA) works on the faster clip and needs no change:

- picture: `setpts=PTS/speed`; voice: `atempo=speed` (tempo only, the pitch stays);
- `words.json` times are divided by the speed, `meta.json` duration too.

`input/speed.json` holds the choice: `{"speed": 1.1}`; after it is applied, `"applied": true`, so a retry or a
revision (which copies `input/`) never speeds the clip up twice.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

SPEEDS = (1.0, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3, 1.4, 1.5)   # 1.3x and up can sound rushed; marketing decides (ADR-0031)
SPEED_FILE = "speed.json"
ENCODE = ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
          "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart"]


class SpeedError(ValueError):
    """A speed outside SPEEDS."""


def check(value: float | str | None) -> float | None:
    """A picked speed, or None for normal speed. Only the listed steps are allowed."""
    if value in (None, ""):
        return None
    try:
        speed = round(float(value), 2)
    except (TypeError, ValueError) as exc:
        raise SpeedError(f"speed must be a number, one of {', '.join(f'{s:g}' for s in SPEEDS)}") from exc
    if speed not in SPEEDS:
        raise SpeedError(f"speed {speed:g}x is not allowed; choose one of {', '.join(f'{s:g}x' for s in SPEEDS)}")
    return None if speed == 1.0 else speed


def write(folder: Path, speed: float | None) -> None:
    """Record the choice in a job's input/ folder (nothing for normal speed)."""
    if speed:
        (folder / SPEED_FILE).write_text(json.dumps({"speed": speed}), encoding="utf-8")


def read(folder: Path) -> dict[str, Any] | None:
    p = folder / SPEED_FILE
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) and data.get("speed") else None


def scale_words(data: dict[str, Any], speed: float) -> dict[str, Any]:
    """words.json on the faster timeline: every start and end divided by the speed."""
    words = [{**w, "s": round(float(w["s"]) / speed, 3), "e": round(float(w["e"]) / speed, 3)}
             for w in data.get("words", [])]
    return {**data, "words": words}


def apply(folder: Path) -> dict[str, Any] | None:
    """Speed up the clip in `folder` (a job's input/) once. Returns what was done, or None when there is nothing to
    do (no speed chosen, or already applied). Order keeps a crash safe: the original is kept until the end."""
    info = read(folder)
    if not info or info.get("applied"):
        return None
    speed = check(info["speed"])
    if not speed:
        return None
    clips = sorted(p for p in folder.glob("*.mp4") if not p.stem.endswith((".prespeed", ".speeding")))
    if not clips:
        raise FileNotFoundError(f"no clip in {folder} to speed up")
    clip = clips[0]
    original = clip.with_name(f"{clip.stem}.prespeed{clip.suffix}")
    if not original.is_file():          # a retry after a crash starts again from the kept original
        clip.replace(original)
    tmp = clip.with_name(f"{clip.stem}.speeding{clip.suffix}")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(original),
                    "-filter_complex", f"[0:v]setpts=PTS/{speed}[v];[0:a]atempo={speed}[a]",
                    "-map", "[v]", "-map", "[a]", *ENCODE, str(tmp)], check=True, capture_output=True)
    tmp.replace(clip)
    kept = []                           # the side files' originals, so a retry never scales twice
    for name in ("words.json", "meta.json"):
        p, orig = folder / name, folder / f"{Path(name).stem}.prespeed.json"
        if p.is_file() and not orig.is_file():
            orig.write_bytes(p.read_bytes())
        if orig.is_file():
            kept.append(orig)
    words, words_orig = folder / "words.json", folder / "words.prespeed.json"
    if words_orig.is_file():
        words.write_text(json.dumps(scale_words(json.loads(words_orig.read_text(encoding="utf-8")), speed),
                                    indent=1), encoding="utf-8")
    meta, meta_orig = folder / "meta.json", folder / "meta.prespeed.json"
    if meta_orig.is_file():
        m = json.loads(meta_orig.read_text(encoding="utf-8"))
        if m.get("duration"):
            m["duration"] = round(float(m["duration"]) / speed, 2)
        m["presenter_speed"] = speed
        meta.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    (folder / SPEED_FILE).write_text(json.dumps({"speed": speed, "applied": True}), encoding="utf-8")
    for p in (original, *kept):         # last: until here a retry can redo everything from the originals
        p.unlink()
    return {"clip": clip.name, "speed": speed}
