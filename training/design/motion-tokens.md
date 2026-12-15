> Our own measurement, not OpenMotion: the Shorts Studio editor measured 15 reference clips frame by frame on
> 2026-11-28/29 (`shorts-studio/openmotion_poc/ref_analysis/`, one `MOTION.md` per reference). Copied unchanged
> as a timing reference for free-hand scenes (ADR-0015); the guidance in this folder decides how to use it.

# Reference motion study — summary (OpenMotion test round 2, analysis only)

15 references studied, one `MOTION.md` each in this folder. Method: OpenMotion's reference-reading method; pinned
`hyperframes measure` CLI 0.9.7 (`probe`, `cuts`, `events --map`, `frames --every` for one overview, `frames --range`
for **consecutive native frames** around each liked moment, `curve`, `face`, `look`, `ink`), plus two small local tools in
`_tools/`: `tink.py` (text box, line height and colour by threshold, scaled to 1080 wide; used where `measure ink` picked up
busy backgrounds) and `camscale.py` (camera scale per frame from ORB + RANSAC similarity; used where `measure face`
jittered ±10 %). Spoken-word times for cobalt_cards and monitor_course are the existing `study_spoken_words.json`
(not re-transcribed). Nothing was uploaded; no generation; no project, edit or export.
Sizes are at 1080x1920 (the 540x960 previews scaled x2). "Inferred" = read from frames or reasoning, not from a measured curve.

## Patterns that repeat across references
1. **Everything lands on the spoken word.** Word pops lag the speech by **+0.05 s** on average (−0.02…+0.10 s; cobalt_cards,
   monitor_course); scene cuts land **−0.24…+0.16 s** from their keyword (monitor_course); cards, labels, icon tiles and
   zoom steps land on the word or label they show (bookshelf_glass, glass_timeline, story_arc, ishan 2).
2. **Cuts are hard (one frame); smoothness comes from continuity**, not dissolves: an element carried across the cut
   (founder_archive title), the same layout with new content (founder chat swap, restaurant card swaps, bluewall background
   swaps behind a fixed presenter), a cut to an empty ground and then a quick build (blurred_serif), a short blur on the
   incoming shot (monitor_course, cobalt_cards). Only wood_serif dissolves (0.17 s, B-roll behind the cut-out).
3. **Entrances are short and blur-based**: 0.07–0.20 s, opacity + blur, almost never a slide or bounce. Overshoot appears
   only on emphasis (the number chip, about 15 %; the orange pop word).
4. **Builds in steps**: one element every 0.13–0.27 s when nothing is spoken (collage, step build, icon circles); on the
   spoken word when there is speech.
5. **Background blurs when a card or label is on top** (bluewall_growth 0.07 s, restaurant_doc, blurred_serif lower area).
6. **The camera is never still**: push on the first shot, pull back after a cut, slow push across a long shot
   (wood_serif); zoom steps snapped onto new labels (ishan 2); a small push on the key point of a chart (story_arc).
7. **One accent colour per video**, on a dark or a light neutral ground; the type stays white or near-black.
8. **Size contrast inside a phrase**: key words 2–2.5x the joining words (ishan 1 and 2, monitor_course), italic serif for the accent.
9. **Pace**: Opus previews have a median shot of 0.6–1.2 s when cut-driven, 1.5–6 s when build-driven (blurred_serif,
   bookshelf_glass, story_arc); the Ishan videos have a median of 2.6–3.0 s. A new beat every 1–3 s.

