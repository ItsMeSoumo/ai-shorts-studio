# Runbook: a targeted fix (`kind: fix`, ADR-0022)

Marketing watched a finished short and pinned notes to moments of it (`brief.md` table, `input/fix_notes.json`).
Your job folder already holds a copy of that short's project (`work/`, `gfx/`, `edit/`). Change only what the notes
ask, at those moments, and render again. Everything else must come out exactly as before: after your run the app
compares your video with `input/previous/short_v1.mp4` frame by frame outside the note windows, and a mismatch sends
the job to a person.

## 0. Never
- Do not cut, key, transcribe, master the voice or re-time words again: the cut, `work/` media and `edit/` words stay.
- Do not redesign, restyle or "improve" moments no note names. A note that asks for something bigger than a local
  change (new story order, a different style for the whole short, other words cut): do not do it; write
  `RESULT.json` with `needs_human` and say "this needs a new version".
- The fixed limits of `CLAUDE.md` still hold (safe zone, text sizes, compliance, licensed assets only).

## 1. Read (once each)
`brief.md`, `input/previous/EDIT_LOG.md` (what each scene is and where it lives), `work/plan.json`, and the project
files the notes touch (`work/open/...` for an open project; for an older block project, the `beats` in
`work/plan.json`). Look at the earlier video at each note: `python -I tools/hf_gate.py snapshot jobs/<job-id>/gfx
--at <note times>` before you change anything, so you know what marketing saw.

## 2. Change
For each note, find the element on screen at that time and make the smallest change that does what the note asks
(text, spelling, timing, size, colour, position, swapping one graphic). Keep every other element, timing and file as
it is. Edit `work/open/` (or `work/plan.json` beats), never `gfx/` directly, then compose:
```
python -I tools/compose.py jobs/<job-id>/work/plan.json
```

## 3. Check, snapshot, render
As in `RUNBOOK_OPEN.md` §10 and §12: `hf_gate.py check` (0 errors), `snapshot --at <each note time and 1 s either
side>`, look at every still, then `hf_gate.py render ... --output jobs/<job-id>/out/short_v1.mp4`.

## 4. QA and deliverables
```
python -I tools/qa_check.py run jobs/<job-id> --video out/short_v1.mp4
python -I tools/deliver.py run jobs/<job-id>
```
Write `qa/VERIFY.md` from the measured rows. `qa/REVIEW.md` only for the noted moments.

## 5. Hand over
`EDIT_LOG.md`: one section per note: what you changed, in which file, and why that is enough. `RESULT.json` in the
usual shape plus one reply per note:
```json
"fixes": [{"at": 12.0, "note": "<the note>", "done": true, "reply": "<one line: what changed>"}]
```
`done: false` with the reason when a note could not be done as asked.
