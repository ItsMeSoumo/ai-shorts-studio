> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_wood_serif — motion study (Ref 8)

Source: `shorts-references/opus_wood_serif/wood_serif.mp4`, 540x960, 30 fps, 12.0 s. Sizes scaled to 1080x1920 (x2).
Evidence: `face_full.json` (49 samples, face box per 0.25 s), `strips/push_in_open/` (every 3rd frame, 0–1.87 s),
`strips/broll_behind/` (consecutive, 2.5–3.37 s), `cuts.json`, `_overview/`.

## (a) What we like
The two best things: the CapCut-style camera motion, where the face always stays in the centre of the screen and
everything else moves around it; and the B-roll behind the speaker, which suits us because we already film on a
green screen.

## (b) Scenes
0–4.80 presenter at desk (B-roll behind him from 2.83 s) · hard cut 4.80 · 4.80–10.87 presenter, slow camera moves · cut 10.87 · 10.87–12 wider presenter shot.

## (c) Measured
**1. Face-centred camera** (`face_full.json`, values are fractions of the frame)
- Face centre x stays **0.46–0.53** for the whole clip (one outlier frame per shot): the face never leaves the centre column; the shelf, logo and plant move around it.
- **Opening push-in 0–1.8 s**: face width 0.206 → 0.457 of the frame width, **2.2x**, while the face centre rises from y 0.37 to 0.27 (into the upper third). Normalised progress 0.32 at 0.23 s, 0.66 at 0.5 s, 0.80 at 1.0 s, 0.96 at 1.5 s: between `power2.out` and `power3.out`, duration **≈1.8 s**.
- 4.80–6.0 s: face width 0.40 → 0.32 (**−20 % in ~1 s**, a pull-back after the cut); 6.0–10.73 s: slow push 0.32 → 0.41 (**1.27x over 4.7 s**, near-linear). Face centre y stays 0.26–0.30.
- So the camera is never still: a fast push on the first shot, a pull-back after each cut, then a slow push.
- **Our limit: 1.2x** (720p source, confirmed). The 2.2x push is out of reach; the shape (push → hold → pull back after a cut, face locked at x 0.5, y about 0.27–0.30) is what to copy, scaled to 1.0–1.2x.

**2. B-roll behind the cut-out** (strip `broll_behind`)
- 2.83–3.00 s (**≈0.17 s**, 5 frames): the studio background cross-dissolves into a full-frame B-roll clip, while the presenter stays sharp in front (he is a cut-out).
- At the same time the presenter shrinks and moves down: face width 0.424 → 0.335 (**−21 %**) and face centre y 0.235 → 0.50 (**≈500 px down at 1080**) over 2.73–3.5 s (≈0.75 s, ease-out). The B-roll fills the top half; his head sits at mid-frame.
- At the cut back (4.80 s) the B-roll ends with a hard cut.
- Glowing typewriter words over the B-roll ("CUIDAR DELA", yellow with a warm glow): letters appear one by one from 2.97 s, about **0.05 s per letter**, each letter with a short blur; the line is complete by about 3.3 s. Over the plain studio the same style is white ("A PIOR coisa", "que VOCÊ pode"); a word blurs out and the next one types in over 0.1–0.2 s.

## (d) How to rebuild in HyperFrames/GSAP
- Face-locked camera: wrap presenter + background in one `#cam` layer; `transformOrigin` = the face centre from the key matte (per scene, from the first frame); push `scale 1.0→1.18` 1.8 s `power2.out` on the first shot, pull back `1.18→1.0` 1 s after a cut, slow push `1.0→1.1` linear across a long shot. Keep x locked so the face stays at frame x 0.5.
- B-roll behind: the B-roll `<video>` under the keyed presenter; `opacity 0→1` 0.17 s while presenter `scale 1→0.8, y +500` 0.75 s `power2.out`.
- Typewriter glow (optional, he did not name the text): per-letter `opacity/blur` stagger 0.05 s, `text-shadow` glow.

## (e) Do not copy
The presenter, the set, the logo on the wall, the care B-roll, the Portuguese wording, the typewriter font (not identified, and he did not ask for the text style).
