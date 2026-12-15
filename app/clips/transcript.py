"""Transcript loading and sentence units.

A unit is one sentence (or a piece of a long run-on sentence). The finder picks moments as unit ranges, so every
clip starts on a sentence start and ends on a sentence end; the UI shows the same units for manual picking.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SENTENCE_END = (".", "?", "!")
MAX_UNIT_SECONDS = 20.0   # split run-on sentences at the next comma or pause after this long
PAUSE_SPLIT = 0.8         # a pause this long also ends a unit


def load_words(path: Path) -> list[dict[str, Any]]:
    """Words {w, s, e} from our transcript.json ({"words": [...]}) or the older exp-01 format (segments.words)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = data.get("words")
    if raw is None:
        raw = [w for seg in data.get("segments") or [] for w in seg.get("words") or []]
    out = []
    for w in raw:
        text = str(w.get("w", w.get("word", ""))).strip()
        if text:
            start, end = w.get("s", w.get("start", 0.0)), w.get("e", w.get("end", 0.0))
            out.append({"w": text, "s": float(start), "e": float(end)})
    out.sort(key=lambda w: w["s"])
    return out


def sentence_units(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    units: list[dict[str, Any]] = []
    first = 0
    for i, w in enumerate(words):
        last = i == len(words) - 1
        gap = (words[i + 1]["s"] - w["e"]) if not last else 0.0
        long_unit = w["e"] - words[first]["s"] >= MAX_UNIT_SECONDS
        ends = (w["w"].endswith(SENTENCE_END) or gap >= PAUSE_SPLIT
                or (long_unit and (w["w"].endswith((",", ";", ":")) or gap >= 0.3)))
        if ends or last:
            chunk = words[first:i + 1]
            units.append({"i": len(units), "s": chunk[0]["s"], "e": chunk[-1]["e"], "w0": first, "w1": i,
                          "text": " ".join(x["w"] for x in chunk)})
            first = i + 1
    return units


def mmss(t: float) -> str:
    return f"{int(t // 60):02d}:{t % 60:04.1f}"
