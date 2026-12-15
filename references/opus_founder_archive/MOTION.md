> Frame-by-frame study of this reference by the Shorts Studio editor on 2026-11-28/29, with OpenMotion's
> reference-reading method and the pinned `hyperframes measure` CLI 0.9.7 (`training/design/motion-tokens.md`).
> Section (a) is the English note from `references/catalog.yaml`; (b)-(e) are unchanged. Evidence files
> (strips, curves, cuts) named below stay outside git in the editor's `ref_analysis/<id>/` folder.

# opus_founder_archive — motion study (Ref 10)

Source: `shorts-references/opus_founder_archive/founder_archive.mp4`, 540x960, 30 fps, 12.0 s. Sizes scaled x2 to 1080x1920.
Evidence: `strips/arrows_draw/` (4.40–5.17 s), `strips/underline_cards_in/` (3.17–3.83 s), `strips/title_carry_cut/`
(0.93–1.47 s), `strips/chat_swap/` (6.30–6.57 s): all consecutive frames; `strips/three_broll/` (every 3rd frame,
1.70–3.27 s); `cuts.json`.

## (a) What we like
Very nice video.
Take its infographic style, and learn the arrow animations around 4-5 s.
Learn how it places several B-roll clips at once: it shows three together and it does not look awkward.
Scene changes use very good transitions.

## (b) Scenes (12 cuts)
0–1.10 presenter + title "I built the $50M" · 1.10 white channel page (title carried) · 1.37 punch-in on the page ·
1.77–3.20 three stacked B-roll panels · 3.20–5.60 number infographic (14,000,000 → 8,000,000,000) · 5.60 dark chat ·
6.43 light chat, same layout · 7.23 award photo cut-out · 7.93 presenter with small yellow captions · 9.33, 11.43 presenter angle changes.
**12 cuts in 12 s; average shot 1.0 s.**

## (c) Measured
**1. Infographic: number, marker underline, arrows** (white ground `#fcf9fd`)
- Hard cut at 3.20 s: the number "14,000,000" and the four small cards are already in place on the first frame (no entrance).
- **Marker underline draws left to right in two passes**: a thin stroke 3.23→3.50 s (**0.27 s**), then a thicker highlighter stroke 3.53→3.70 s (**0.17 s**). Yellow **`#f8f835`**, band about 60 px tall at 1080, under the number.
- Label "subscribers" **pops on one frame** at 3.77 s (small serif, about 30 px, top right of the number).
- 4.57 s: the number **swaps on one frame** to "8,000,000,000" (no count); the underline redraws under the wider number 4.60→4.75 s (0.15 s).
- **Arrows** (hand-drawn, black, about 3–4 px at 1080, curved, with open heads): top-left starts 4.47 s (just *before* the number swap) and draws down to 4.80 s (**0.33 s**); bottom-right 4.60→4.90 s (0.30 s); top-right 4.73→4.80 s (0.07–0.1 s, short); bottom-left 4.77→4.93 s (0.17 s). The **start stagger is about 0.13 s**, the draw time is proportional to the arrow length (about 1,000 px/s at 1080), and the head appears on the last 1–2 frames.
- Label "views" pops at 5.00 s. Everything then holds until the cut at 5.60 s.
- Sizes: the number is a bold serif, cap height **≈62 px**, width 718 px ("14,000,000") and 806 px (8 billion), centred at y ≈ 990. The cards are about 300x100 px, white with a hairline border and soft shadow, staggered left/right at y ≈ 500, 680, 1180, 1300.

**2. Three B-roll panels at once** (strip `three_broll`)
- Panel 1 (top third, dark crowd shot, words "that forever") appears on **one frame at 1.77 s**; panel 2 (middle third, light top-down shot, "changed") at **2.30 s**; panel 3 (bottom third, dark stage shot) at **2.67 s**. **Stagger 0.53 s then 0.37 s**; no slide, no fade.
- Each panel = full width x **one third of the height (640 px at 1080)**, straight edges, no gaps; dark / light / dark. One short phrase (white serif, about 40 px) per panel, centred. Unfilled thirds are black until their panel lands.

**3. Scene changes** (cuts at 1.10, 1.37, 6.43 s)
- **Carry across the cut** (1.10 s): the title stays at the same place and size and only changes colour (white on the photo → black on the white page) on the cut frame.
- **Punch-in cut** (1.37 s): the same page jumps about 1.3x bigger and shifts left on one frame (a hard zoom cut, not an animated zoom).
- **Same-layout swap** (6.43 s): a dark chat screen is replaced by a light one with an identical layout on one frame, so it reads as one screen changing.
- No dissolves anywhere: every change is a one-frame cut, made smooth by keeping something constant.

## (d) How to rebuild in HyperFrames/GSAP
- Underline: SVG path with a marker texture, `pathLength=1`, `dashoffset 1→0` 0.27 s `power1.inOut`, then a second thicker path 0.17 s.
- Arrows: 4 SVG paths, `dashoffset 1→0` with duration = length/1000 px per s, `stagger 0.13`, head path `opacity 0→1` on the last 0.05 s. Start the first arrow 0.1 s before the number swaps.
- Panels: 3 `<video>` clips at `top:0/640/1280, height:640`, each a hard `set` on its spoken word.
- Carry cut: the title element lives on a layer above both scenes; at the cut only its `color` changes.

## (e) Do not copy
Real channels, logos and numbers (Jubilee, Nectar, Twobilee, YouTube, MrBeast, Netflix), the presenter, the award photo, the wording. Our cards and numbers are our own and sourced.
