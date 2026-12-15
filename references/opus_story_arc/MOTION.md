> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_story_arc — motion study (Ref 22)

Source: `shorts-references/opus_story_arc/story_arc.mp4`, 540x960, **24 fps**, 12.0 s. Sizes scaled x2 to 1080x1920.
Evidence: `strips/curve_draw/` (every 2nd frame, 3.92–5.33 s), `strips/label_pop/` (7.17–7.58 s), `strips/label_pop2/`
(8.08–8.46 s), `camscale_chart.json` (my similarity tracker on the chart area), `cuts.json`, `_overview/`.

## (a) What we like
Good for learning split screens: the speaker at the bottom, B-roll and animations above, and the speaker fitted
neatly inside a box.

## (b) Scenes (4 cuts)
0–1.75 split: light grid ground, a phone-screen card with a pink retention curve, title "This Is The Reason Why Your **Video Fails**" · 1.75–3.96 presenter full frame (cut 2.79 = punch-in) · **3.96–11.42 split: black ground, "Traditional *Story Arc*" chart that draws and labels itself** · 11.42–12 presenter full frame.
Split for 9.3 s of 12 (78 %), full frame only while he just talks.

## (c) Measured
**1. The split layout**
- Speaker box: top edge at **y ≈ 1340–1400** (70–73 % down), side margin **≈ 68 px**, width ≈ 944 px (87 %) (measured 1000 px including his hand crossing the edge), rounded corners, runs to near the bottom edge (small bottom margin, not measured exactly). He is framed head-and-shoulders inside it, face in the upper half of the box.
- Caption: one small bold white line **between** the visual and the box (y ≈ 1170–1220, ≈ 48 px tall), never over the face or the chart.
- Visual area: top ≈ 65 % of the frame, plain light grid `#e0dfde` or black `#040404`.

**2. Chart builds as he speaks** (strip `curve_draw`)
- 4.00–4.25 s: title fades in (white bold sans "Traditional" + italic serif "Story Arc", 0.25 s).
- 4.17–4.42 s: the y-axis line draws upward (0.25 s); the x-axis follows.
- **4.42→≈5.25 s: the red curve draws left to right (≈0.85 s)** behind a glowing leading dot; white dots stay on the curve as it passes (5 points). Curve red `#a00308`–`#d0101a` with a soft red glow.
- The chart pans slightly to follow the leading edge.

**3. A label per spoken word** (strips `label_pop`, `label_pop2`)
- "Initial Conflict" is in place at 7.17 s; "Rising Action" grows out of its dot: starts at 8.08 s narrow and blurred, **widens to the left from its dot and sharpens by 8.25 s (≈0.17 s)**; "Climax", "Falling Action", "Resolution" follow on their words (≈9.5, 10.0, 11.0 s from the overview).
- Labels: small white rounded tags with bold black text (≈ 26–30 px at 1080), attached to the curve dots.

**4. Camera on the chart** (`camscale_chart.json`): push-in **+9 % over 0.26 s** (9.92–10.18 s, around "climax"), hold with a pan, then pull-out **−11 % over 0.26 s** (10.59–10.85 s). Smooth (per-frame steps 1.02 → 1.004), so an ease-out.

## (d) How to rebuild in HyperFrames/GSAP
- Layout: presenter in `#box {left:68px; right:68px; top:1360px; bottom:40px; border-radius:36px; overflow:hidden}` (his scale ≤ 1.2x); caption at y ≈ 1200; visual in y 220–1150.
- Curve: SVG path with `pathLength=1`, `dashoffset 1→0` 0.85 s `none` + a glow dot on `MotionPathPlugin` (or the sampled path) at the same progress; points `scale 0→1` as the head passes.
- Labels: `fromTo(tag,{scaleX:0.2,opacity:0,filter:'blur(6px)'},{scaleX:1,opacity:1,filter:'blur(0)',duration:0.17,transformOrigin:'right center'})` at the spoken word.
- Chart camera: `to(chart,{scale:1.09,duration:0.26,ease:'power2.out'})` … `to(chart,{scale:1,duration:0.26})`.

## (e) Do not copy
The presenter, the retention screenshot, the wording ("Traditional Story Arc", stage names) and the music track.
