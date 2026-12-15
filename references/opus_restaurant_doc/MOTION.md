> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_restaurant_doc — rhythm only (Ref 20)

Source: `shorts-references/opus_restaurant_doc/restaurant_doc.mp4`, 540x960, 30 fps, 12.0 s.
Evidence: `cuts.json`, `events.json`, `_overview/every-0.5s-1.jpg`. No strips (nothing to copy).

## (a) What we like
The storyline uses classic old-school assets. These probably cannot be copied.

## (b) Scenes and rhythm (15 detector cuts; several are image swaps inside one scene)
| Beat | Start–end (s) | What |
|---|---|---|
| 1 | 0.20–1.30 | speaker, sharp |
| 2 | 1.30–3.70 | the same shot **blurred** as a backdrop; archive pages swap on top every ≈0.6 s (1.30, 1.93, 2.60, 3.20); a serif kicker "the story with" builds word by word; "THE TRANSITION" at the bottom |
| 3 | 3.70–5.03 | dark paper ground, one small rounded photo card, "from a GROCERY STORE" |
| 4 | 5.03–6.33 | light paper ground, "to a RESTAURANT", photo card |
| 5 | 6.33–8.03 | speaker with a name tag + hand-drawn arrow, captions with one italic serif accent word ("progression") |
| 6 | 8.03–9.37 | full-frame archive photo, tilted page |
| 7 | 9.37–9.97 | speaker ("about spices") |
| 8 | 9.97–12.0 | dark ground, dated card ("14 June 1985"), photos swap every ≈0.75 s (9.97, 10.73, 11.53) |
- Shots: mean **0.75 s**, median 0.63 s (detector), but the **story beats are 1.3–2.4 s**: inside a beat the picture changes every 0.6–0.75 s while the layout and the kicker text stay.
- The speaker returns every 3–4 s (1.3 s, 6.3 s, 9.4 s) for ≤ 1.7 s, between archive beats.

## (c) What is useful for us (no assets)
- **Layout stays, picture swaps**: inside one beat keep the card frame, ground and kicker text, and swap only the image every 0.6–0.75 s.
- Blur the speaker shot as a backdrop for cards (as in Ref 11).
- Name tag with a thin hand-drawn arrow when the speaker first appears; one italic serif accent word in small captions.

## (d) How to rebuild
Beat = one composition with a fixed card frame; images as timed `<img>` clips 0.6–0.75 s each inside the frame; speaker clip with `filter: blur(14px)` under the card.

## (e) Do not copy
The newspaper pages and their mastheads, the archive photos, the shop name and the person, the film-frame look, the wording.
