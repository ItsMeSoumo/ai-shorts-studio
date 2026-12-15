> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_bookshelf_glass — motion study (Ref 16)

Source: `shorts-references/opus_bookshelf_glass/bookshelf_glass.mp4`, 540x960, 30 fps, 12.0 s, one continuous shot (1 detector
cut at the card swap, not a camera cut). Sizes scaled x2 to 1080x1920. Evidence (consecutive frames unless noted):
`strips/cards_fly_in/` (0.83–1.73 s), `strips/cards_exit_statin/` (5.90–6.57 s), `strips/countup_bar/` (every 2nd frame,
6.90–8.27 s), `strips/second_card/` (9.73–10.33 s), `_overview/`.

## (a) What we like
Good infographic style.

## (b) Scenes
One shot of the presenter at a desk. Graphics only in the empty space above his head (y ≈ 180–780 at 1080):
0–6.1 headline pill + 4 profile cards (2 then 2x2) · 6.1–6.2 all leave · 6.23–12 stat card counting to 5.2M · 9.87 a second card stacks below and counts to 40.7K.
Captions: one word at a time, white bold sans, fixed at chest height (≈65 % down).

## (c) Measured
**1. Profile cards fly in on each spoken name** (strip `cards_fly_in`)
- Card 1: the round avatar appears first as a dot (0.90 s), the dark card body grows out to the right of it with a blur, sharp by 1.03 s → **0.13 s**.
- Card 2 at 1.10 s (**+0.20 s**), card 3 at 1.37 s (**+0.27 s**), card 4 at 1.53 s (**+0.17 s**): each on its spoken name; each **0.13–0.17 s**, origin = the avatar (scale-x from the left edge plus blur 8→0). No overshoot visible.
- Layout: 2 columns, cards ≈ 360x90 px at 1080, dark translucent `#1e1b23` with a light border, white name + small grey count.

**2. Cards leave together** (strip `cards_exit_statin`): 6.10→6.17 s all four blur and fade out at once (**≈0.07–0.1 s**), no stagger.

**3. Stat card + count-up + bar** (strips `cards_exit_statin`, `countup_bar`)
- Card enters 6.23 s blurred and faint, sharp by 6.37 s (**0.13 s**), small x settle.
- Number "0" holds while he speaks the name, then **counts 0 → 5.2M over 0.77 s (7.03–7.80 s)**. Sampled values (fraction of 5.2M):
  0.10 at 0.07 s, 0.31 at 0.13 s, 0.46 at 0.20 s, 0.60 at 0.27 s, 0.69 at 0.33 s, 0.79 at 0.40 s, 0.87 at 0.47 s, 0.92 at 0.57 s, 0.96 at 0.63 s, 1.0 at 0.77 s → **`power2.out`** fits (expected 0.32 / 0.58 / 0.77 / 0.91 at those points).
  The number lands just after he says "5.2 million" (overview: the caption "5.2 million" at 7.5 s).
- A thin blue bar under the card fills left→right **in sync with the number** (same 0.77 s, same ease). Bar width ≈ 768 px at 1080 (x 152–920), about 6–8 px thick, `#007dfd`.
- Number: blue `#057cf2`, cap height ≈ 40 px at 1080, right-aligned in the card, with a tiny "followers" label under it.
- Card: x 152–920 (**768 px, 71 % of the width**), y ≈ 470–660, dark translucent, rounded ≈ 16 px.

**4. Second card stacks below** (strip `second_card`): enters 9.87 s blurred, sharp by 9.97 s (**0.10 s**), then drifts up ≈ 6 px into place by 10.07 s. Same layout; its number counts 0 → 40.7K later (≈10.6–11.5 s, red `#c75949`, read from the overview, not frame-measured). Gap between cards ≈ 20 px.

## (d) How to rebuild in HyperFrames/GSAP
- Card entrance at the spoken name: avatar `scale 0→1` 0.07 s, body `scaleX 0.3→1 (origin left), blur 8→0, opacity 0→1` 0.13 s `power2.out`.
- Exit together: `to(cards,{opacity:0,filter:'blur(10px)',duration:0.1})`, no stagger.
- Count-up: GSAP tween on a proxy `{v:0}→{v:5.2}`, `duration:0.77, ease:'power2.out'`, `onUpdate` writes the formatted number with tabular figures; the bar `scaleX 0→1` (origin left) on the same tween. Our numbers must be sourced.

## (e) Do not copy
Real people's photos, names, handles and follower counts (hormozi, steven, danmartell, leila, flightstory), the presenter, the headline wording.
