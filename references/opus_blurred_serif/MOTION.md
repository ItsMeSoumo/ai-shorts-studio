> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_blurred_serif — motion study

Source: `shorts-references/opus_blurred_serif/blurred_serif.mp4`, 540x960, 30 fps, 12.0 s, 360 frames, sound yes.
All sizes below are scaled to 1080x1920 (x2). Times are source seconds. Evidence: `strips/*/range-*.jpg`
(consecutive native frames), `curve_*.json`, `look_*.json`, `probe.json`, `cuts.json`, `events.json`, `_overview/`.

## (a) What we like
Excellent. I want videos like this one overall, with text in different positions.
Very, very clean fonts. Copy the overall cleanliness.
Look at the frames yourself and try to match them.

## (b) Scenes (cuts verified on adjacent frames)
| # | Start–end (s) | Content |
|---|---|---|
| 1 | 0.00–4.70 | Presenter full frame, dark backdrop fading to near-black at the bottom; lower text "This 16-year-old makes $3,000…", number chip |
| 2 | 4.70–8.00 | Hard cut to empty off-white ground; white UI card; headline above the card built word by word |
| 3 | 8.00–10.37 | Presenter again; numbered diamond badge + "Step One" (blurred ghost) + small caption "He got amazing at video editing" |
| 4 | 10.37–12.00 | Hard cut to off-white; collage of cards builds outward from the centre |
Pace: 3 hard cuts in 12 s; all other change is build-up inside a scene.

## (c) What we like, measured
**1. Words appear one at a time with a blur-in** (strip `word_blurin`, 0.35–0.85 s)
- "16-year-old" goes from blurred and dim to sharp in about **3 frames = 0.10 s** (f10→f12). No slide visible (y change < 2 px at 540). The serif word "This" lands first, then the sans words.
- Same on the light scene (strip `cut_to_light`): "Joined" from faint to sharp 4.83→4.93 s (**0.10 s**); "Ultimate" blurs in 5.13→≥5.23 s (0.10–0.13 s).
- Words stay on screen once in; the whole line leaves with the cut.

**2. The number chip** (strip `chip_pop`, 0.93–1.57 s; `curve_avatar.json`, `curve_number.json`)
- The round photo appears first, centred (by 0.93 s).
- 1.20–1.30 s: "$3,000" fades in blurred, small (4 frames, ~0.13 s).
- 1.13–1.67 s: the number grows (ink width 101→214 px at 540, so about **2.1x**), and the avatar slides left (pulse of about 23 px at 540 = **46 px at 1080**) over **0.33 s**. Measured eases: number `power4.inOut` (rmse 0.18) / `sine.out`; overshoot **15–19 %** (partly the glow). Confidence low: the blurred background moves behind the chip.
- 1.43–1.53 s: a soft white glow swells round the number, then settles (about 0.1 s up, 0.1 s down).
- Sizes at 1080: "$3,000" cap height about **132 px** with the glow (`#f8fefe` on `#0c0f13`); sub-label "per month · editing videos" **34 px** high, grey `#b6b9bd`. Chip centre at about y 1500 (78 % down).

**3. Type sizes, colours, positions**
| Element | t (s) | Box at 1080 (x, y, w, h) | Colour |
|---|---|---|---|
| "This 16-year-old" line (dark scene) | 0.9 | 210, 1138, 598, 80 | `#f3f2f5` on `#17171b` |
| "You won't believe / how he does it" (top) | 4.6 | 162, 40, 762, 188 (2 lines, 84 / 88 px) | white on `#303131` |
| "Joined Ultimate Editors back in" (light) | 7.2 | 146, 306, 788, 54 | sans `#191d2b`-ish grey; serif accent `#3f6593` (anti-aliased; the solid colour is a deeper blue) |
| "February 1st" | 7.2 | 360, 390, 364, 62 | `#191d2b` |
- Light ground: `#efede8`–`#f3f1ed`, faint lighter centre (`look_light.json`, 3x6 grid). The card is near white `#f8f8f8`–`#f9f9f9`.
- Positions: lower middle 59 % (scene 1), top 2–12 % (scene 1 end, outside our safe zone), upper 16–23 % (scene 2), lower 66–78 % (scene 3 caption, chip).

**4. Scene change to the light scene** (strip `cut_to_light`, 4.53–5.23 s)
- Hard cut at **4.70 s** to an empty off-white frame. It stays empty for **0.13 s** (4 frames).
- The card fades in with a blur from 4.83 to about **5.03 s (0.20 s)**, with no visible slide. The headline starts on the same frame as the card (4.83 s).

**5. Card collage at the end** (strip `collage_build`, 10.30–11.27 s, every 2nd frame)
- Hard cut at 10.37 s to an empty ground, then the cards fade and blur in one after another: top card 10.57 s, left card 10.70 s, centre dark card 10.87 s (sharp by 11.00 s, ~0.13 s), right 10.87 s, bottom 11.07 s, top-left 11.20 s. **Stagger 0.13–0.20 s**; each card takes about 0.13 s. The outer cards stay blurred (depth).

## (d) How to rebuild in HyperFrames/GSAP
- Word: `fromTo(word, {opacity:0, filter:'blur(10px)'}, {opacity:1, filter:'blur(0px)', duration:0.1, ease:'power2.out'})` at the spoken time; no y move. (TYPE-02 now says pop, not blur: use this only where the editor chooses the blur look.)
- Chip: avatar `scale 0→1` (0.2 s); then number `opacity/blur 0.13 s`, then the chip group `x:-46`, number `scale:0.5→1`, 0.35–0.55 s `power3.inOut`; glow = `text-shadow` 0→18 px→8 px over 0.2 s.
- Scene cut: hard cut to an empty ground, 0.13 s hold, the card `opacity + blur(12px)→0` over 0.2 s; headline words start on the same frame.
- Collage: cards `opacity/blur` 0.13 s each, `stagger:0.15`, from the centre outward; outer cards keep `blur(3–6px)`.

## (e) Do not copy
The presenter, the "Ultimate Editors" community post, the person's name and photo, the course thumbnails, and the wording. Copy only the look: ground, type pairing, word build, chip, card entrance, collage rhythm.
