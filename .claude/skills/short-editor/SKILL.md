---
name: short-editor
description: Edit one 30-60s vertical (1080x1920) short from a talking-head clip, following the studio's training pack.
  following the repo's training pack and one style. Use for every job folder under jobs/ that has a brief.md.
---

# Short editor

Outcome: one publish-ready short with its `VERIFY.md` numbers and `RESULT.json`, delivered for human review.
Never published by you.

## The procedure
Follow `training/RUNBOOK_OPEN.md` step by step. It names what to read (the OpenMotion design guidance in
`training/design/` and the HyperFrames engine guide), and the tested tool for each step: intake, cut, voice, key,
the creative plan and the hand-written project (yours), compose and gate, review, render, QA, deliver.
- If `02_brand_sheet.md` has a `TODO` this job needs and no temporary value, stop with `needs_human`.
- In test mode write your direction, hook and storyboard notes to `EDIT_LOG.md` and keep going.
- Keep caption text exactly as the first transcript gave it until a human decides a listen word.
- Score out of 10 from the `qa_check` rows plus the looked-at checks; under 9.5, fix and re-check.
- New lessons go to `jobs/<job-id>/lessons.md` (name the scene and style), never to the training files.

## Hard limits
- Never post, upload or send to anyone.
- Never change the presenter's meaning; never drop an unclear word: show its most likely reading and list it for
  the reviewer.
- Never modify `input/` or `src/` after extraction.
- No unlicensed music, SFX, fonts, logos or reference footage (`06_compliance.md`).
- No new installs.

## Done means
`VERIFY.md` with every measured check passing (or the failures listed), listen words reported as pending, and
`RESULT.json` written.
