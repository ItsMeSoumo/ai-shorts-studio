---
id: draft-study-mkt1
name: Split B-roll explainer (marketing draft)
status: draft
best_for: clips where presenter lists concrete situations, people or places (buyers, agents, a move, a child's room, a commute) that stock B-roll can show literally; 30–60 s question-led explainers
avoid_for: clips that are mostly abstract reasoning with no showable nouns; clips with sums or numbers that need a drawn graphic (use explainer)
reference: jobs/study-mkt1
effects: [open]   # ADR-0015: every scene designed freely in work/open/
---
# Style draft: Split B-roll explainer (from marketing's reference, study-mkt1)

Measured from `jobs/study-mkt1/out/BREAKDOWN.md` (sources: `study/measurements.json` = M, `study/shares.json` = S,
`text`/`camera` runs = T/C). Rules marked **(from the notes, not the reference)** follow marketing's notes in
`brief.md` where they disagree with what the reference measures. Open decisions are listed in `RESULT.json`
`conflicts`; until a person decides them, this draft is not for production.

## 1. Story
- Keep the explainer's story-first discipline: one sentence for the change the viewer goes through, then each passage
  with the one visual that moves it (`training/styles/explainer.md` §1).
- **Show every concrete noun.** When presenter names a person, place, object or situation, the B-roll pane shows that
  thing, landing on the spoken word (reference: every B-roll shot is the noun just spoken, BREAKDOWN timeline).
- **presenter carries the questions.** He is seen most clearly on lines that ask the viewer something; examples and
  claims are shown, not told (reference: speaker shots 0, 6, 9, 11, 18 are all questions or turns).
- **A list becomes a structure.** When he lists options (3–5), add a chapter progress bar at the top of the frame with
  one short label per option, advancing on each option (reference shots 12–15, 24.067–36.467 s, M). Labels are his
  words only.

## 2. Look
| Element | Rule |
|---|---|
| Ground (only where no B-roll fills the frame) | **Open decision.** The reference uses a dark navy/purple radial glow (`#0c1c59` behind the headline, T; `#101030`/`#101050`, M). Our approved explainer uses the light warm `#F2F1EA` and removed the navy ground on 2026-11-29. Until decided: keep `#F2F1EA` |
| Text | White `#F5F4F7` on B-roll (T), with a soft dark scrim behind text so it reads on any clip; dark `#1C1C1E` on the light ground |
| Accent pill | Key word in a filled rounded pill: blue `#2E79FE` default (T); orange `#FF9E09` on pressure or warning words (T). At most 2 pills per phrase, one accent colour per phrase |
| Type | Inter (bold for headline and pill words) from `assets/fonts/` |
| B-roll grade | Natural; desaturate a clip only when the line is about pressure or time (reference shot 5, M saturation 10.5–14.3 at t 9–10) |

## 3. Captions
**Keep our current captions exactly as they are (from the notes, not the reference):** the explainer's editorial
kinetic type (`training/styles/explainer.md` §3): small grey lead-in + big key word, each word landing on the frame
it is spoken, at least 54 px, no caption band. Do **not** add the reference's bottom karaoke band.

Taken from the reference, because it fits our captions:
- Word entrance: each word rises about 3.5 % of the frame height and sharpens from blur/grey in about 4 frames
  (0.13 s), the next word landing as the previous settles (T, shot 6, 11.167–11.567 s).
- The key word may sit in the accent pill (§2) instead of Playfair italic, **only if** the reviewer accepts that
  change to "our current captions"; otherwise keep Playfair italic navy. (Open decision, see `RESULT.json`.)
- Sizes mapped to 9:16 by the short side (landscape 607.5 units high → our 1080 px wide, factor 1.778):
  headline over presenter ink ~89 px (50, T); headline over B-roll ink ~124 px (70, T); pill ~149 px tall (84, T);
  closing line ink ~80 px (45, T). The reference's kicker maps to 39 px (22, T): too small, use our 54 px minimum.
- Text stays inside the safe zone: y 288–1248, x 120–888 (right edge 780 below y 840), `RUNBOOK_OPEN.md` §1.

## 4. Layouts (target shares of the runtime)
| Layout | Target | Rules |
|---|---|---|
| **split** | **65–75 % (from the notes, not the reference; the reference has 0 %, S)** | B-roll (or a drawn visual) in the **upper pane, 1080 x 1152** (y 0–1152); presenter keyed or cropped in the **lower pane, 1080 x 768**, head and shoulders, face below y 1248 so the text band (y 288–1248) never covers it. the presenter's pane is the smaller one, so he is shown less (notes). A 1920x1080 clip covers the upper pane at 1.067x (1152 / 1080), so splits stay sharp where full-screen crops (1.8x) go soft. The B-roll in the pane changes at least every 4 s while presenter continues |
| **broll** | 15–30 % (derived from the split target: the remainder after split, speaker_text and end card) | Full-frame B-roll, presenter hidden, voice only. Use it for the strongest images and for the list passage with the chapter bar. Cover crop only if the clip stays sharp (explainer §4) |
| **speaker_text** | 0–10 % (from the notes "show presenter less"; the reference has 30.2 %, S) | presenter large, text above his head; only for the hook question or the turning line |
| **end_card** | 3–6 % (reference 4.2 %, S) | The payoff line centred, presenter hidden; 1–2 pills |
| speaker, graphic | 0–5 % | Not used in the reference (S); allowed briefly |

- **Speaker visible: open decision.** Splits show presenter, so 70 % split means presenter is visible ≥ ~70 % of the time,
  while the reference shows him 30.2 % (S) and the notes ask for "noticeably less than before". This draft makes
  him less **prominent** (the smaller pane) but not less **visible**. A person must choose (see `RESULT.json`).
- **Constant change (from the notes, matches the reference):** no stretch over 4.0 s without a visual change
  (reference longest 3.534 s, S). In a split, a new B-roll clip in the pane counts; word reveals alone do not.

## 5. Camera
- presenter: change his size only on hard cuts and 2–3 punch lines (explainer §5); keyed video at most 1.2x. The
  reference's speaker moves (+1.91 %/s and −3.81 %/s, C) are probably his own lean on a plain ground, so they are not
  a camera rule.
- B-roll: a slow push-in of about 4 %/s is allowed on a held clip (reference shot 12: +3.97 %/s, scale 1.131 over
  3.3 s, C); static wides are fine (shot 15: −0.52 %/s, C).

## 6. B-roll
- **More B-roll (from the notes, matches the reference):** the reference uses 13 B-roll shots in 44 s (M + layout.json),
  about 2.2 s each on average (M). Plan one clip per spoken concrete noun; expect 12–18 clips in a 45 s short.
- Licensed stock from `library/` only (via `tools/broll_fetch.py`), each licence in `library/library.json`.
- **Faces: open decision.** The reference's B-roll is full of recognisable stock people (buyers, an agent, a child,
  a family). Our style rule says no real person's face other than presenter. Until decided: prefer hands, backs,
  silhouettes, places and objects; no other company's brand or signage.
