# Shorts Studio: Short-Form Video Training Pack

These files are the standing training for any agent that edits video for Shorts Studio.
Read every file in order before starting a job. The older raw guides stayed in the original project
(`shorts-studio/guides/`, not copied here); this pack is the version we actually follow.

| # | File | Read it for |
|---|---|---|
| 1 | `01_workflow.md` | The job steps, folders, approval gates and who does what |
| 2 | `02_brand_sheet.md` | Identity: what stays the same in every short (logo, colours, fonts, captions, sound) |
| 3 | `03_craft_rules.md` | Layout, captions, cuts, green screen, sound, story rules |
| 4 | `04_qa_checklist.md` | The 9.5/10 bar and the `VERIFY.md` template |
| 5 | `05_mistakes_log.md` | Active lessons no tool enforces yet (history in `archive/`). Jobs write new ones to `jobs/<id>/lessons.md` |
| 6 | `06_compliance.md` | What may and may not appear on a company channel |
| 7 | `styles/README.md` + **the one style file the job uses** | The look and motion of this short (`explainer`, `kinetic-story`, `open`) |
| 8 | `design/README.md` and its files | How to plan, design and review each scene freely (OpenMotion guidance, ADR-0015) |
| 9 | `RUNBOOK_OPEN.md` | The job steps for a short designed freely (`frame: "open"`), on this studio's tools |

## The four rules that matter most
1. **No edit without a brand sheet.** If `02_brand_sheet.md` still has `TODO` in a section the job needs, stop and ask.
2. **Storyboard before render.** Nothing renders until the storyboard is approved (see gates in `01_workflow.md`).
3. **Measure, don't trust.** QA uses numbers (loudness, sync, safe zone, re-transcription), not the plan.
4. **Never publish.** Editors deliver files. Only Soumodeep approves and posts.

## Sources (where each rule came from)
- VenomsTech.AI free guide + 4-step setup guide (PDF copies kept in the original project, not here).
- Ansh Mehra / The Cutting Edge School, "Master Video Editing on Claude in 30 Minutes" (YouTube `zKsWWpPuI8w`).
- Skill packs shared with that video, read but not installed: "Founder's Content" (`video-editing-skill`, MIT licence)
  and "3D editing style" (rules on captions, story grammar, sound and rights). Rules from them are paraphrased here.
- Our own experiment `jobs/exp-01` (2026-11-24): see `05_mistakes_log.md`.
- Style references (Grok edit, B-roll montage edit, Ali Abdaal short, exp-04) feed only their own style file in
  `styles/`. During a job, read only the chosen style's reference (style isolation, `styles/README.md`).

- `design/`: translated from OpenMotion (Apache-2.0), see `third_party/openmotion/NOTICE.md`.

## Changing this pack
Change one rule at a time, say why in one line at the bottom of the file you changed, and flag it to the reviewer.
