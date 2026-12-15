> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_bluewall_growth — motion study (Ref 11)

Source: `shorts-references/opus_bluewall_growth/bluewall_growth.mp4`, 540x960, 30 fps, 12.0 s. Sizes scaled x2 to 1080x1920.
Evidence (consecutive frames): `strips/bigwords/` (2.53–3.37 s), `strips/broll_in_behind/` (6.43–6.73 s),
`strips/tag_to_card/` (8.03–8.77 s), `strips/logo_in/` (9.30–9.67 s); `face_cutout.json`; `cuts.json`; `_overview/`.

## (a) What we like
Excellent B-roll styling for someone filmed on a green screen. Use this style.

## (b) Scenes (12 cuts)
0–1.90 presenter on a blue wall, one caption line · 1.90–6.03 full-frame B-roll of another person (no presenter), huge
words one at a time (camera punch at 2.63 and 3.33) · **6.03 presenter as a cut-out on white** · 6.57 B-roll behind him + name tag
· 7.07, 7.77 B-roll swaps behind, presenter and tag stay · 8.17 blur + card · 8.47 new blurred B-roll, tag out, logo in ·
9.40 · 10.27 web article fills the frame behind him.

## (c) Measured
**1. Presenter cut-out placement** (`face_cutout.json`, 7.1–11.9 s): face centre x **0.50–0.54**, face centre y **0.61–0.64**
(62 % down), face width **0.27–0.33** of the frame width. His body runs off the bottom edge. Everything else fills the
top 55 % behind and above him.

**2. B-roll arriving behind him** (strip `broll_in_behind`): white ground until 6.53 s; 6.57–6.60 s the new B-roll arrives
as a **whip with heavy vertical motion blur (2 frames, 0.07 s)**, sharp at 6.63 s. The presenter layer does not change.
Later swaps (7.07, 7.77 s) are one-frame cuts of the background only; he and the name tag stay (carry across the cut).

**3. Label → card → logo with background blur** (strip `tag_to_card`)
- 8.03→8.10 s: the background B-roll goes from sharp to **heavily blurred in 2 frames (0.07 s)**.
- 8.13 s: a white UI card ("role, company, dates", small logo) appears at the top, blurred and faint; sharp and solid
  by **8.20 s (0.07–0.10 s)**, with a small downward settle. It stays until the end.
- 8.47 s: one-frame cut to another, already blurred background.
- 8.50→8.60 s: the dark name tag ("JACK CONTE", condensed bold capitals, 130 px tall, white on a dark box) **slides left and
  blurs out**; 8.60→8.77 s the company logo (white, 1080-wide area at y ≈ 500) **slides in from the right and sharpens**
  (**≈0.17 s**). Tag-out and logo-in overlap, so it reads as one label turning into the logo.
- Depth rule confirmed: whenever a card or label is on top, the background behind it is blurred.

**4. Full-frame B-roll with huge words** (strip `bigwords`, 1.90–6.03 s)
- One word (or 2–3) at a time: "The / Follow", "is", "just", "not", "really", "a meaningful", "anymore", "on", "on the internet."
- Each word **pops on one frame** (no fade, no slide) and the previous one is gone on the same frame.
- Size: about **216–222 px** ink height at 1080 (cap height ≈ 150 px), white `#fefefd`, bold sans. The position changes each
  word (upper left, lower left, centre, lower right).
- Camera punches (hard zoom cuts) at 2.63 and 3.33 s on the same shot keep it alive.

**5. Captions** under the presenter: small white sans, 3–6 words, about y 1550–1700 (78–88 % down); not measured more
precisely (they sit on busy backgrounds).

## (d) How to rebuild in HyperFrames/GSAP
- presenter keyed: `#presenter {bottom:0; left:50%; transform:translateX(-50%)}` with the face at about y 1190 (62 %), scale ≤ 1.2x.
- Background swaps: separate `<video>` clips under him; entry whip = 0.07 s `filter: blur(24px)` + `y:-200→0` on the new clip, or a plain cut.
- Card: `fromTo(card,{opacity:0,y:-20,filter:'blur(10px)'},{opacity:1,y:0,filter:'blur(0)',duration:0.1})` and at the same time
  the background `filter: blur(0→18px)` over 0.07 s (pre-render a blurred copy of the B-roll if CSS blur is slow).
- Label → logo: tag `x:0→-120, blur 0→12, opacity→0` 0.1 s; logo `x:120→0, blur 12→0` 0.17 s, starting 0.1 s later.

## (e) Do not copy
Both people, the company names and logos (Patreon, SXSW, Rivian), the article, the wording.