## Proposed motion tokens
| Token | Value | Source (measured unless marked) |
|---|---|---|
| `word.pop` | `set` on the frame, **+0.05 s** after the spoken start (window −0.02…+0.10); no fade, blur or slide | cobalt_cards (5 words), monitor_course (3 words), ishan 1 captions, bluewall big words |
| `word.blurIn` (optional look) | opacity 0→1 + blur 10→0 px in **0.10 s**, no y move | blurred_serif ("16-year-old", "Joined", "Ultimate") |
| `word.float` (infographic panels) | rise **46 px** in **0.28 s `sine.out`**, opacity over **0.44 s**; word stagger **0.08–0.16 s** | ishan 1 (curve on "Who") |
| `word.accentPop` | rises from behind the line above, **≈0.2 s**, `back.out(1.7)` (ease inferred), accent colour | orange_accent ("free") |
| `phrase.sizeRatio` | key word **2.0–2.5x** the caption; max 3 sizes, 1 accent (his rule) | ishan 1 (48 → 94 px), ishan 2 (47 → 117–137 px) |
| `card.enter` | opacity + blur 10–12 px → 0 in **0.13 s** (range 0.07–0.20), settle ≤ 6 px, no overshoot | bookshelf 0.13 / 0.10, bluewall 0.07–0.10, ringlight 0.17–0.20, blurred_serif 0.20 |
| `card.growFromIcon` | scaleX 0.3→1 from the left (avatar edge) + blur, **0.13–0.17 s** | bookshelf_glass profile cards |
| `card.exitAll` | all together, blur + fade **0.07–0.10 s**, no stagger | bookshelf_glass, bluewall tag |
| `bg.blurBehindCard` | background blur 0 → strong in **0.07 s** as the card arrives | bluewall_growth |
| `list.stagger` (no speech) | **0.13–0.20 s** between items | blurred_serif collage, orange step build 0.20–0.27 |
| `list.stagger` (with speech) | on each spoken item (observed gaps 0.17–0.40 s) | bookshelf names, glass_timeline icon pair, story_arc labels |
| `icon.circlePop` | dot → circle **0.2–0.3 s**, drop ≈ 30 px, stagger **0.08 s** outward | ishan 1 (0:03 infographic) |
| `icon.tile` | tile scale 0.1→1 + label blur-in, **0.13–0.17 s** in total; accent tile marks the important one | glass_timeline |
| `chip.number` | photo first; number fades in 0.13 s, then grows ≈2.1x while the chip slides ≈46 px, **0.33–0.55 s**, overshoot ≈15 % (low confidence), glow swell 0.1 s up / 0.1 s down | blurred_serif |
| `number.countUp` | **0.77 s `power2.out`**, bar fills on the same tween | bookshelf_glass (10 samples fit `power2.out`) |
| `number.digitRoll` | ≈**1.0 s**, digits settle left → right ≈0.1 s apart, motion blur while rolling | orange_accent |
| `number.swap` | one-frame swap; the underline redraws in 0.15 s | founder_archive |
| `underline.marker` | 2 passes: thin **0.27 s**, thick **0.17 s**, left → right, accent yellow | founder_archive |
| `arrow.draw` | **≈1,000 px/s** (0.1–0.33 s per arrow), start stagger **0.13 s**, head on the last 1–2 frames; first arrow 0.1 s before the number changes | founder_archive; thin infographic arrows ≈0.4 s (ishan 1) |
| `outline.row` | one stroke round the row, **0.45–0.5 s**, constant speed (≈4,000 px/s), starts top-right, clockwise, soft glow | ringlight_red |
| `chart.curve` | axis 0.25 s; curve **0.85 s** linear with a glowing head; points pop as the head passes; label grows from its dot **0.17 s** | story_arc |
| `scene.cut` | one-frame cut **on the keyword** (−0.05 s); keep one element, the layout or the ground constant across it | founder_archive, monitor_course, bluewall_growth |
| `scene.emptyThenBuild` | hard cut to an empty ground, hold **0.13 s**, then the card in 0.2 s | blurred_serif |
| `scene.inBlur` | incoming shot blur → sharp in **0.08–0.16 s** (with ≈+6 % scale) | monitor_course 0.08, cobalt_cards 0.16 |
| `scene.whip` | new B-roll with heavy motion blur for **0.07 s** (2 frames) | bluewall_growth |
| `scene.dissolveBehind` | B-roll behind the cut-out cross-dissolves in **0.17 s** while presenter scales −21 % and moves down over 0.75 s | wood_serif |
| `scene.zoomOutReveal` | 1.87x → 1.0x over **0.84 s**, `expo.out`, cut while still moving | monitor_course |
| `camera.doubleZoom` | step 1 **0.12 s**, hold **0.8 s**, step 2 **0.20 s**; for us 1.0 → 1.08 → 1.18 (cap 1.2x); each step on a new label/key word; zoom-out = the reverse | ishan 2 (−7.2 % / −13.5 % at 12.16 and 13.08 s; zoom-ins at 1.1 s and ≈52–55 s) |
| `camera.facePush` | face locked at frame x 0.50, y 0.27–0.30; push **1.8 s** `power2.out`–`power3.out` on the first shot (scaled to ≤1.18x); pull back 1 s after a cut; slow linear push on long shots | wood_serif (measured 2.2x / −20 % / 1.27x; ours capped) |
| `camera.chartPush` | +9 % in **0.26 s**, hold, −11 % in 0.26 s | story_arc |
| `layout.cutout` | the presenter's face at x 0.50–0.54, **y 0.61–0.64**, face width 0.27–0.33 of the frame; B-roll and cards fill the top 55 % | bluewall_growth |
| `layout.split` | speaker box top y ≈ 1340–1400, side margin ≈ 68 px, rounded; caption line between (≈ y 1200) | story_arc |

