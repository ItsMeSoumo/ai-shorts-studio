> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_orange_accent — motion study (Ref 18)

Source: `shorts-references/opus_orange_accent/orange_accent.mp4`, 540x960, 30 fps, 12.0 s. Sizes scaled x2 to 1080x1920.
Evidence: `strips/stepbuild/` (every 3rd frame, 1.40–2.97 s), `strips/free_pop/`, `strips/card_build/`, `strips/digit_roll/`
(consecutive), `cuts.json`, `_overview/`.

## (a) What we like
Very good animations. We would need these; the editor would have to write the code for them itself.

## (b) Scenes (5 cuts)
0–1.43 presenter low in frame, blurred dark icon above, italic serif caps word per beat · **1.43–3.93 white scene that builds
step by step** · 3.93–5.33 presenter, small bold captions, orange pop word "free" · 5.33–6.53 product card on a grey vignette ·
**6.53–10.07 code-hosting card builds and counts up, presenter at the bottom** · 10.07–12 presenter.

## (c) Measured
**1. Step-by-step build on white** (strip `stepbuild`; one element per spoken beat)
| t (s) | Element | How |
|---|---|---|
| 1.43 | hard cut to white | — |
| 1.47→1.53 | small mascot | fades in, **0.07 s** |
| 1.60→1.80 | light on a stand | **drops in from the top edge**, swings to rest, ≈0.2 s |
| 1.87→2.00 | boom microphone | slides in from the right, **0.13 s** |
| 2.00→2.13 | light cone | fades in, 0.13 s |
| 2.23 | four corner brackets | pop on one frame |
| 2.43→2.57 | "REC" + running timecode | fade in; the timecode keeps counting |
| 2.63→2.77 | clapperboard | scale pop next to the mascot |
**Step interval 0.2–0.27 s.** One italic serif capital word under it per beat ("CLAUDE", "INTO", "LITERALLY", "A FULL", "PRODUCTION"): black, **≈90 px** tall at 1080, y ≈ 1268–1358, each popping on one frame.
- Mascot orange `#e27d52`.

**2. Orange pop word** (strip `free_pop`): "completely" (white italic serif) is on screen; **"free" rises from behind it**, starting at 4.87 s, overshoots slightly and settles by about 5.07 s (**≈0.2 s, `back.out`-like**). Bold rounded sans, orange **`#fba771`** (anti-aliased; solid ≈ `#ff8a3d`), ≈ 60 px tall, at y ≈ 1372 (71 %), over the presenter's chest.

**3. Card build** (strip `card_build`, 6.93–7.47 s): a big centred logo holds (6.93–7.20), **shrinks to ≈60 % and moves up** (7.20–7.27, 0.07 s), then the repo name fades in (7.27–7.33), a star icon (7.33), and a grey placeholder number "00.0k" (7.33–7.40) → **stagger ≈0.03–0.07 s**, the whole card in ≈0.25 s.

**4. Digit-roll count-up** (strip `digit_roll`, 7.40–8.37 s): the placeholder darkens from grey to black (7.43–7.50 s); then **each digit column rolls vertically with motion blur** (an odometer), and the digits **settle left to right**: the first digit ("6") by ≈8.00 s, the second ("2") by ≈8.10 s, the decimal digit last (≈8.4 s+). Total **≈1.0 s**. Number: bold sans, cap ≈ **92 px** at 1080, `#1f1f24`, centred at y ≈ 540; small chips for "8k" and "332" under it. The presenter sits in the lower half under the card with a soft white fade at his top edge.

## (d) How to rebuild in HyperFrames/GSAP
- Step build: one SVG per element, entrances `y:-300→0` (stand, `back.out(1.2)` 0.2 s), `x:+300→0` (boom, 0.13 s), `opacity` (cone), `set` (brackets), `scale 0→1` (clap, 0.13 s `back.out(2)`), each at the spoken beat. Our own drawings only.
- Pop word: a mask box above the line; word `y:+40→0, scale 0.9→1` 0.2 s `back.out(1.7)`, accent colour.
- Digit roll: one column per digit with 0–9 stacked; `y` tween to the target digit, `duration 0.6–0.9`, `stagger 0.1` left→right, `ease:'power3.out'`, plus a `blur(4px)→0` while moving.

## (e) Do not copy
The pixel mascot, the clapperboard character, the GitHub logo and repo name, the product name and its numbers, the presenter, the wording.
