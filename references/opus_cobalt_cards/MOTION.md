> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_cobalt_cards — motion study (Ref 13)

Source: `shorts-references/opus_cobalt_cards/cobalt_cards.mp4`, 540x960, 25 fps, 12.0 s. Sizes scaled x2 to 1080x1920.
Spoken times: `shorts-references/opus_cobalt_cards/study_spoken_words.json` (Groq large-v3 + turbo on the clip's own audio, made
earlier; reused, not re-transcribed). Evidence: `strips/zigzag_words/` (consecutive, tile crop, 6.20–7.16 s),
`strips/tile_exit/` (7.60–7.96 s), `cuts.json`.

## (a) What we like
When the speaker says "waiting for the right moment", watch how the text appears and note it.

## (b) Scenes (8 cuts)
0–0.64 · 0.64 · 1.52 · 2.44 · 3.12 · 4.64 presenter and card scenes · **5.80–7.80 photo tile on a light ground ("Forget" → "waiting for the right moment.")** · 7.80–10.52 presenter, big "This" · 10.52–12.

## (c) Measured
**1. Word timing vs speech** (strip `zigzag_words`, 25 fps = 0.04 s per frame)
| Word | Spoken start | First frame on screen | Lag |
|---|---|---|---|
| waiting | 6.18 | 6.28 | +0.10 s |
| for | 6.50 | 6.52 | +0.02 s |
| the | 6.66 | 6.64 | −0.02 s |
| right | 6.78 | 6.84 | +0.06 s |
| moment. | 6.98 | 7.08 | +0.10 s |
Mean lag **+0.05 s** (range −0.02 to +0.10): each word lands on the frame it is spoken, within ±3 frames.

**2. How a word appears**: fully visible on its first frame, **no fade, no blur, no slide, no scale** (a one-frame pop). Once in, a word stays until the scene ends. The previous big word "Forget" vanishes on the same frame "waiting" appears (6.28 s).

**3. Placement and size**
- Photo tile: **564x564 px** at 1080 (52 % of the width), centred, y 686–1250 (centre at 50 %), soft drop shadow, on a flat light ground `#eaeaea`–`#efefef`.
- Zigzag down the tile: "waiting" top-left (y ≈ 754), "for" right, "the" left-centre, "right" right, "moment." bottom-right.
- Words are small: "waiting" box 114x34 px at 1080 (font ≈ 36 px), white `#fffffa`, regular weight. "moment." is the last word, **bigger and bolder** (≈1.4x, read from the strip, not measured with ink). The earlier "Forget" is huge (≈430 px wide, bold), across the tile.
- Our minimum caption size is 54 px; these words are below it, so scale the whole tile composition up (or accept small words only as a decorative zigzag over a big image).

**4. Exit** (strip `tile_exit`): 7.60–7.76 s the tile stays; **hard cut at 7.80 s** to the presenter, whose first frames are blurred and sharpen over 7.80–7.96 s (**≈0.16 s blur-in on the incoming shot**), with "This" big on top.

## (d) How to rebuild in HyperFrames/GSAP
- Per word: `tl.set(word,{opacity:1}, spokenStart + 0.05)` (no tween). Zigzag positions from a list (left, right, left, right, bottom-right), last word `font-size ×1.4, weight 800`.
- Incoming shot after a card scene: `fromTo(shot,{filter:'blur(14px)'},{filter:'blur(0px)',duration:0.16,ease:'power2.out'})` on the cut frame.

## (e) Do not copy
The photo (people on a pavement), the presenter, the wording. Use our own illustrative image for the idea being said.
