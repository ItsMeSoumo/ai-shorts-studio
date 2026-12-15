# SFX: licence record

All files here are **self-made by the Shorts Studio editor agent** (2026-11-24): generated in Python from math
(sine sweeps, filtered random noise, envelopes) by `make_sfx.py` in this folder. No samples, libraries or
downloaded sounds were used. Owned by Shorts Studio; free to use on YouTube, Instagram and in ads.
Approved by Studio Reviewer, 2026-11-24.

| File | Sound | Length | Peak (file) | Use |
|---|---|---|---|---|
| `pop_a.wav`, `pop_b.wav`, `pop_c.wav` | soft pop (pitch drop + tiny click) | 0.16–0.20 s | -6 dBFS | a graphic lands; rotate, never the same file twice in a row |
| `tick_a.wav` | short soft tick | 0.06 s | -6 dBFS | small labels and ticks |
| `whoosh_a.wav` | soft whoosh, energy peak at 0.36 s | 0.55 s | -6 dBFS | title moves |
| `whoosh_b.wav` | soft whoosh, energy peak at 0.32 s | 0.50 s | -6 dBFS | title moves (alternate) |

Regenerate: `python -I make_sfx.py <out_dir>` (fixed random seed 20261124, so the output is the same each time).
The Docker image runs it at build time, so the WAVs are not in git. The editor places them with `tools/sfx.py` (ADR-0028).
Mix rules: `training/03_craft_rules.md` §8 (at most +3 dB over the voice, ducked ~6 dB under speech, a whoosh peaks ≥ 0.15 s before the next word).
