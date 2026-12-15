# 04 QA checklist: the 9.5/10 bar

The editor runs this before sending anything. The reviewer re-runs the measured checks independently.
Score out of 10. Under 9.5: fix and re-check, do not send. Write the numbers into `qa/VERIFY.md`.

## Measured checks
| # | Check | Pass line | How |
|---|---|---|---|
| 1 | Format | 1080x1920, 30 fps (or source fps), H.264 yuv420p, AAC 48 kHz, 30–60 s | `ffprobe` |
| 2 | Loudness | -14 LUFS ±1, true peak ≤ -1.5 dBTP | `ffmpeg -af ebur128=peak=true` on the final **MP4**, not the WAV: the AAC encode raised the true peak by ~0.5 dB (WAV -1.6, MP4 -1.1), so limit the mix at about -3.6 dBFS before the render |
| 3 | A/V sync | ≤ 10 ms per kept range | cross-correlate final audio against the voice track |
| 4 | No clipped, repeated or invented word | 0 findings | re-transcribe the final file; compare with the approved script word by word; check every join |
| 5 | Captions match speech | 0 wrong words; every "listen" word confirmed by a human | caption pages vs final transcript |
| 6 | Safe zone | all text inside the Fixed rules' safe zone (`styles/_FIXED.md`) | the gate's `outside_safe_zone` check + contact sheet with UI zones shaded |
| 7 | Cuts | every edge on the frame grid, in silence | plan validator |
| 8 | Hook | hook text visible by 1.0 s; nothing static over ~3 s | frame strip of the first 3 s; 1 fps contact sheet |
| 9 | Key quality | no green fringe, no blobs, glasses intact | 3 frames either side of every cut + 5 random frames at full size |
| 10 | Claims | every number or claim sourced or removed | `06_compliance.md` checklist |
| 11 | Text collisions | 0 frames where two text boxes overlap or sit < 16 px apart | per-frame bounding boxes from the graphics-only pass |
| 12 | Text sizes | captions ≥ 54 px, headlines ≥ 72 px, chips ≥ 34 px | print the sizes actually rendered (after any auto-shrink) |
| 13 | Room in the pauses | quiet 10 % of 50 ms windows ≤ -50 dBFS | `python -I tools/audio_master.py measure out/short_vN.mp4` (`pause_db`) |
| 13 | Frame fill | no empty band > ~15 % of the height for > ~1 s; no edge strip | 3 fps strip; check the bottom 300 px |
| 14 | B-roll | every clip in `library.json`, location fits Australia or is neutral, no faces or logos, upscale ≤ 1.2 when full frame | `broll_fetch.py list` + look at each clip |
| 15 | Motion | no layout move closer than ~2 s to the last; no linear easing; every element readable ≥ 0.6 s at rest | timeline log of moves and eases |
| 16 | Style | the short is made with frame `open` and follows the chosen style's look; no old blocks or templates | `qa_check` row 16 (frame) and a look at the 3 fps strip |
| 17 | Layout shares | each layout's share of the runtime inside the style's `layout_shares` (e.g. Explainer: B-roll 50–60 %); `work/layouts.json` covers ≥ 90 % of the runtime | `qa_check` row 17 (`tools/layout_shares.py`) |
| 18 | Music bed | follows the style's `music:` moods: a listed licensed track (`library/music.json`) in one of them about 20 dB under the voice (± 2), or none when the library has no track in those moods or the style says `none`; row 13a is then measured on the voice alone | `qa_check` row 18 (`tools/music.py`, `qa/music.json`) |
| 19 | Sound effects | follows the style's `sfx:` switch: only our own files (`assets/sfx/`), on checked cues (no two closer than 0.3 s, at most one per 2.5 s), under the voice | `qa_check` row 19 (`tools/sfx.py`, `qa/sfx.json`) |

## Looked-at checks (write what you saw)
- Text never over the face.
- Graphics land on the spoken word.
- Pace leaves room to think (not over ~190 words per minute).
- Ending: stops 0.3–1.0 s after the last word, nothing cut off.
- Watch it at phone size (about 360 px wide) once: can every word be read, and is the frame never dead?
- Compare against the chosen style's own reference only (its `reference:` folder): does the short feel like
  that style, and nothing from another style?

## VERIFY.md template
```markdown
# VERIFY: <job-id> <file>
Date: <YYYY-MM-DD>   Editor: <agent>   Checked by: <reviewer>

| # | Check | Result | Pass |
|---|---|---|---|
| 1 | Format | 1080x1920, 30 fps, 50.9 s | ✓ |
| 2 | Loudness | -14.2 LUFS, -1.6 dBTP | ✓ |
| ... | | | |

Listen list (human confirmed): <word @ time → decision, who>
Changes from storyboard: <none / list>
Not checked and why: <list>
Score: <x>/10
```
