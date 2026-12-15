"""Pure shortlist rules (no I/O). The count she asks for is "up to N": weak moments never pad the list.

- 30, 45 and 60 s are target ranges, because cuts land on sentence ends: 30 -> 26-36 s, 45 -> 40-50 s, 60 -> 50-62 s.
- A moment is strong at score >= 7 (the finder's rubric: 7 = postable after a normal edit).
- No two moments overlap; when they do, the higher score wins.
- Max = every strong moment, capped at 15 so one upload cannot queue hours of editing.
"""
from __future__ import annotations

from typing import Any

RANGES: dict[int, tuple[float, float]] = {30: (26.0, 36.0), 45: (40.0, 50.0), 60: (50.0, 62.0)}
STRONG_SCORE = 7
MAX_CAP = 15
COUNT_CHOICES = (1, 2, 3, 5, 10)   # plus 0 = Max
PAD_BEFORE = 0.15   # seconds of air before the first word
PAD_AFTER = 0.30    # seconds of air after the last word
MANUAL_RANGE = (10.0, 120.0)


TYPED_SLACK = 0.25  # a typed time may sit this far inside a word and still include it


def snap_indices(words: list[dict[str, Any]], i0: int, i1: int) -> tuple[float, float]:
    """Cut times for words[i0..i1]: a little air, never into a neighbour's half of the gap, never inside the words.

    Whisper timings can overlap at word boundaries (seen live: "case." 822.97-823.59, then "Now" from 823.01), so
    the cut never moves inside the first or last word even when the gap midpoint does.
    """
    first, last = words[i0], words[i1]
    prev_end = words[i0 - 1]["e"] if i0 > 0 else 0.0
    next_start = words[i1 + 1]["s"] if i1 + 1 < len(words) else last["e"] + 1.0
    s = min(first["s"], max(first["s"] - PAD_BEFORE, (prev_end + first["s"]) / 2, 0.0))
    e = max(last["e"], min(last["e"] + PAD_AFTER, (last["e"] + next_start) / 2))
    return round(s, 3), round(e, 3)


def indices_for(words: list[dict[str, Any]], start: float, end: float) -> tuple[int, int] | None:
    """Words inside a typed range: those starting at or after `start` and ending by `end` (with a little slack)."""
    inside = [i for i, w in enumerate(words) if w["s"] >= start - TYPED_SLACK and w["e"] <= end + TYPED_SLACK]
    return (inside[0], inside[-1]) if inside else None


def snap_range(words: list[dict[str, Any]], start: float, end: float) -> tuple[float, float]:
    """Move a typed [start, end] onto word boundaries (never mid-word)."""
    idx = indices_for(words, start, end) if words else None
    return snap_indices(words, *idx) if idx else (round(start, 3), round(end, 3))


def words_between(words: list[dict[str, Any]], start: float, end: float) -> list[dict[str, Any]]:
    """Words fully inside a snapped cut (the cut never splits a word, so containment is exact)."""
    return [w for w in words if w["s"] >= start - 0.001 and w["e"] <= end + 0.001]


def clip_text(words: list[dict[str, Any]], start: float, end: float) -> str:
    return " ".join(w["w"] for w in words_between(words, start, end))


def build_candidates(moments: list[dict[str, Any]], units: list[dict[str, Any]], words: list[dict[str, Any]],
                     target: int) -> tuple[list[dict[str, Any]], list[str]]:
    """Turn the finder's unit ranges into timed candidates. Returns (valid, reasons for the ones dropped)."""
    lo, hi = RANGES[target]
    out, dropped = [], []
    for m in moments:
        try:
            u0, u1 = int(m["start_unit"]), int(m["end_unit"])
            score = max(1, min(10, int(m.get("score", 0))))
        except (KeyError, TypeError, ValueError):
            dropped.append(f"unreadable moment: {str(m)[:80]}")
            continue
        if not (0 <= u0 <= u1 < len(units)):
            dropped.append(f"units {u0}-{u1} out of range")
            continue
        s, e = snap_indices(words, units[u0]["w0"], units[u1]["w1"])
        dur = round(e - s, 2)
        if not lo <= dur <= hi:
            dropped.append(f"'{m.get('title', '')}' is {dur:.0f} s, outside {lo:.0f}-{hi:.0f} s")
            continue
        out.append({"origin": "ai", "start": s, "end": e, "duration": dur, "score": score,
                    "title": str(m.get("title", "")).strip()[:120], "hook": str(m.get("hook", "")).strip()[:300],
                    "why": str(m.get("why", "")).strip()[:400],
                    "claims": [str(c)[:200] for c in m.get("claims") or []][:8],
                    "text": clip_text(words, s, e)})
    return out, dropped


def overlaps(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return a["start"] < b["end"] and b["start"] < a["end"]


def choose(candidates: list[dict[str, Any]], requested: int, target: int) -> tuple[list[dict[str, Any]], str]:
    """Mark the shortlist. requested=0 means Max. Returns all non-overlapping candidates and the message."""
    kept: list[dict[str, Any]] = []
    for c in sorted(candidates, key=lambda c: (-c["score"], c["start"])):
        if not any(overlaps(c, k) for k in kept):
            kept.append(c)
    strong = [c for c in kept if c["score"] >= STRONG_SCORE]
    want = MAX_CAP if requested == 0 else min(requested, MAX_CAP)
    picked = {id(c) for c in strong[:want]}
    for c in kept:
        c["strong"] = c["score"] >= STRONG_SCORE
        c["shortlisted"] = id(c) in picked
    kept.sort(key=lambda c: c["start"])
    for n, c in enumerate(kept, 1):
        c["id"] = f"c{n:02d}"
    return kept, shortlist_message(len(strong), len(kept) - len(picked), requested, target)


def shortlist_message(strong: int, hidden: int, requested: int, target: int) -> str:
    more = f" {hidden} more {'is' if hidden == 1 else 'are'} hidden (weaker or over the count)." if hidden else ""
    if strong == 0:
        return f"No strong {target} s moments found.{more} Show the weaker ones or add your own clip."
    if requested == 0:
        cap = f" (Max is capped at {MAX_CAP})" if strong > MAX_CAP else ""
        return f"Found {min(strong, MAX_CAP)} strong {target} s moments{cap}.{more}"
    if strong >= requested:
        return f"Found {requested} strong {target} s moments.{more}"
    return f"Found {strong} strong {target} s moments (you asked for {requested}).{more}"


def manual_clip(words: list[dict[str, Any]], start: float, end: float,
                target: int) -> tuple[dict[str, Any], str | None]:
    """A clip she chose herself: snapped to words, with a warning (not a refusal) when off the target range."""
    if end <= start:
        raise ValueError("end must be after start")
    s, e = snap_range(words, start, end)
    dur = round(e - s, 2)
    if not MANUAL_RANGE[0] <= dur <= MANUAL_RANGE[1]:
        raise ValueError(f"a clip must be {MANUAL_RANGE[0]:.0f}-{MANUAL_RANGE[1]:.0f} s (this one is {dur:.0f} s)")
    lo, hi = RANGES[target]
    warning = None if lo <= dur <= hi else f"{dur:.0f} s is outside the {target} s target ({lo:.0f}-{hi:.0f} s)"
    return {"start": s, "end": e, "duration": dur, "text": clip_text(words, s, e)}, warning
