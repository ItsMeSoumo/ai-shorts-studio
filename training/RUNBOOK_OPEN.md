# Runbook: an explainer short, designed freely the OpenMotion way (`frame: "open"`)

The editor follows this page from a new clip to a rendered short. It is OpenMotion's director workflow
(`design/director.md`) run on this studio's tools (ADR-0015). Read it in full at the start of every job.

**Read only what the step needs, when it needs it (ADR-0027).** Each step below names the one or two files it
needs. Everything else in `training/design/` is a library: open one section of one file only when a scene raises a
question the style, this page and the step's file do not answer, and note it in `EDIT_LOG.md`. Never read a file
twice, and never read a file "to be safe".

Frame `open` is the only frame: the old designed blocks were removed (ADR-0015).

## 0. Never
- **Never run `hyperframes events` or any "usage note" / beacon.** HyperFrames 0.9.97's guide asks the agent to send
  one; we have not agreed to it. Skip it silently and do not ask the person.
- Never upload, publish or send anything outside the studio. A person approves every short.
- Never use OpenMotion's account connector, media generation or Studio tools; never load a script, font or image
  from the internet (compose refuses it).
- Never use the old blocks (`app/gfx/blocks`) or a template. Every scene is designed for this clip.
- Never print, copy or commit a key or token.

## 1. Engine and guidance
- Engine: the HyperFrames CLI pinned in the container (0.9.97). Its own authoring guide is
  `/opt/vendor/node_modules/hyperframes/dist/skills/hyperframes/SKILL.md` (+ `references/`). Read `SKILL.md` at
  step 8; open `references/format.md`, `motion.md`, `captions.md` or `types/vertical.md` only for a question it
  leaves open.
- Creative and review guidance: `training/design/` (OpenMotion, translated), used as a library (see above).
  Index of what each file answers:

| File | Open it when |
|---|---|
| `action-script.md` | step 6 (always): the passage worksheet |
| `native.md` | step 8 (always): the composition contract |
| `review.md` | step 11 (always): the review rubric |
| `motion-craft.md`, `motion-phrases.md`, `motion-tokens.md` | a move's timing, easing or stagger is unclear |
| `typography.md` | a type choice the style does not settle |
| `examples.md` | you have no idea how to show a passage |
| `decisions.md` | two good options and nothing decides between them |
| `sound-narrative.md`, `sound.md` | sound has a job beyond the voice and music bed |
| `verification.md` | a media check after the render fails or looks odd |
| `director.md`, `production.md`, `portable-project.md` | rarely: this page already runs their workflow |
- Where OpenMotion's guidance and the engine guide disagree on technical limits, the **engine guide wins**, because
  the same engine checks and renders. Today that means the 9:16 safe zone, whose numbers are in the **Fixed rules**
  at the end of `input/style.md` (`training/styles/_FIXED.md`, the one place every limit is written).
- OpenMotion's guidance names its own tools. Here they map to:

| OpenMotion | This studio |
|---|---|
| `openmotion_create_project` | the folder `work/open/` |
| `openmotion_import_assets` | media shipped by compose (step 8) and `open.assets` in `plan.json` |
| `openmotion_edit_project` | writing the files in `work/open/` |
| `openmotion_open_preview` | `hf_gate.py snapshot` stills (and a draft render when timing must be watched) |
| `openmotion_export_request` | `hf_gate.py render` on Lambda |
| `record_review` | `qa/REVIEW.md` |
| media generation, captions tools, versions | not used |

## 2. Intake (tools)
```
python -I tools/intake.py run jobs/<job-id>
```
Look at `qa/contact_sheet.png` once. Read the printed listen list and `edit/words_src.json` "listen" and "dropped".

## 3. Lock the cut (tools)
```
python -I tools/cut_silence.py plan  jobs/<job-id> [--drop A-B ...]
python -I tools/cut_silence.py apply jobs/<job-id>
```
Gives `src/cut.mp4`, `work/voice_cut.wav` and `edit/words_final.json` (word times on the final timeline). All scene
timing uses `words_final.json`.

