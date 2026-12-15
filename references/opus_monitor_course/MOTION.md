> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_monitor_course — motion study (Ref 17)

Source: `shorts-references/opus_monitor_course/monitor_course.mp4`, 540x960, 25 fps, 12.0 s. Sizes scaled x2 to 1080x1920.
Spoken times: `shorts-references/opus_monitor_course/study_spoken_words.json` (Groq large-v3 + turbo, made earlier, reused).
Evidence (consecutive frames): `strips/serif_words/` (2.84–3.44 s), `strips/transition_warp/` (6.40–7.04 s),
`strips/arrows_labels/` (6.96–7.68 s), `strips/cut_blur_back/` (8.92–9.28 s); `camscale_labels.json`; `cuts.json`; `_overview/`.

## (a) What we like
The whole video looks like the work of a professional editor. Study it and take the important lessons.

## (b) Scenes and cuts vs keywords
| Cut (s) | Keyword (spoken s) | Offset | New scene |
|---|---|---|---|
| 2.32 | "how" 2.30 | +0.02 | closer framing (punch-in cut) |
| 4.12 | "What" 3.96 | +0.16 | B/W behind-the-scenes, big "What is the secret sauce" |
| 5.40 | "all of" 5.26 | +0.14 | B/W phone on a stand, "all", "smooth transitions" |
| 6.56 | "transitions" 6.16 | (+0.40) | 0.4 s warp montage |
| 6.96 | "text" 6.96 | 0.00 | white ground, "ANTONIO" with labels and arrows |
| 7.80 | "colors" 7.86 | −0.06 | saturated blue ground, presenter in a tilted phone card |
| 8.28 | "and / sounds" 8.26 / 8.52 | −0.24 | black ground, waveform, "sounds" |
| 9.08 | "Well" 9.00 | +0.08 | presenter, words behind his head |
**10 cuts in 12 s**; the scene cut lands within **−0.24…+0.16 s** of its keyword (mean ≈ +0.03 s, excluding the montage).

## (c) Measured
**1. Words pop on the spoken frame; size and font change inside a phrase** (strip `serif_words`)
- "How do you" (bold sans, **70 px** ink at 1080, white) sits above; "edit" pops at 3.00 s (spoken 2.90, +0.10), "your" 3.20 (3.16, +0.04), "videos?" 3.44 (3.34, +0.10). Each word is **fully on in one frame** (no fade).
- The second line is a high-contrast **italic serif, ≈ 80 px** ink, offset to the right of the first line, so the phrase reads as two sizes and two fonts.
- Elsewhere: "What / is the / secret / sauce" stacked bold sans (240 px block), "smooth" big with a tiny faded "transitions" under it, "lucky" italic serif, "serious" tiny. Key words big, joining words small.
- Opening: "professional" and "video editor" in white on a **blue highlight box `#293cec`**, at the top, partly behind his head.

**2. Transition for "transitions"** (strip `transition_warp`): hard cut at 6.56 s into a **0.40 s montage**: a new image every **2 frames (0.08 s)**, shown through a strong **barrel / lens-warp frame** with a dark vignette and light streaks; hard cut out at 6.96 s. (Shader-type effect; licence or self-made.)

**3. "Text animations" scene: zoom-out reveal** (`camscale_labels.json`, strip `arrows_labels`)
- The whole white composition ("ANTONIO" in a wide black sans, cap ≈ 108 px at the end, plus small labels Editor / Creative / Storyteller / Strategist / Mentor / Marketer with thin arrows) starts cropped and **zooms out continuously from ≈1.87x to 1.0x over 0.84 s** (6.96–7.80 s).
- Per-frame scale 0.936 → 0.98: an **exponential ease-out (`expo.out` / `power3.out`)** that is still moving at the cut. The labels and arrows do **not** draw on here; they are already in place and ride the zoom.
- The letters of "ANTONIO" change shape a little across frames (the letter-morph he saw); not measured further.

**4. Colour grounds**: white `#f2f2f2` (text scene), saturated blue **`#213cf1`** (colours scene), black (sounds scene), warm dark presenter shots, B/W behind-the-scenes. The type stays white or black.

**5. Cut back with blur and text behind the head** (strip `cut_blur_back`): hard cut at 9.08 s; the first **2 frames (0.08 s) are motion-blurred** and slightly zoomed, sharp by 9.16 s. Big words ("Well", "my", "friend") then sit at the top **behind his head** (the head covers part of the word), about 150–220 px tall.

## (d) How to rebuild in HyperFrames/GSAP
- Word pops: `tl.set(word,{opacity:1}, spoken+0.05)`; line 1 Inter 700 ≈ 76 px, line 2 Playfair Italic ≈ 88 px, indented.
- Cut on keyword: scene host `data-start` = keyword time −0.05 s.
- Zoom-out reveal: `fromTo(scene,{scale:1.87},{scale:1,duration:0.9,ease:'expo.out'})` with the cut at 0.84 s.
- Incoming-shot blur: `fromTo(shot,{filter:'blur(12px)',scale:1.06},{filter:'blur(0)',scale:1,duration:0.08})`.
- Text behind the head: the word layer under the keyed presenter layer (needs the key matte; ours is already keyed).
- Warp montage: needs a shader or SVG displacement; build it ourselves or take a licensed one.

## (e) Do not copy
The presenter, his name ("ANTONIO"), the banknote images, the studio footage, the wording.
