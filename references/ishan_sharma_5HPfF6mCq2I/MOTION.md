> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# ishan_sharma_5HPfF6mCq2I — motion study (Ref 2, "Do you have guts to do this?")

Source: `shorts-references/ishan_sharma_5HPfF6mCq2I/ref.mp4`, 1080x1920 native, 25 fps, 57.96 s.
Evidence: `camscale_12-15.json`, `camscale_full.json` (my frame-to-frame similarity tracker, `_tools/camscale.py`, ORB +
RANSAC on the picture area y 440–1140, overlays excluded), `strips/double_zoom_out/` (every 2nd frame),
`strips/experience_entry/`, `type_locate.jpg` (grid lines every 192 px), `face_12-15.json` (too noisy, ±10 %, not used).

## (a) What we like
Around 0:13-0:14 there is a double zoom-in camera move. Use something like it: double zoom-in and double zoom-out.
Use the same fonts as this video (only fonts we hold a licence for).
The main points in a big secondary font.
Captions in the primary font at about 80-90% size, white, 2-3 words at a time.

## (b) Scenes
Cuts: 2.48, 4.72, 6.28, 17.8, 20.6, 29.16, 37.72, 42.32, 43.8, 46.84, 49.92, 52.64 s. Presenter podcast shots, a phone-call
B-roll (4.72–6.28, 17.8–20.6), a two-person split (29.16–37.72: guest top, host bottom), anime-style inserts (42.3–49.9).
Title "Do you have guts to do this?" stays in the top black bar (2 lines, 74 / 67 px, white) all the time.

## (c) Measured
**1. Double zoom (camera)** — the 0:13–0:14 moment is a **double zoom-OUT** (`camscale_12-15.json`, strip `double_zoom_out`):
| Step | Frames | Duration | Scale change | On screen at that moment |
|---|---|---|---|---|
| 0 (anticipation) | 12.04–12.12 | 0.08 s | +1.6 % | — |
| 1 | 12.16–12.24 | **0.12 s** (3 frames) | 1.016 → 0.943 = **−7.2 %** | lower-third "CHRO's" appears at 12.16 |
| hold | 12.28–13.04 | 0.80 s | drift +1 % | |
| 2 | 13.08–13.24 | **0.20 s** (5 frames) | 0.953 → 0.824 = **−13.5 %** | label swaps to "Image consultants" at 13.16 |
| after | 13.28–15.5 | slow drift ±2 % | | |
Total about **0.82x** (the shot was punched in about 1.21x before). Each step is a snap (3–5 frames, near-linear, no visible
ease-in), so the closest GSAP ease is `power2.out`/`expo.out` on a 0.12–0.2 s tween (inferred from the per-frame steps
0.973, 0.973, 0.973: a constant rate, so `none` also fits).
**Double zoom-IN** exists elsewhere in the same video (`camscale_full.json`, times ±0.15 s): a single punch-in of **+24 %
in 0.16 s** at about 1.12–1.28 s; and a two-step push at about 52.3–52.4 s (**+8 %**, 0.12 s) then 55.2–55.6 s (**+30 %**
over 0.44 s in small steps). Release (zoom back) at 57.7 s: −10 % in 0.08 s.
**Our cap is 1.2x**, so for us: step 1 = 1.0 → 1.08, step 2 = 1.08 → 1.18 (or the reverse for zoom-out), 0.12 s and 0.2 s.

**2. Type system** (sizes at 1080; ink height includes ascenders and descenders)
| Role | Example (t) | Height | Colour | Style |
|---|---|---|---|---|
| Title bar | "Do you have guts / to do this?" | 74 / 67 px lines | `#fefdfd` on black | bold sans |
| Caption (primary) | "let me start" (10.0) | **47 px** | `#fffeff` | medium/bold sans, 1–3 words, lower middle y ≈ 1413 |
| Small lead-in | "from that" (52.48) | 55 px | white | sans, sits above the big word |
| Big accent phrase (secondary) | "I did at" (7.48), "AGE OF AI" (57.48) | **117–127 px** | white | bold high-contrast italic serif / condensed serif caps |
| Big accent phrase, coloured | "experience." (52.48) | **137 px** | yellow `#fdd101` | bold italic serif |
| Lower-third label | "CHRO's" (12.48) | 73 px | yellow `#fdd303` | bold sans, with a 49 px white sub-label in brackets |
- The big secondary phrase is about **2.5x** the caption. The caption is the primary sans; his "80–90 %" means caption = 80–90 % of the title sans (our confirmed numbers: title 96, caption 80).
- Text sits at y ≈ 1310–1500 (68–78 % down), always on the dark lower part of the picture.

**3. How words enter**: in the strips the caption groups swap on a single frame (no fade), and "from that / experience." was already
fully on screen through 51.88–52.48 s (no build inside that window). Nothing floats in this video.

## (d) How to rebuild in HyperFrames/GSAP
- Camera wrapper around the presenter's layer: `tl.to(cam,{scale:1.08,duration:0.12,ease:'power2.out'},t1).to(cam,{scale:1.18,duration:0.2,ease:'power2.out'},t1+0.92)`; zoom-out = the same in reverse. Put each step on the frame a new label or key word appears. Keep the transform-origin on the face (centre of the face box).
- Captions: per word group, `set(opacity:1)` on the spoken frame; accent phrase in Playfair Display Italic about 2.5x the caption, white or the one accent colour.

## (e) Do not copy
The host, the guest, the podcast set, the phone B-roll, the anime clips, the title and all wording. The fonts themselves are not identified (we use OFL Inter + Playfair Display Italic, as he confirmed).
