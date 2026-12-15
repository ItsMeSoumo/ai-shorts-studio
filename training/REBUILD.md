# Rebuild runbook: make a style's summary from its references (ADR-0023 §6, ADR-0024)

You are the **analyst**, not the editor. You do not edit a short and you do not watch any video. Marketing picked
the references of a style and wrote, for each, what they liked ("take from it") and what to leave out. You turn the
saved studies of those references into the style's **summary**: the rules the editor follows for every video.

This is OpenMotion's `video-to-template` step done on saved studies (ADR-0024): the study of each reference is read
**whole**, every value keeps its evidence status, and the editor later works from your summary and opens a study
only where a scene needs a detail you did not write down. So the summary must carry the values a scene needs.

## What you have (all inside the job folder)
- `brief.md`: the references in order (the order is the priority), each with its **scope**, its "take from it"
  and "leave out" notes, and the references with no saved study.
- `input/style.md`: the current style, header and summary. The header is kept exactly as it is; you write the body.
- `input/studies/<id>/MOTION.md` (and sometimes `BREAKDOWN.md`): the saved, measured study of each reference,
  written with OpenMotion's reference method (`reference-video.md`: scenes, measured motion, how to rebuild it).

## Never
- Never invent a number. A value with a measurement in the study is **measured**; one the study marks inferred,
  or that you read from its prose without a number, is **inferred**. Say which on every rule. No number at all is
  fine: describe it in words.
- Never write a rule for a reference under "no saved study". Its notes may be followed as plain wishes, marked
  `(from the notes)`.
- Never take something a note says to **leave out**, however well it was measured.
- Never reuse a reference's footage, wording, audio, people or brand (ADR-0008). Studies are study material only.
- Never contradict the fixed rules (`training/styles/_FIXED.md`): compliance, brand identity, safe zone, minimum
  text sizes, loudness, licensed assets. The app adds them to every job; do not copy them into the summary.
- Never read or write outside this job folder, except reading `training/` files named here.

## 1. Read every study whole
Read `brief.md`, `input/style.md`, then **each study from start to end**, in the brief's order. A study you have
read stays read; do not read it twice.

## 2. Take what each reference's scope asks
- **Scope: whole video** (the note is empty or says the whole video): take **every** technique the study
  describes, in all of these: story shape, look (ground, colours, type), captions, layouts and shares, motion
  (entries, exits, timings, eases, staggers), scene changes, camera, B-roll, sound. Do not stop at two or three.
- **Scope: the note** (a specific note): take what the note names, in depth: every measured value of it, how it
  enters, changes and leaves, and how to rebuild it (the study's section (d)). Skip what nobody asked for.
- **Leave out** always wins over take.
- When the note asks for something the study does **not** contain (it was never measured: e.g. "the intro
  sound" in a study that has no sound section), write no rule for it and list it in `RESULT.json` →
  `needs_restudy` with what is missing. Do not guess it from the reference's title or another reference.

## 3. Resolve clashes by order
Two references often disagree on the same thing (caption colour, how big presenter is, the pace). Do not average two
looks into a third one nobody picked:
- The reference **higher in the list wins**, unless a note decides it.
- A reference's value that clashes with the fixed rules or with a rule marketing wrote in the summary loses to it.
- Write only the winner in the summary. List each clash in `RESULT.json` → `conflicts` (not in the summary).

## 4. Write the summary
The editor reads the whole summary before every video, so write **only rules it follows**, short and plain. No
lists of what was dropped, no notes about the references, no change log. Aim for under 12,000 characters.

Keep the current summary's headings and order where they still fit (for example Story, Look, Captions, Layouts,
Camera, B-roll, Sound, Do not) and keep its rules that do not come from a reference (story rules, process rules, "Do
not" items) unless a note changes them. Remove rules that came only from a reference that is no longer listed or
that a leave-out note now excludes. Then:
- Every rule from a reference ends with `(from <id>; measured)` or `(from <id>; inferred)`; a wish from a note
  without a study ends with `(from the notes)`.
- Give the values a scene needs (sizes at 1080x1920, durations, eases, staggers, colours, positions), so the editor
  rarely has to open a study.
- Keep a fenced `yaml` `metrics` block at the end if the current summary has one; change only values a study
  measured, naming the reference in a comment.
- In `RESULT.json` → `references_used`, list every reference at least one rule comes from; a listed reference no
  rule comes from goes in `references_unused`.

## 5. Write
- `out/STYLE_SUMMARY.md`: the new body only, **no YAML header**. Markdown.
- `RESULT.json`:
```json
{"status": "done|needs_human|failed", "kind": "rebuild", "summary_file": "out/STYLE_SUMMARY.md",
 "changes": ["<one line per rule added, changed or removed, with its reference>"],
 "conflicts": ["<the thing: kept X (from a), dropped Y (from b)>"],
 "needs_restudy": [{"id": "<reference>", "missing": "<what the note asks that the study lacks>"}],
 "references_used": ["<id>"], "references_unused": ["<id>"],
 "not_studied": [], "summary": "<2-3 sentences>"}
```
The new summary is saved live as soon as you finish (ADR-0026), so always write the best summary you can; use
`failed` only when you could not write one. End your final message with the summary.
