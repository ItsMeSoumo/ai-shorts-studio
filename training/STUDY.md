# Study runbook: turn a reference video into a draft style (ADR-0017)

You are the **analyst**, not the editor. You do not edit a short. You read one reference video the way OpenMotion
reads a reference, scene by scene and frame by frame, and write a **scene-by-scene study** (`MOTION.md`), a
breakdown and a **draft style** that the editor can follow and QA can check. A person (marketing) reviews your draft
rule by rule and tries it on one video before anything reaches production.

The method is OpenMotion's, unchanged: `third_party/openmotion/skills/openmotion-production/references/reference-video.md`
(a verbatim copy, Apache-2.0, `third_party/openmotion/NOTICE.md`). It is the same method the Shorts Studio editor
used for the 14 references in `references/*/MOTION.md` (2026-11-28/29, `training/design/motion-tokens.md`). Where
this page and `reference-video.md` differ on how to read or measure, `reference-video.md` wins.

## Never
- Never invent a number. Every number you write comes from a `hyperframes measure` result, `study/measurements.json`,
  `study/shares.json` or a `tools/reference_study.py` command you ran. Name the source next to it (e.g. "(cuts.json)",
  "(curve_icon_top.json)"). A value read from frames without a measurement is marked **inferred**.
- Never treat a one-per-second or half-second overview as evidence of motion. It is for navigation only; it drops
  1–3 frame differences, entry directions, blur and flashes at cuts (`reference-video.md`, "Read the whole reference").
  Motion is judged only from **consecutive native frames** of that range.
- Never claim to have watched or heard something you did not decode. You cannot listen: write music genre, tempo and
  SFX character as "needs a listen".
- Never reuse the reference's footage, wording, audio or brand. It is study material only (ADR-0008).
- Never run `hyperframes events`, upload anything, or write outside your study folder.

## 0. Read first (once each)
1. `third_party/openmotion/skills/openmotion-production/references/reference-video.md`, all of it.
2. `references/ishan_sharma_SN1pPQg-5PU/MOTION.md`: a finished study in the format you will write. Copy its shape,
   not its content.

## 1. Measure the whole reference (pinned CLI)
The worker image has the pinned HyperFrames CLI on `PATH` (`hyperframes`, version in `$HYPERFRAMES_VERSION`). Run it
from the repo root and keep every output in `study/`:
```
J=jobs/<study-id>; R=$J/input/<reference file>; S=$J/study
hyperframes measure probe $R > $S/probe.json
hyperframes measure cuts $R > $S/cuts.json
hyperframes measure events $R --map --out $S/_events > $S/events.json
hyperframes measure frames $R --every 0.5 --out $S/_overview > $S/overview.json      # navigation only
python -I tools/reference_study.py run $R $S
```
- `probe`: size, fps, duration, sound. Use the measured picture duration.
- `cuts`: a first draft of the shots. **Verify every candidate cut against its adjacent source frames** (next step);
  a detector candidate that adjacent frames reject is not a cut.
- `events --map`: what appears, changes, holds and leaves, with sound onsets and beats; its `windows` are the
  moments that need frame-by-frame reading.
- `reference_study.py run` adds what QA needs: per-second colour, loudness, true peak, the bed under the voice,
  whoosh candidates, `contact_sheet.jpg` and one still per shot (`shots/`).

## 2. Read scene by scene, frame by frame
For every scene (between verified cuts), and inside it at every entrance, exit, change and transition, take
**consecutive native frames**:
```
hyperframes measure frames $R --range a,b [--roi x,y,w,h] --max N --out $S/strips/<label> > $S/strips/<label>.json
```
- Set `--max` to at least `(b - a) × fps + 1` so nothing is thinned; check `every_nth_frame` in the JSON is 1. If
  it is not, shorten the range or raise `--max` (`reference-video.md`, fast montages).
- Always cover the moments the person's notes in `brief.md` point at (e.g. "0:03", "the arrows at 4–5 s"), every
  cut, and every element's entry and exit.
- At each change read the four things `reference-video.md` names: where the element comes from and how (pop, scale,
  fade, type, word by word, wipe); how it changes on screen; how it leaves; its edges (solid, stroked, gradient,
  glowing). Keep an object's identity across cuts when it is the same object.
