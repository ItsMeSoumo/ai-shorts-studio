---
id: kinetic-story
name: Kinetic story
status: approved
best_for: the default look; a question, a feeling or a short story that ends on one payoff line; most talking-head clips
avoid_for: clips that are mostly numbers or a step-by-step how-to (use calm-teacher or explainer)
reference: references/run2_clip01/
effects: [generic, ghost-words, keyword-colour, mood-shift, icon-metaphor, prop-card, story-arc-chart, paper-note, detail-chips, eyebrow-headline, list-tracker, payoff-image, card-swap]
last_reviewed: 2026-11-26
---
# Style: Kinetic story (the default look)

## Reference
`references/run2_clip01/BREAKDOWN.md`. That's bake-off run_2 of clip_01 (picked as the best edit) and
its improved rebuilds `jobs/clip01-short-v1/out/short_v4.mp4` and `short_v4b.mp4`, with the beat map, techniques
and why they work. The first study was a Grok edit of the same clip (`references/grok_clip01/`, motion only, never
its images). Two OpusClip AI Producer presets supply two techniques (`story-arc-chart`, `paper-note`). They are
for study only: never copy their footage, art, wording or logos.

## The look in one line
Full 9:16 frame, presenter as a keyed cutout at the bottom, big heavy-sans lines above his head that fill word by
word. Real B-roll is in cards or full frame. The background mood follows the emotion, and every graphic acts out
the spoken words on the word.

## Beat pattern
1. **Hook (0–1.5 s):** full-frame opening B-roll with presenter in a `BUBBLE` and `ghost-words` on screen from frame 0.
2. **Story setup (SHARE):** opening B-roll shrinks into a `broll-card` above his head; `detail-chips` and `eyebrow-headline` + icons land on his nouns.
3. **Pressure mood (FULL):** `mood-shift` to deep red/maroon, `icon-metaphor` (heartbeat / countdown ring), and optionally a `paper-note` for a physical command.
4. **Headline / chart (SHARE):** mood shifts back to calm navy; `eyebrow-headline` ("BEFORE YOU ANSWER,") then `story-arc-chart` or `prop-card` for the claim he challenges.
5. **Personal question (FULL):** `ghost-words` with the 1–2 payoff words in gold Playfair Display bold italic.
6. **List / reasons (SHARE → BUBBLE):** `list-tracker` (1-2-3-4) with one literal visual per item (`paper-note` / SVG icons or `broll-card`), growing to `broll-full` + `BUBBLE` on the big-picture item.
7. **Payoff + end card (SHARE → OFF):** `payoff-image` summing up the contrast, then presenter `OFF` and the opening B-roll returns under the `end-card` with the gold serif punch held ≥ 1.5 s after the last word.

## Our rules for this style
| Element | Rule |
|---|---|
| Frame | Full 9:16, **no letterbox, no title bar**. Navy radial gradient as the calm base. Logo band y 205–300 stays empty |
| presenter | Keyed cutout (ratio keyer, `05_mistakes_log`), **bottom-anchored**: chin at y ~1350–1390, so captions sit just below it at y 1440. Fade the bottom edge of his shirt cleanly into the dark navy bottom vignette behind the caption area (y ≥ 1400) so no pale lilac band or hard seam shows below the shirt. States (generic `layout-move`): **SHARE** 1.0x (default, graphics above his head), **FULL** 1.16x with a slow push to ≤ 1.19x (pressure or reflective lines; FULL always carries a line above his head), **BUBBLE** (a 330 px circle with a peach ring, over full-frame B-roll), **OFF** (fade in place, for the end card). Moves 0.5–0.55 s `power2.inOut`, ≥ 3 s apart, starting ~0.15 s before the word |
| Jump cuts | Hide every source cut: put a layout move on it, or a `punch-in` on the cutout (from SHARE 8 % closer, from FULL 8 % wider). Layout × punch never above 1.2x. Not two punch-ins within ~3 s |
| Background | `mood-shift`: navy → deep red/maroon (`#5A1B1F` → `#1A0A10`) on the pressure word ("uncomfortable"), back to navy on the turn ("Before you answer"). 0.5 s cross-fade on the word. At most 2 mood changes per short |
| Typography | **One sans + one serif.** Headlines, eyebrows, chips, labels and captions: **Inter** (headlines 900, opsz 32, tight −0.025em; eyebrows 800 caps +0.2em in peach). **Punch words:** the 1–2 payoff words of the short ("actually need", "same decision") are **Playfair Display bold italic in gold** `#F0CC6C`, 1.16x the line size, inside the headline. Other key words take `keyword-colour` in Inter: peach = reflective or positive, coral = pressure or risk. One coloured word per line |
| Headlines | `ghost-words`: the whole line is on screen dim (26 %) and each word fills on its spoken word (−0.08 s). Sizes 66–92 px, 1–3 lines, top zone y 300–900. The hook line is on screen from frame 0 |
| Captions | Identity glass pill, gold karaoke word, ≥ 54 px, y 1440. Hidden while a headline says the same words, so the two never double up. **No backdrop blur on the pill** (see mistakes log) |
| B-roll | Licensed only (`06_compliance`); record provider, id, author and licence in `work/broll/LICENCES.md`. **Full frame** for the hook (with presenter in BUBBLE), one big-picture line (e.g. "investment" → skyline) and under the end card. **Card** (rounded, 840x470 or 676x380, top zone) for concrete details while presenter talks (estate aerial for "find a property"; train for "closer to work"). A card can grow into full frame for the next idea (`card-swap` or clip-path morph), and the first shot can return under the end card. Slow push 4–6 % on every clip. Never a single identifiable home; no faces; no logos |
| Infographics | Self-made SVG/HTML only. One idea each, landing on the spoken noun: `eyebrow-headline` ("THE AGENT SAYS") + icons popping one per word; `icon-metaphor` (heartbeat for discomfort, countdown ring for urgency); `story-arc-chart` for anything that rises, falls or has steps; `prop-card` for a thing he names (headline card); `paper-note` for a short spoken command or phrase that should feel physical; `list-tracker` 1-2-3-4 for spoken lists, with a small live illustration per item; `payoff-image` (two people, one house, a "Same address" pin) before the end card |
| Motion | Enter `power3.out` 0.35–0.4 s with a slide up; exit `power2.in` 0.25 s; icons `back.out`; lines that draw use pathLength 1 + dash offset and **start at opacity 0** (a round cap shows a dot otherwise). Transform and opacity only, never `left`/`top`/`width` tweens (they snap; the gate fails them) |
| Timing | Every graphic is keyed to word times from the **final cut's** words.json. Big text uses **confirmed words only**: listen-list words stay in captions |
| SFX | `sfx-soft` from `assets/sfx/` with `LICENCES.md` copied alongside: `pop` (`pop_a/b/c`) on cards/icons/key lines landing, `tick` (`tick_a`) on chips, labels and tracker steps, soft `whoosh` (`whoosh_a/b`) on layout moves (peak ≥ 0.16 s before the next word). Rotate files (never the same twice in a row), keep ≥ 0.12 s between cues, and duck 6 dB under speech so voice stays −14 LUFS. No music without a licence |
| Ending | Payoff image → presenter OFF → end card over the opening B-roll: the two key lines, the last words as the gold serif punch, held ≥ 2 s after the last word |