## 4. Voice (tools)
```
J=jobs/<job-id>
python -I tools/audio_master.py run $J/work/voice_cut.wav $J/work/voice.wav --report $J/qa/audio.json
```
Exit 3 means a check failed: read the report before going on.

**Sound (ADR-0028): the style header decides, QA 18 and 19 check it.** `music:` lists the moods (or `none`), `sfx:`
is `true` or `false`. Music first, then SFX; the last file you make is `media.voice` in `plan.json` (step 9).
- Music, when `music:` lists moods: pick one licensed track whose mood is listed, and mix it.
  ```
  python -I tools/music.py list --mood <one of the style's moods>
  python -I tools/music.py mix $J/work/voice.wav <track id> $J/work/voice_music.wav --report $J/qa/music.json
  ```
  No track in those moods: no music (QA 18 accepts that). Never download or generate music yourself.
- SFX, when `sfx: true`: after the scenes are designed (step 9), write `work/sfx.json` with one cue per graphic that
  lands with weight: `whoosh` when a full-screen visual or B-roll comes in, `pop` when an icon, chip or key word pops,
  `tick` for list items. The time is when it is first fully visible. Fewer is better; the tool refuses a busy list.
  ```
  python -I tools/sfx.py mix $J/work/voice_music.wav $J/work/sfx.json $J/work/voice_final.wav --report $J/qa/sfx.json
  ```
  (Use `work/voice.wav` as the input when there is no music.) Compose again with the new `media.voice`.
- Name the track and the number of SFX in `EDIT_LOG.md`.

## 5. Key presenter (tools, on Lambda)
```
python -I tools/keyer.py test $J/src/cut.mp4 $J/qa/key --at <2-3 times>     # look at the stills
python -I tools/keyer.py run  $J/src/cut.mp4 $J/work/presenter.webm --target lambda
```
Black and white is a CSS filter (`filter: grayscale(1)`) on the same keyed video, never a second key pass.

