"""Caption groups for `out/captions.srt` (tools/deliver.py), on the final timeline.

Rules (craft rule 6): 1-3 words a group, break at pauses >= 0.15 s, at sentence or clause ends and before
"and/but/so"; at least 0.3 s on screen; silence means no caption. Kept from the old captions block when the block
design layer was removed (ADR-0015): in frame `open` the editor designs any on-screen text itself, but the SRT for
upload still needs these groups.
"""
from __future__ import annotations

from app.gfx.plan import Word

MAX_WORDS, MAX_CHARS, PAUSE = 3, 22, 0.15
BREAK_BEFORE = {"and", "but", "so"}
TAIL, BRIDGE, MIN_ON = 0.2, 0.35, 0.3


def _hidden(t: float, windows: list[tuple[float, float]]) -> bool:
    return any(a <= t < b for a, b in windows)


def groups(words: list[Word], duration: float, hide: list[tuple[float, float]] = (), *, max_words: int = MAX_WORDS,
           max_chars: int = MAX_CHARS) -> list[tuple[list[Word], float, float]]:
    """[(words, open, close)] for every caption group."""
    hide = list(hide)
    ws = [w for w in words if w.s < duration and not _hidden(w.s, hide)]
    out: list[list[Word]] = []
    cur: list[Word] = []
    for w in ws:
        if cur:
            prev = cur[-1]
            text = " ".join(x.w for x in [*cur, w])
            if (len(cur) >= max_words or w.s - prev.e >= PAUSE or prev.w[-1:] in ".?!,"
                    or w.w.lower().strip(",.?!") in BREAK_BEFORE or len(text) > max_chars
                    or any(prev.s < a <= w.s for a, _ in hide)):
                out.append(cur)
                cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    timed = []
    for i, g in enumerate(out):
        op = max(g[0].s, 0.1)
        nxt = out[i + 1][0].s if i + 1 < len(out) else duration
        close = g[-1].e + TAIL
        if nxt - close < BRIDGE:
            close = nxt
        close = min(close, nxt, duration)
        if close - op < MIN_ON:
            close = min(op + MIN_ON, nxt, duration)
        for a, _ in hide:
            if op < a < close:
                close = a
        timed.append((g, round(op, 3), round(close, 3)))
    return timed