- Australian places where a place is shown (the reference uses harbour, suburbs, a city train).

## 7. Sound
- **Music (from the notes):** a bed about 21 dB under the voice (reference 20.9 dB, M). **Only with a licensed track
  provided by a person** (CLAUDE.md: no music unless a licensed track is provided). Genre and tempo: needs a listen
  to the reference.
- **SFX (from the notes):** self-made soft whooshes on cuts; the reference has high-frequency bursts at 11 of 19 cuts
  (M), so about half the cuts, not every one. Character needs a listen.
- Voice −14 LUFS integrated, true peak ≤ −1.5 dBTP (our target; the reference is −11.68 LUFS, −1.24 dBTP, M).

## 8. Limits
- Safe zone as in §3. Captions per explainer §3 (≥ 54 px).
- Nothing on screen that presenter did not say; chapter labels and pills are his words. No number without a source.
- Do not reuse the reference's footage, wording, stock clips, music or layout of the closing card.
- The chapter bar and pills are drawn by us in `work/open/` (HyperFrames).

## Do not
- Add a bottom karaoke caption band (notes: keep our captions).
- Show another company's name, logo or signage.
- Use any font, clip, music or SFX without a recorded licence.

## Change log
- 2026-11-30: drafted from study-mkt1 (marketing's reference + notes). Needs a person's decisions on split vs.
  "show presenter less", stock faces, ground colour, music track and the pill accent before a trial video.

```yaml
metrics:
  max_seconds_without_visual_change: 4.0      # shares.json longest_without_change 3.534 + margin
  average_shot_seconds: [1.8, 2.6]            # measurements.json average 2.201 (median 1.984)
  share_percent:
    split: [65, 75]                           # from the notes, not the reference (reference 0)
    broll: [15, 30]                           # remainder after split target; reference 65.6
    speaker_text: [0, 10]                     # from the notes "show presenter less"; reference 30.2
    end_card: [3, 6]                          # shares.json 4.2
  # speaker_visible_percent: omitted until the split vs. "show presenter less" conflict is decided
  #   (reference 30.2 from shares.json; 70 % split implies >= ~70)
  music_under_voice_db: [19, 23]              # measurements.json bed_under_voice_db 20.9; only with a licensed track
  loudness_lufs: -14                          # our target
  true_peak_max_dbtp: -1.5
```