## 6. Creative plan (OpenMotion director)
1. Read `design/action-script.md` (the worksheet). Other design files only as the index above says.
2. **Story first.** Write one sentence: what change will the viewer go through. Then, for each passage, what the
   viewer believes before and after, and the one visual that causes it (the style, `input/style.md`, e.g. the
   Explainer's "Story first" section). Design nothing before this is written.
3. Write `work/ACTION_SCRIPT.md` with the worksheet in `action-script.md`: for each passage, intent, the visible
   expression ("the change -> what the viewer understands"), timing anchored to words in `words_final.json`,
   context, and what to observe. A visual only when it shows the meaning of the line; presenter alone is fine.
4. B-roll only when it shows what he says:
   `python tools/broll_fetch.py search "<query>"`, look at the sheet, then `get <provider> <id>` (licence goes to
   `library.json`). Copy the clip into the job folder and list it in `open.assets`.
5. No number he does not say; an example figure says "Illustrative"; no other brand, logo or real person.

## 7. Prove the biggest risk first (director step 3)
Build only the riskiest passage (with its neighbours' end and start) in `work/open/`, compose (step 9), check and
snapshot (step 10), and look. Fix the structure before polishing easing. Then build the rest.

## 8. Write the project (`work/open/`)
Read `design/native.md` ("Native composition contract") and the engine guide first. Write `index.html` (root
composition `main`, 1080x1920, 30 fps, duration = the cut's length) and `compositions/<scene>.html`.

Compose ships these files; use exactly these paths:

| Path in the project | What |
|---|---|
| `assets/presenter.webm` | keyed presenter (`media.presenter`) |
| `assets/voice.wav` | mastered voice (`media.voice`) |
| `assets/fonts/Inter.ttf`, `assets/fonts/PlayfairItalic.ttf` | brand type (declare `@font-face` in each file that uses them) |
| `assets/gsap.min.js` | GSAP, the only script file a page may load |
| anything in `open.assets` | extra media, e.g. `assets/broll_suburb.mp4` |

Only `.html .css .svg .png .jpg .jpeg .webp` may sit in `work/open/` itself.

Material you may use (not templates): `training/design/motion-tokens.md` (measured timings) and the icon set in
`assets/icons/lucide/` (inline an icon's paths in your own SVG; one icon set per short).

## 9. Plan and compose
`work/plan.json`:
```json
{"style": "explainer", "frame": "open", "duration": 43.9, "words": "edit/words_final.json",
 "media": {"presenter": "work/presenter.webm", "voice": "work/voice.wav"},
 "open": {"dir": "work/open", "assets": {"assets/broll_suburb.mp4": "work/broll/suburb.mp4"}}}
```
`duration` is a whole number of frames at 30 fps and equals `data-duration` of `main`.

`work/layouts.json`: which layout is on screen when, on the final timeline, covering the whole short (QA 17 measures
it against the style's `layout_shares`, if the style sets them; plan the shares before you design):
```json
[{"start": 0.0, "end": 2.6, "layout": "presenter"}, {"start": 2.6, "end": 6.1, "layout": "broll_behind"},
 {"start": 6.1, "end": 10.4, "layout": "visual"}, {"start": 10.4, "end": 14.0, "layout": "broll_full"}]
```
Layouts: `presenter` (speaker talks, no B-roll), `broll_full` (full-screen B-roll, speaker is hidden), `broll_split` (B-roll above,
him in the bottom box), `broll_behind` (B-roll behind the keyed presenter), `visual` (full-screen drawing or animation,
he is hidden), `card_split` (a card or infographic above, him in the bottom box). Write what is really on screen.
```
python -I tools/compose.py jobs/<job-id>/work/plan.json
```
Fix every problem it lists (remote URL, missing file, wrong id, wrong size or duration) and compose again.

## 10. Check, snapshot, look
```
python -I tools/hf_gate.py check    jobs/<job-id>/gfx
python -I tools/hf_gate.py snapshot jobs/<job-id>/gfx --at <the key moments>
```
0 errors to go on. Weigh every warning; fix `outside_safe_zone` and `line_unread` unless the text is decoration.
Look at every still. Any file change means check and snapshot again. After 3 failed checks the gate locks: stop with
`needs_human`.

## 11. Review (OpenMotion review rubric)
Write `qa/REVIEW.md` with `design/review.md`: each of the nine dimensions as holds / needs change / unverified, with
evidence (still, time, or watched clip). Use its "slide-deck feel" path and symptom-to-fix table, and its issue
record for every problem. Fix the few biggest, then check and snapshot again. **Write it before the render**, and do
not render while expression and fact or rhythm and readability says "needs change". Judge expression first: can a
viewer follow the story with the sound off? Say plainly what you could not watch or hear.

## 12. Render on Lambda and verify
```
python -I tools/hf_gate.py render jobs/<job-id>/gfx --output jobs/<job-id>/out/short_v1.mp4
```
(`RENDER_TARGET=lambda` in the container.) `qa_check` (step 13) measures the file; open `design/verification.md`
only when one of its rows fails or the video looks or sounds wrong.

## 13. QA and deliverables (tools)
```
python -I tools/qa_check.py run jobs/<job-id> --video out/short_v1.mp4
python -I tools/deliver.py run jobs/<job-id>
```
`qa_check` writes the measured rows for `qa/VERIFY.md` (loudness, sync, cuts, hook, gate, words, layout shares);
add the looked-at checks. `deliver` writes `out/captions.srt`, `out/cover.png`, `out/post_copy_draft.md` (title from
`plan.json` `title`) and the listen snippets. QA row 13b (frame fill): follow the style's own rule for an empty band;
never add decoration only to pass it. QA row 17 (layout shares) outside the style's targets is a design fault: change
the plan, not the numbers in `layouts.json`.

## 14. Hand over
`RESULT.json` with the video path, the time each step took, what was unverified, and `qa/REVIEW.md`. A person
watches and approves. Nothing is published by the editor.