## Options and how to choose
| Effect | Choose it when | Avoid it when |
|---|---|---|
| `ghost-words` | Default headline treatment over calm/pressure moods or frame-0 hook | A short 1–2 word label or chip fits better |
| `keyword-colour` | One spoken word carries the emotion (peach = reflective/positive, coral = pressure/risk) | More than one coloured word per line, or a word already set in gold Playfair italic |
| `mood-shift` | A distinct emotional pivot (urgency/risk → red/maroon, then back to calm navy) | More than 2 mood shifts in one short, or mild informational lines |
| `eyebrow-headline` | Framing a shift ("BEFORE YOU ANSWER,", "JUST FOR A MOMENT") or speaker ("THE AGENT SAYS") | The headline already explains the context |
| `detail-chips` | 1–3 word spoken details over a B-roll card or house ("This weekend", "You like it ♥") | Long clauses or disputed transcript words |
| `story-arc-chart` (glowing line chart in the top zone; points and labels pop on the words; OpusClip study) | He describes something going up/down, a before/after, or a sequence of steps ("prices rising or falling") | There is no direction or order in the words; real numbers would be implied without a source |
| `paper-note` (taped paper note; big Inter 900 caps type on as he says them, or holds one literal visual; OpusClip study) | A short imperative or pressure phrase ("MOVE NOW / MISS OUT"); one literal object per idea for a list | More than ~2 per short; calm reflective lines (use `ghost-words`); anything loud: navy/gold/peach only, no red flashes |
| `prop-card` | He names a physical thing (a headline, a contract) that changes state | The idea is abstract or `story-arc-chart` already covers it |
| `icon-metaphor` | A feeling needs a picture (discomfort, urgency) | Twice for the same feeling |
| `list-tracker` | 3–5 spoken items with a repeated opener ("Maybe…") | Items are not parallel |
| `card-swap` | Swapping B-roll or morphing a B-roll card directly into full frame for the next idea | Unrelated clips with no narrative link |
| `payoff-image` | One clear visual contrast sums up the takeaway right before the end card | Two separate scenes are needed |
| B-roll card vs full | Card for a detail while he talks; full frame for the hook, one big-picture line, the end card | A card under a headline that already says the same thing |
| BUBBLE | Full-frame B-roll lasts > 1.5 s and his voice continues | Under 1.5 s (just cut) |

## Do not
- Use a letterbox frame or a title bar in this style (that is `explainer`).
- Change the mood more than twice, or move presenter more than once per ~3 s.
- Put a listen-list word in big text.
- Use `backdrop-filter` on many elements (captions per group): it can render black frames.
- Reuse any reference's images, footage, wording or exact layouts.

## Change log
- 2026-11-25: created from the Grok clip_01 reference. First test: bake-off B clip_01 run_2.
- 2026-11-25: effects whitelist added; the pattern list moved here from craft rules 9c.
- 2026-11-26: made the **default look**. Rules rewritten from run_2 + its rebuild
  `clip01-short-v1` v4: v1/v2 typography (Inter 900 + gold Playfair italic punch words), punch-ins on cuts,
  B-roll card/full/bubble rules, two new effects from the OpusClip study (`story-arc-chart`, `paper-note`).
  Reference moved to `references/run2_clip01/`.
