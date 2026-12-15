> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_ringlight_red — motion study (Ref 21, last seconds only)

Source: `shorts-references/opus_ringlight_red/ringlight_red.mp4`, 540x960, 30 fps, 12.0 s. Sizes scaled x2 to 1080x1920.
Evidence (consecutive frames): `strips/card_in/` (7.53–8.13 s), `strips/outline_draw/` (10.00–10.57 s); `cuts.json`; `_overview/`.

## (a) What we like
At 12 s the B-roll image and the animation on it are good. Nothing else to copy.

## (b) Scenes
Cuts 0.07, 0.17, 3.43, 3.87, 5.53, 6.37, 7.57, 7.70. **Liked part: 7.57–12.0 s**: a wide dark studio B-roll (two people at a table under ring lights) stays in the lower part; a dark-blue chart card sits over its upper part.

## (c) Measured
**1. Card entrance** (strip `card_in`): hard cut to the wide B-roll at 7.57 s; the card **fades in with a blur from 7.60 s and is sharp by ≈7.80 s (0.17–0.2 s)**; the title, the subtitle and all five rows come in **together** with the card (no row stagger in this clip). No visible slide.
- Card: x ≈ 162–892 (**730 px, 68 % of the width**), y ≈ 136–1200, dark navy with a blue glow at the top (title area `#171e5a`), white title ("Top …", cap ≈ 32 px), rows of ≈ 44 px text with a small cover image and a rank number. The B-roll behind stays sharp, and the card reads because it is dark and opaque.

**2. Accent outline drawn round one row** (strip `outline_draw`)
- 10.17 s: a red stroke starts at the **top-right corner** of row 3 and draws **down the right side** (10.17–10.30 s), **along the bottom right→left** (10.30–10.50 s), then **up the left side and across the top** (10.50–≈10.65 s): one continuous rectangle stroke, **≈0.45–0.5 s**, near-constant speed (≈4,000 px/s along the perimeter at 1080).
- Box 756x128 px at 1080 (x 160–916, y 720–848), red **`#d80c12`**, stroke ≈ 4 px with a soft red outer glow, slightly rounded corners. It stays to the end (1.3 s hold).
- The row is chosen by the speech (he names the third show).

## (d) How to rebuild in HyperFrames/GSAP
- Card: `fromTo(card,{opacity:0,filter:'blur(12px)'},{opacity:1,filter:'blur(0)',duration:0.2,ease:'power2.out'})`; rows may get a 0.05–0.08 s stagger in our version (VIS-07 says rows build).
- Outline: SVG `rect` with `rx 8`, `pathLength=1`, start point at the top-right (rotate the path start), `dashoffset 1→0` 0.5 s `none`, `filter: drop-shadow(0 0 8px accent)`.

## (e) Do not copy
The real chart, show names, covers and the platform style; the two people; everything before 7.57 s. Our list is our own sourced data.
