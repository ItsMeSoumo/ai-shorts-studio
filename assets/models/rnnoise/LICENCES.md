# RNNoise speech model

| File | Source | Status |
|---|---|---|
| `sh.rnnn` | [GregorR/rnnoise-models](https://github.com/GregorR/rnnoise-models), `somnolent-hogwash-2018-09-01/sh.rnnn`, commit `3eee541a283fd3b8f81b85b1748e3b9ccbefa04d`; SHA-256 `70bb6685eb0c2a1d18e2918dca3fbfbd39317010b1802eb1b6ea73a92f3fdec0` | The repository's README: "With the exception of the tools/ directory and this file, none of this work is creative and thus none of it is subject to copyright." |

Used by `tools/audio_master.py` through FFmpeg's built-in `arnndn` filter (FFmpeg's own licence applies to the
filter). The README's table names this model for **recording noise** around **speech**, which is the presenter's case.
Measured on job `20261201-202012-explainer-8eb744` (2026-12-02): the pauses after mastering went from −46.5 dBFS
(fail) to −54.1 dBFS (pass, limit −50) at the same loudness (−14.2 LUFS), with the filter mixed 85 % (`mix=0.85`).
Fully wet reached −59.5 dBFS but sounded slightly robotic to Soumodeep, who chose 85 %.
