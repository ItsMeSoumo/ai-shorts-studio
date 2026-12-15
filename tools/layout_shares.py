"""How much of a short each layout takes, against the style's targets (QA 17, Soumodeep 2026-12-02).

The editor writes `work/layouts.json` while planning (RUNBOOK_OPEN step 9): one entry per stretch of the final
timeline, in seconds:
    [{"start": 0.0, "end": 2.6, "layout": "presenter"}, {"start": 2.6, "end": 6.1, "layout": "broll_behind"}, ...]
The style may set targets in a fenced yaml block of `input/style.md`:
    layout_shares:          # percent of the runtime, [min, max]
      broll: [50, 60]       # the group: broll_full + broll_split + broll_behind
      broll_full: [25, 35]
The check sums the seconds per layout, compares them with the targets and reports what is outside.

    python -I tools/layout_shares.py jobs/<job-id> [--duration 30.8]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

LAYOUTS = ("presenter", "broll_full", "broll_split", "broll_behind", "visual", "card_split")
GROUPS = {"broll": ("broll_full", "broll_split", "broll_behind")}
MIN_COVERAGE = 0.9          # the stretches must describe at least 90 % of the runtime


def targets(style_text: str) -> dict[str, tuple[float, float]]:
    """`layout_shares` from the style's fenced yaml blocks; {} when the style sets none."""
    out: dict[str, tuple[float, float]] = {}
    for block in re.findall(r"```ya?ml\s*\n(.*?)```", style_text, re.S):
        try:
            data = yaml.safe_load(block) or {}
        except yaml.YAMLError:
            continue
        shares = data.get("layout_shares") if isinstance(data, dict) else None
        if isinstance(shares, dict):
            for k, v in shares.items():
                if isinstance(v, (list, tuple)) and len(v) == 2:
                    out[str(k)] = (float(v[0]), float(v[1]))
    return out


def shares(entries: list[dict], duration: float) -> dict:
    """Percent of `duration` per layout and per group, and how much of the runtime the entries cover."""
    if duration <= 0:
        raise ValueError("duration must be positive")
    bad = sorted({str(e.get("layout")) for e in entries} - set(LAYOUTS))
    if bad:
        raise ValueError(f"unknown layouts {bad}; use {list(LAYOUTS)}")
    seconds = dict.fromkeys(LAYOUTS, 0.0)
    covered = []
    for e in entries:
        a, b = max(0.0, float(e["start"])), min(duration, float(e["end"]))
        if b > a:
            seconds[e["layout"]] += b - a
            covered.append((a, b))
    covered.sort()
    total, end = 0.0, 0.0
    for a, b in covered:                           # union, so overlapping entries are not counted twice
        a = max(a, end)
        if b > a:
            total += b - a
            end = b
    pct = {k: round(100 * s / duration, 1) for k, s in seconds.items()}
    for g, members in GROUPS.items():
        pct[g] = round(sum(pct[m] for m in members), 1)
    return {"percent": pct, "coverage": round(total / duration, 3)}


def check(job: Path, duration: float) -> tuple[bool | None, str, dict]:
    """(ok, one-line result, data) for the QA row. ok None = not measured."""
    path = job / "work" / "layouts.json"
    if not path.is_file():
        return None, "work/layouts.json missing (RUNBOOK_OPEN step 9): layout shares not measured", {}
    try:
        got = shares(json.loads(path.read_text(encoding="utf-8")), duration)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return None, f"work/layouts.json unreadable: {exc}", {}
    style = job / "input" / "style.md"
    want = targets(style.read_text(encoding="utf-8")) if style.is_file() else {}
    pct = got["percent"]
    misses = [f"{k} {pct.get(k, 0.0):.0f}% (target {lo:.0f}-{hi:.0f}%)" for k, (lo, hi) in want.items()
              if not lo <= pct.get(k, 0.0) <= hi]
    if got["coverage"] < MIN_COVERAGE:
        misses.append(f"layouts.json covers only {got['coverage']:.0%} of the runtime")
    shown = ", ".join(f"{k} {v:.0f}%" for k, v in pct.items() if v)
    text = shown + ("; outside: " + "; ".join(misses) if misses else ("" if want else "; the style sets no targets"))
    return not misses, text, {**got, "targets": {k: list(v) for k, v in want.items()}}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Layout shares of a short against its style's targets.")
    p.add_argument("job", type=Path)
    p.add_argument("--duration", type=float, required=True)
    a = p.parse_args(argv)
    ok, text, data = check(a.job, a.duration)
    print(text)
    print(json.dumps(data, indent=2))
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
