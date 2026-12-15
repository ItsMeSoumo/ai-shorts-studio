# Reference: bake-off run_2 of clip_01, and its rebuilds v4/v4b (style `kinetic-story`, the default look)

**What:** the presenter's 48.5 s green-screen clip ("Can I ask you something? … you're not making the same decision"),
edited by the Shorts Studio editor on 2026-11-25 (bake-off B, run_2: Python/Pillow renderer). It was rebuilt and improved
on 2026-11-26 as `jobs/clip01-short-v1/out/short_v4.mp4` (`build_v4.py`) and completed as `out/short_v4b.mp4`
(`build_v4b.py`, adding ported `run_2` SFX and fixing the pale lilac falloff band below the shirt) with HyperFrames
through the gate.
**Why it's the reference:** Run_2 was judged the best-edited Short overall (B-roll choice, infographic
animation, everything), but preferred the v1/v2 typography. v4/v4b combine the two plus two study techniques from
OpusClip presets (techniques only — zero footage, art, wording or logos copied).
**Files here:**
- `run2_contact_sheet_1fps.png`: run_2 at 1 fps, with UI zones shaded.
- `v4_contact_sheet.jpg`: 12 frames of v4.
Full logs:
- run_2: `EDIT_LOG.md` and `VERIFY.md` in `shorts-references/run2_clip01/source_notes/` (copied there on 2026-11-28; the old
  `shorts-studio/bakeoff/` was deleted).
- v4 / v4b: `jobs/clip01-short-v1/out/NOTES.md` and `qa/qa_report.txt`.

## Beat map (v4 output seconds; 45.2 s; source cuts at 10.97 / 12.80 / 18.70 / 22.63 / 26.13 / 34.83 / 37.93 s)
| Time | Words | Picture | Effect ids | Why it works |
|---|---|---|---|---|
| 0.0–1.2 | "Can I ask you something?" | Full-frame suburb aerial, presenter in a round BUBBLE, ghost-word hook (on screen from frame 0, fills per word) | `broll-full`, `layout-move` BUBBLE, `ghost-words` | Frame 0 is already the topic (homes) plus a face plus a question. Nothing to wait for |
| 1.2–7.6 | "Suppose you find a property this weekend, you like it. The agent says there are other buyers interested…" | The aerial shrinks into a card above his head (SHARE). Chips "This weekend" and "You like it ♥", then "THE AGENT SAYS" with 3 buyer icons popping on other / buyers / interested | `broll-card`, `detail-chips`, `eyebrow-headline` | The story is acted out as he tells it. The unconfirmed quote ("other buyers") becomes icons, not text |
| 7.9–12.8 | "…that uncomfortable feeling that it don't move now. You'll miss out. What do you do?" | Mood → red/maroon, FULL framing with a slow push; heartbeat line + "That *uncomfortable* feeling"; countdown ring + a paper note with "MOVE NOW / MISS OUT" typing on; "What do / you *do?*" | `mood-shift`, `layout-move` FULL, `slow-push`, `icon-metaphor`, `paper-note`, `ghost-words`, `keyword-colour`, `punch-in` | Colour and closeness carry the pressure; the note makes the agent's urgency physical |
| 12.8–18.7 | "Before you answer, I want you to forget the headline about whether property prices are rising or falling." | Navy returns (SHARE) with the eyebrow "BEFORE YOU ANSWER,"; "*Forget* the headline" + a story-arc chart: "Property prices" on property, the line rises on "rising", falls on "falling", with labels | `mood-shift` back, `eyebrow-headline`, `story-arc-chart` | The turn of the argument gets a calm reset; the chart shows "rising or falling" without any number |
| 18.7–25.3 | "Just for a moment, ask yourself a much more personal question. What do you actually need this property to do for you?" | FULL again: "JUST FOR A MOMENT", ghost lines with *personal* in peach; "What do you ***actually*** / ***need*** this property" (gold Playfair italic punch) | `eyebrow-headline`, `ghost-words`, `keyword-colour`, `punch-in` | The key question is the only place (besides the end) where the serif appears, so it reads as THE line |
| 25.3–37.9 | the four "Maybe…" reasons | 1-2-3-4 tracker; per reason a ghost title + a live illustration: a box hops between 3 rentals (paper card); a house + a child who grows (paper card); the Sydney train in a card; the card grows into the full-frame skyline with presenter in the BUBBLE | `list-tracker`, `paper-note`, `broll-card`, `card-swap`, `broll-full`, `layout-move` | Each need is literal and different; the tracker shows progress so the list never feels long |
| 37.9–41.4 | "You might be considering the same address as somebody else," | "You" icon, a house with a "Same address" pin, "Somebody else", joined by dotted paths | `payoff-image` | One image for the whole message before he says the payoff |
| 41.4–45.2 | "but you're not making the same decision." | presenter OFF; the opening aerial returns under the end card "Same address. / Not making the / ***same decision.***" | `layout-move` OFF, `broll-full`, `end-card` | The last shot answers the first; the payoff words are the gold serif punch, held 1.5 s after the last word |

## Techniques and why they work
1. **The speaker makes room instead of cutting away** (FULL / SHARE / BUBBLE / OFF). The face stays on screen the whole time, and every move has a reason (pressure → closer; B-roll → bubble).
2. **The background follows the emotion** (navy → red/maroon → navy). The viewer feels the pressure before reading it.
3. **Ghost words + one coloured word.** The full line is readable at once, but the eye still follows his voice.
4. **One sans + one serif with a job.** Inter heavy for everything; gold Playfair italic only for the payoff words ("actually need", "same decision"). Rare = important.
5. **Literal, word-synced infographics** (agent + buyer icons, heartbeat, countdown, chart, tracker, paper notes). Each lands on its noun, so the picture and the word arrive together.
6. **Real, licensed B-roll with a job:** the aerial (hook and end card), the train (commute), the skyline (investment). Cards while he talks; full frame only for the hook, one big-picture line and the end card.
7. **Closed loop:** the first shot returns under the end card.
8. **Confirmed words only in big text:** disputed transcript words ("other buyers", "it don't", "You'll") stay in captions.
9. **Cuts are hidden:** by layout moves where possible, otherwise by an 8 % `punch-in` on the cutout (never above 1.2x).
10. **From the OpusClip study** (two AI Producer presets, study only):
    - **Story Arc Charts:** a glowing line plus labels, on the words.
    - **Fast Paper Collage:** taped paper notes, typed caps and literal visuals, toned down to navy/gold/peach.

## What v4 fixed over run_2 (its VERIFY.md limits)
- Word timings come from the final cut, and every graphic is keyed to them.
- The cleaner ratio keyer (no green fringe on glasses or shirt).
- v1/v2 typography instead of Fraunces/Nunito.
- Punch-ins on the jump cuts that no move hides.
- The story-arc chart for the prices moment.

**Still open:**
- No SFX in v4 (run_2 had about 37 self-made ones).
- The synthetic body under the shirt is a soft falloff, still visible at full size.
- The BUBBLE crossfades instead of morphing out of the body.

## Do not copy
- Any OpusClip, Grok or creator footage, art, wording or logos.
- Run_2's exact pixel layout as a template for a different clip: build the beats from the new clip's words.
