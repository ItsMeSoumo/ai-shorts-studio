> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_fast_paper — rhythm only (Ref 19)

Source: `shorts-references/opus_fast_paper/fast_paper.mp4`, 540x960, **16 fps** (low frame rate, a stop-motion feel), 12.0 s.
Evidence: `cuts.json`, `events.json`, `_overview/every-0.5s-1.jpg`. No strips (nothing to copy).

## (a) What we like
Uses very high-quality assets and may not be easy to automate. Check first; if it is not easy, skip it for now.

## (b) Scenes and rhythm (cuts from `measure cuts`)
| Scene | Start–end (s) | Idea |
|---|---|---|
| 1 | 0.25–1.31 | photo in a tablet on a desk flat-lay |
| 2 | 1.31–4.19 (internal swap at 2.25) | cut-out portrait on red ripple ground, a number that flips 300 → 381 |
| 3 | 4.19–5.25 | fan of bank notes |
| 4 | 5.25–8.69 | flag flat-lay, big words stacking one per beat, a map card drops in |
| 5 | 8.69–10.44 | portrait, two-line caps caption |
| 6 | 10.44–12.0 | number flip "2" → "13" with stepping cuts at 10.44, 10.69, 10.94, 11.19 (**0.25 s** apart) |
- 10 cuts in 12 s; shots: mean **1.09 s**, median 0.94 s, from 0.25 s (the final stepping run) to 3.44 s.
- **One idea per scene**; each scene holds 1–3.5 s and changes inside by adding one element per spoken beat (a word, a digit, a card). The end accelerates (cuts every 0.25 s) into the payoff number.
- A small white caption bar (2–4 words, ≈ 64 % down) runs through every scene unchanged in style: the one constant across very different pictures.

## (c) What is useful for us (no assets)
- Pace target for an idea montage: a new picture every ~1 s, faster (0.25 s) only in a short run into a key number.
- A number that flips or counts up as the payoff of the scene (we already have count-up / digit roll from Refs 16 and 18).

## (d) How to rebuild
Rhythm only: scene hosts of 1–3.5 s; for a payoff, 3–4 quick 0.25 s steps before the number lands.

## (e) Do not copy
The portrait / caricature of a real person, the bank notes, the flags, the paper composites, the low-frame-rate look as a whole, the wording.
