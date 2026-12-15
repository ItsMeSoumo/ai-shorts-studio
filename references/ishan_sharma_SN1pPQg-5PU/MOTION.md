> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# ishan_sharma_SN1pPQg-5PU — motion study (Ref 1, "Have you tried this?")

Source: `shorts-references/ishan_sharma_SN1pPQg-5PU/ref.mp4`, 1080x1920 (native, no scaling), 25 fps, 48.53 s.
Evidence: `strips/infographic_0s3/` (every 2nd frame), `strips/dont_have_entry/`, `strips/plain_caption_entry/`
(consecutive), `curve_icon_top.json`, `curve_word_who.json`, `cuts.json`, `_overview/every-2.5s-1.jpg`.

## (a) What we like
I want the infographic style seen at 0:03.
Text changes size through the video (sometimes small, sometimes big, sometimes coloured) and it is arranged so it
still looks good. I want that, but it must never become annoying.
Some text appears plainly and some floats in with an animation. Both work.

## (b) Scenes (cuts from `measure cuts`, checked on the overview)
0.04 white page "The first" · **1.92–4.48 infographic (light grey panel)** · 4.48–5.88 presenter B/W, big italic "don't have" · 5.88–9.32 presenter colour · 9.32–11.76 full illustration "YOU" · 11.76–14.6 presenter · 14.6–18.08 guest / presenter (two soft cuts at 14.6 and 15.2, change 13–16) · 18.08–20.56 illustration "who can do TASKS" · 20.56–27.92 to-do list builds · 27.92–31.44 presenter · 31.44–35.72 four-people illustration and "₹20,000 to ₹30,000" · 35.72–48.5 guest / presenter. Black bars hold the title "Easiest way to make your first 1 lakh" the whole time (two white lines, 64–67 px, top 247–380 px).
About 14 cuts in 48.5 s = one every 3.5 s, slower than the 12 s Opus previews.

## (c) Measured
**1. The 0:03 infographic** (1.92–4.48 s, panel `#e2e2e2`–`#e5e5e5`, y ≈ 385–1500)
- **Icon circles pop in from dots** (2.40–2.72 s): each starts as a small dot and grows to a ~200 px circle in **0.2–0.3 s**, while dropping into place (top icon y +31 px in 0.12 s, `power1.out`). The order goes outward from the top centre: top 2.40, upper sides 2.48–2.56, outer sides 2.64–2.72 s, a **stagger of about 0.08 s**. Overshoot ≤ 1.4 % (no bounce).
- The central person circle and the caption "various clients" are already there at the cut (carried from before).
- **Thin curved arrows draw on** from the side icons to the person: faint at 3.12 s, complete by about 3.48–3.56 s, so **≈0.4 s draw-on**. Hairline grey strokes (~2–3 px), no heads visible at this size.
- **Floating words**: "Who" fades in at 2.98 s and **rises 46 px over 0.28 s (`sine.out`)**, its opacity ramping over **0.44 s** (`sine.inOut`). "pay" 3.24, "you" 3.32, "for" 3.40 s, so a **word stagger of 0.08–0.16 s**, each rising the same way. They sit at **different sizes and greys** (a small faded "you" next to a bigger "pay"); the settled phrase box is 434x56 px at y 495, ink `#474747`.
- A big ghost word "SKILL" fades in blurred at 3.72 s under the person (129 px tall, pale `#c2c5b8`, blurred), behind everything.
- The scene ends with a hard cut at 4.48 s.

**2. Size mix inside a phrase** (strip `dont_have_entry`)
- Small joining word "they": **≈48 px** cap+ascender. Then "don't have" lands on **one frame (4.92 s), no fade or rise**: bold italic sans, **94 px** high, 671 px wide. Ratio about **2:1**.
- Plain captions ("So, people", "who", "that"): **48–61 px** high, white `#fdfdfd`, centred at y ≈ 1406, **1–2 words**, swapped on a single frame (strip `plain_caption_entry`: "So, people" → "who" at 7.16 s, a pop with no fade).
- Big phrases: "AI in this." 79 px high; "TASKS" 103 px (white on photo). Colour stays white, so the variation is size and italic, not hue.

**3. Plain vs floating**: plain = single-frame swap captions (most of the video). Floating = only in the light infographic panels (words rise 46 px over 0.28 s and fade in over 0.44 s).

## (d) How to rebuild in HyperFrames/GSAP
- Circles: inline SVG circles with Lucide icons; `fromTo(circle,{scale:0.05,y:-30},{scale:1,y:0,duration:0.25,ease:'power2.out',stagger:{each:0.08,from:'center'}})`.
- Arrows: SVG `path` with `pathLength=1`, `stroke-dashoffset 1→0`, 0.4 s `power1.inOut`, starting 0.4 s after the last circle.
- Floating words: per word `fromTo({opacity:0,y:46},{opacity:1,y:0,duration:0.3,ease:'sine.out'})`, stagger 0.08–0.16 s; max 3 sizes per phrase (TYPE-03).
- Captions: `set` visibility on the spoken frame (pop); key word 2x the joining word.

## (e) Do not copy
The presenter, the guest, their illustrations (person, buildings, "YOU" figure, to-do list), the title text, the ₹ amounts and all wording. We draw our own SVG people and icons (Lucide).