**Inferred, not measured**: the GSAP eases named for one-frame pops (none needed), the `back.out` on the accent pop, the
`power2.out` on the double-zoom steps (the steps are 3–5 frames, too short to fit), the arrow-head timing, the "moment."
size ratio in cobalt_cards, label times after 8.3 s in story_arc (from the overview), the second count-up in bookshelf_glass.

## Colours measured
- Accents: blue `#3f6593` (blurred_serif, anti-aliased; solid is deeper), marker yellow `#f8f835` (founder), yellow `#fdd101`/`#fdd303` (ishan 2),
  orange `#fba771`/`#e27d52` (orange_accent), red `#d80c12` (ringlight outline), blue `#057cf2`/`#007dfd` (bookshelf count and bar),
  saturated blue ground `#213cf1` (monitor_course), red curve `#a00308`–`#d0101a` (story_arc).
- Light grounds: `#efede8`–`#f3f1ed` (blurred_serif), `#eaeaea`–`#efefef` (cobalt), `#fcf9fd` (founder), `#e0dfde` grid (story_arc), `#e2e2e2` (ishan 1 panel).

## Conflicts with our confirmed rules (for the next build)
- **Zoom**: references push up to 2.2x (wood_serif) and ±13–30 % steps (ishan 2); our cap is **1.2x** → keep the shape and timing, scale the amount.
- **Small type**: Opus words and labels are 26–60 px at 1080 (cobalt words ≈34 px, glass labels ≈26 px cap); our minimums are captions 54, headlines 72, chips 34 px → scale units up.
- **Word entrance**: blurred_serif blurs in; his confirmed rule is **pop** (TYPE-02). The blur-in token is listed only as an option.
- **Real brands/people** appear in almost every reference; every MOTION.md lists what not to copy.

## What I could not measure
- **Fonts**: not identified (no font tool); only sizes and styles are recorded.
- **Audio**: no listening; music, SFX timing and the voice/music balance not measured (music is out of scope for now).
- `measure curve` is **low confidence on busy backgrounds** (blurred_serif chip rmse 0.18; ishan 1 icon width mixed with neighbours). Durations there come from frame counting.
- `measure face` was too noisy for zoom (±10 %); camera numbers come from `camscale.py`. Its absolute times in the 58 s full-video run can be off by up to 0.15 s (the windowed run matched the CLI frame indexes exactly).
- The four Ishan 1 arrow draw-ons and the 0:03 build were judged from **every 2nd frame** (25 fps → 0.08 s resolution); the bookshelf count-up also every 2nd frame (0.067 s).
- story_arc speaker box: bottom margin and exact width not measured (his hand crosses the edge).
- The letter morph (monitor_course) and the lens-warp shader were described, not measured.
- fast_paper and restaurant_doc: rhythm only, as asked (no strips).