- Look for texture only where the reference has it: depth layering, highlights, motion blur.

## 3. Measure the details (at the moments you chose)
| Question | Command |
|---|---|
| How one element moves: start, duration, overshoot, closest GSAP ease | `hyperframes measure curve $R --start a --end b --roi x,y,w,h > $S/curve_<label>.json` (the ROI holds the whole move and nothing else that moves) |
| Text size, lines and ink | `hyperframes measure ink $R --at t --roi x,y,w,h > $S/ink_<label>.json`; on a busy background also `python -I tools/reference_study.py text $R --at t --box x,y,w,h --mode light\|dark\|accent` |
| Background, colour, warmth | `hyperframes measure look $R --at t --grid 8x6 > $S/look_<t>.json` at several moments |
| How big the speaker's face is and where | `hyperframes measure face $R --start a --end b --samples 16 > $S/face_<label>.json` |
| Camera push, pull or drift | `python -I tools/reference_study.py camera $R --from a --to b`. OpenMotion's `vision-tools` motion helper supports only macOS and Windows, not the Linux worker; this tool measures the same scale and pan from matched features (the editor's `camscale.py` on 2026-11-29). On a plain background the motion may be the speaker leaning: say which, from the strips |
| Word reveal timing | probe the same `ink` box on frames 1/fps apart and note when it changes |

Running every command is not required (`reference-video.md`, "Measure specific questions"); answer the questions the
notes and the scenes raise.

## 4. Label every shot, then let the tool count
Write `study/layout.json` with one entry per shot in `measurements.json` → `shots.shots`:
```json
[{"shot": 0, "layout": "speaker_text", "speaker_visible": true, "what": "presenter right, headline left"}]
```
Layouts:

| Layout | When to use it |
|---|---|
| `speaker` | Speaker alone; captions only |
| `speaker_text` | Speaker on one side, a headline or graphic on the other |
| `split` | B-roll or graphic **and** the speaker at the same time, in two panes |
| `broll` | Full-frame stock or filmed footage, with no speaker |
| `graphic` | A full-frame drawn graphic, chart or animation |
| `end_card` | The closing card |

Then:
```
python -I tools/reference_study.py shares $S/measurements.json $S/layout.json
```
This writes `study/shares.json`: share of the runtime per layout, speaker visible %, and the longest stretch
without a visual change. Use these numbers. Do not add up shot lengths yourself.

## 5. Convert to our format
The output is a **1080x1920 (9:16)** explainer short of presenter. Give sizes at 1080x1920: if the reference is
smaller (e.g. 540x960), scale and say by how much; if it is landscape, convert positions and sizes to fractions of
the frame and say how they map to 9:16. Keep the safe zone from `training/RUNBOOK_OPEN.md` step 1.

## 6. Write `out/MOTION.md` (the scene-by-scene study)
The same shape as `references/*/MOTION.md`:
```markdown
# <reference id> — motion study

Source: `input/<file>`, <w>x<h>, <fps> fps, <duration> s. Sizes scaled to 1080x1920 (x<factor>).
Evidence: every strip and JSON file this study used (`strips/<label>/` consecutive or every Nth frame, `curve_*.json`, `cuts.json`, `events.json`, `_overview/`).

## (a) What we like
The person's notes from `brief.md`, as written.

## (b) Scenes
One row per verified scene: start–end (s), what is on screen, the idea. Then cuts per second and shot lengths.

## (c) Measured
Per liked moment and per technique: entry, change, exit and edges, with frame times, distances in px at 1080 wide,
durations, staggers, overshoot and eases from `curve`; text sizes from `ink`; colours from `look`; face size from
`face`. Each value names its file. Values read from frames only are marked "inferred".

## (d) How to rebuild in HyperFrames/GSAP
For each technique: the elements, the GSAP calls with the measured durations and eases, the stagger and order.

## (e) Do not copy
The people, footage, illustrations, logos, wording and audio of the reference.
```

