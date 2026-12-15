# 01 Workflow: from long video to approved short

**Editor agents:** do not read this file in a job; follow `training/RUNBOOK_OPEN.md` (ADR-0014, ADR-0015). This file is the
human view of the whole process.

## Roles
| Who | Does |
|---|---|
| **Editor agent** (Shorts Studio) | Creative and build: hook options, storyboard, cuts, captions, graphics, sound, render |
| **Reviewer** | Independent checks: the measured QA scripts plus a human (today Soumodeep; in the past the Studio Reviewer agent) |
| **presenter / Soumodeep** | Decide: pick the clip, approve the storyboard, approve the final, post |

Editors never send anything to the audience. Results go to the reviewer, then to the approver.

## Folder layout (repo root = Shorts Studio)
```
shorts-studio/
  CLAUDE.md            the editor's standing instructions
  training/            this pack (styles/ = one file per selectable style)
  references/          reference frames and breakdowns (study only, never reused in an edit)
  assets/              brand assets: logo, fonts, approved SFX (with licence notes)
  library/             licensed B-roll library
  tools/               tested scripts the editor runs
  jobs/<job-id>/
    brief.md           what to make (style, clip, test or production mode)
    input/             the source clip, words.json, meta.json (read-only)
    src/               the cut source clip (read-only after extraction)
    edit/              transcripts, word timings
    work/              plan.json, intermediate audio/video, scratch
    gfx/               HyperFrames composition + rendered overlay
    qa/                contact sheets, storyboard, VERIFY.md
    out/               final deliverables
```
Job ids: `exp-NN` for experiments, `short-YYYYMMDD-slug` for production.

## Steps and gates
| Step | What | Output | Gate |
|---|---|---|---|
| 1 Intake | Probe: duration, **real** fps (not just the header), resolution, audio level, green screen or not. 1 fps contact sheet | `qa/contact_sheet.png` | — |
| 2 Transcribe | Groq `whisper-large-v3`, word timestamps, `prompt` with names and terms (Shorts Studio, presenter, stamp duty...). Local faster-whisper only as a fallback or cross-check. **Run `python -I tools/word_times.py run AUDIO edit/words.json --also input/words.json` (ADR-0012): two Groq models merged, times checked against the audio's energy, a `listen` list printed. Read `dropped` and every `listen` entry, above all "speech with no word on it" (a restart or dropped words). Do not write your own Groq script** | `edit/groq_words.json` | — |
| 3 Pick clip | 3 candidates, 30–60 s, each with hook line, why it stands alone, risk notes (numbers, claims) | short list | **Gate A: Soumodeep picks** |
| 4 Brand check | `02_brand_sheet.md` complete for this job? If not, stop | — | stop if TODO |
| 4b Style | Use the style the brief names (`style: <id>`). If it says `auto` or nothing, use the default **`explainer`** (reference `references/ishan_sharma_SN1pPQg-5PU/`); do not pick another style on your own, only when the brief names it. Then read **only** `styles/EFFECTS.md`, that one style file and its own reference; do not open other style files or their references (style isolation). For `open`, write the style card first | style id + reason + "Effects used" table in `EDIT_LOG.md` | — |
| 5 Directions | 3 edit directions + 3 hook-text options in one message | message | **Gate B: pick one** |
| 6 Storyboard | `qa/storyboard/storyboard.html`: numbered beats, time, exact words, layout, still at real 1080x1920 position, SFX, why. Every unsure word listed with timestamp | storyboard | **Gate C: the reviewer checks, then the approver says "approved"** |
| 7 Lock the cut | Cut list approved before graphics (see `03_craft_rules.md` cuts) | `work/plan.json` | inside Gate C |
| 8 Build + render | Picture and sound rendered separately, then muxed. HyperFrames (default renderer, ADR-0002) renders only through the gate: `python -I tools/hf_gate.py check` (0 errors; weigh every warning) → `snapshot` (look at every still) → `render`. Any edit means check and snapshot again. After 3 failed checks the gate locks: stop with `needs_human` | `out/short_vN.mp4`, `qa/hf_gate.json`, `qa/snapshots/` | **Check gate** |
| 9 QA | Full `04_qa_checklist.md`, score out of 10, fix anything under 9.5 | `qa/VERIFY.md` | **Gate D: reviewer QA pass** |
| 10 Deliver | Final MP4 + `captions.srt` + cover frame + post copy draft + `RESULT.json` | `out/` | **Gate E: the approver approves and posts** |

When `brief.md` says `mode: test`, gates B and C are skipped and the editor decides; gates A, D and E still hold.

## Working habits
- One job per task/session. Long sessions re-read everything and burn usage (Ansh Mehra video).
- Act like a director: every change is one line, one timestamp, "change only this". Re-show the frames around the change.
- Uncertain word? Do not guess. Cut a 3 s audio snippet around it into `qa/` and ask a human to listen.
- When a reference or asset that was mentioned did not arrive, say so plainly and build what does not depend on it.
- After every job, the editor writes new lessons to `jobs/<job-id>/lessons.md`; a reviewer moves the ones worth
  keeping into the training files (`05_mistakes_log.md` keeps only active lessons; history in `archive/`).

## Change log
- 2026-11-26 (Studio Reviewer, approved by Soumodeep): step 8 renders HyperFrames only through the check gate
  (`tools/hf_gate.py`, ADR-0002). The checker caught about half of the problems in the renderer tests, so the
  snapshots are still looked at before every render.
