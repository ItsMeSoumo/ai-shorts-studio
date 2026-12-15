"""Targeted fixes (ADR-0022): marketing pins notes to moments of a finished short; the editor changes only those
moments in a copy of the earlier project, and a frame check proves the rest of the video did not change.

The check compares the two rendered videos, not the project files: graphics live in one HyperFrames timeline, so a
file diff cannot tell which moments changed, while the pictures can.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

MAX_NOTES = 12
MAX_NOTE_CHARS = 500
NOTE_PAD = 1.5          # seconds before and after a note that may change (a scene's way in and out)
SAMPLE_FPS = 2          # frames compared per second
FRAME_W, FRAME_H = 90, 160
CHANGE_LIMIT = 6.0      # mean absolute difference (0-255) above which a sampled frame counts as changed
LENGTH_SLACK = 0.25     # seconds the length may differ (the cut and the voice stay as they were)
PREVIOUS_VIDEO = "input/previous/short_v1.mp4"
GUARD_FILE = "qa/fix_guard.json"


class FixError(Exception):
    """A fix request the app refuses (no notes, a note outside the video, too many)."""


def clean_notes(raw: Any, duration: float | None) -> list[dict[str, Any]]:
    """Validated notes sorted by time: [{"at": seconds, "text": ...}]."""
    if not isinstance(raw, list) or not raw:
        raise FixError("add at least one note")
    if len(raw) > MAX_NOTES:
        raise FixError(f"at most {MAX_NOTES} notes in one fix; for bigger changes make a new version")
    out = []
    for n in raw:
        try:
            at, text = float(n["at"]), str(n["text"]).strip()
        except (KeyError, TypeError, ValueError) as exc:
            raise FixError("each note needs a time and a text") from exc
        if not text:
            raise FixError("a note is empty")
        if len(text) > MAX_NOTE_CHARS:
            raise FixError(f"a note is longer than {MAX_NOTE_CHARS} characters")
        if at < 0 or (duration is not None and at > duration + 0.05):
            raise FixError(f"a note at {at:.1f} s is outside the video")
        out.append({"at": round(at, 2), "text": text})
    return sorted(out, key=lambda n: n["at"])


def windows(notes: list[dict[str, Any]], pad: float = NOTE_PAD) -> list[tuple[float, float]]:
    """Merged time ranges the fix may change."""
    spans = sorted((max(0.0, n["at"] - pad), n["at"] + pad) for n in notes)
    merged: list[list[float]] = []
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [(round(a, 2), round(b, 2)) for a, b in merged]


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def sampled_frames(path: Path, fps: int = SAMPLE_FPS) -> np.ndarray:
    """Small grey frames at `fps`, shape (n, FRAME_H, FRAME_W)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-an", "-vf",
                          f"fps={fps},scale={FRAME_W}:{FRAME_H},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    size = FRAME_W * FRAME_H
    return np.frombuffer(raw[: len(raw) // size * size], dtype=np.uint8).reshape(-1, FRAME_H, FRAME_W)


def check(previous: Path, new: Path, notes: list[dict[str, Any]], pad: float = NOTE_PAD,
          limit: float = CHANGE_LIMIT) -> dict[str, Any]:
    """Did the fix change only the noted moments? Compares sampled frames outside the note windows."""
    allowed = windows(notes, pad)
    d_prev, d_new = duration(previous), duration(new)
    report: dict[str, Any] = {"windows": allowed, "duration_prev": round(d_prev, 2), "duration_new": round(d_new, 2),
                              "limit": limit}
    if abs(d_prev - d_new) > LENGTH_SLACK:
        return {**report, "ok": False, "reason": f"the length changed from {d_prev:.2f} s to {d_new:.2f} s"}
    a, b = sampled_frames(previous), sampled_frames(new)
    n = min(len(a), len(b))
    diffs = np.abs(a[:n].astype(np.int16) - b[:n].astype(np.int16)).mean(axis=(1, 2))
    changed, checked, max_diff = [], 0, 0.0
    for i in range(n):
        t = round(i / SAMPLE_FPS, 2)
        if any(lo <= t <= hi for lo, hi in allowed):
            continue
        checked += 1
        max_diff = max(max_diff, float(diffs[i]))
        if diffs[i] > limit:
            changed.append(t)
    report.update(checked=checked, max_diff=round(max_diff, 2), changed_at=changed, ok=not changed)
    if changed:
        report["reason"] = "the video also changed outside the notes at " + ", ".join(f"{t:.1f} s" for t in changed[:8])
    return report


def run_guard(job: Path, notes: list[dict[str, Any]], video: str = "out/short_v1.mp4") -> dict[str, Any] | None:
    """After a fix run: compare the new video with the earlier one and write qa/fix_guard.json. None if there is
    no new video (the run failed earlier; its own error says why)."""
    previous, new = job / PREVIOUS_VIDEO, job / video
    if not previous.is_file() or not new.is_file():
        return None
    try:
        report = check(previous, new, notes)
    except (subprocess.CalledProcessError, ValueError, OSError) as exc:
        report = {"ok": False, "reason": f"the frame check could not run: {exc}"}
    path = job / GUARD_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def notes_from_brief(job: Path) -> list[dict[str, Any]]:
    """The notes a fix job was created with (input/fix_notes.json)."""
    path = job / "input" / "fix_notes.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