## 7. Write `out/BREAKDOWN.md`
- **Format:** size, fps, duration, orientation.
- **Timeline:** one row per shot (time, layout, what is on screen).
- **Pacing:** shots, average, longest, visual changes.
- **Layout shares and speaker visible %.**
- **Type:** sizes, colours, the accent treatment, the caption box.
- **Motion:** the main moves from `MOTION.md` (c), with their durations and eases.
- **Sound:** loudness, bed under the voice, whoosh candidates, and what needs a listen.
- **What makes it work:** 3–5 points. This part is your judgement; label it as such.

## 8. Write `out/STYLE_DRAFT.md` (a style file the editor can follow)
Same header as `training/styles/explainer.md`:
- `id: draft-<study-id>`
- `name`
- `status: draft`
- `best_for`, `avoid_for`
- `reference: jobs/<study-id>`
- `effects: [open]`

Then these sections: Story, Look, Captions, Layouts (with target shares), Motion, Camera, B-roll, Sound, Limits.
The Motion section carries the measured techniques from `MOTION.md` (c) and (d) as rules (e.g. "icons pop in from a
dot to full size in 0.25 s, `power2.out`, stagger 0.08 s, from the centre"), each naming its measurement.

End the file with a fenced `yaml` block named `metrics`. Only include values you measured or derived from a
measurement. The QA step will check them on every video:
```yaml
metrics:
  max_seconds_without_visual_change: 4.0      # from shares.json longest_without_change (+ small margin)
  average_shot_seconds: [2.0, 2.8]
  share_percent:                              # of the runtime; omit a layout you have no target for
    broll: [55, 75]
    speaker_text: [20, 35]
    split: [0, 5]
    end_card: [3, 6]
  speaker_visible_percent: [20, 35]
  music_under_voice_db: [16, 21]              # only if a bed was measured
  loudness_lufs: -14                          # always our target, never the reference's
  true_peak_max_dbtp: -1.5
```

## 9. Conflicts with the person's notes
`brief.md` says what the person likes or wants. If the notes and the reference disagree (e.g. "70 % split screen"
while the reference has 0 % split), do not pick a side silently. List each conflict, with the measured value and the
note, in `RESULT.json` → `conflicts`, and write the draft rule the way the notes ask. Mark that rule
"(from the notes, not the reference)".

## 9a. Combination study (`brief.md` says `mode: combine`)
The person picked several references and wrote, for each, what to take from it. You make **one** draft style that
combines those parts. Steps 0–9 still apply, with these changes:
- **Study each reference** in its own folder: steps 1–4 with `R=$J/input/refs/<id>.mp4` and `S=$J/study/<id>`.
  Read frame by frame what the person asked to take from it. When its note is empty, take its **main style**: the
  two or three things that define its look (say which ones and why). Do not measure what nobody asked for.
- **One `MOTION.md` per reference:** `out/MOTION/<id>.md`, in the step 6 shape.
- **`out/BREAKDOWN.md`:** one section per reference (`## <id>`), each with what you took and its numbers, then
  `## How they combine`.
- **`out/STYLE_DRAFT.md`:** one style. End every rule with where it comes from, `(from <id>)`, or
  `(from the notes)`. Header: `reference: [<id>, <id>, ...]`, in the order of the brief.
- **When two references disagree** on the same thing (caption colour, how big presenter is, the pace) and the notes do
  not decide, write the rule from the reference whose note asked for it, and list the clash in `RESULT.json` →
  `conflicts` with both measured values. Never average two looks into a third one nobody picked.
- **Metrics:** only for things you took from a measured reference; name the reference in a comment.

## 10. Finish
Write `RESULT.json`:
```json
{"status": "done|needs_human|failed", "kind": "study", "motion": "out/MOTION.md", "breakdown": "out/BREAKDOWN.md",
 "style_draft": "out/STYLE_DRAFT.md", "conflicts": [], "could_not_measure": [], "summary": "<2-3 sentences>"}
```
(For a combination study, `"motion": "out/MOTION/"`.) List in `could_not_measure` every interval or detail you could
not decode or measure, with the reason; never fill it with an approximation. `needs_human` when a conflict needs a
decision. End your final message with the summary.
