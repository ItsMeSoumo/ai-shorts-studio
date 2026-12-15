# 05 Mistakes log: active lessons

Only the lessons that no tool or block enforces yet. Everything else that went wrong once is now checked by code
(`intake`, `word_times`, `cut_silence`, `audio_master`, `keyer`, `qa_check`, `hf_gate`, the blocks). The full history
is in `training/archive/` (do not read it in a job). Format: the rule, then where it came from.

**Style isolation:** a lesson about a signature effect applies only when the chosen style's `effects:` list includes
that effect. It is never a reason to use the effect in another style.

**New lessons from your job go to `jobs/<job-id>/lessons.md`, not here** (same format: what happened → why → the rule,
with the effect id and style). A reviewer moves the ones worth keeping into the training files.

## Words and claims
1. Never drop an unclear word. Show its most likely reading everywhere, titles, punches and cards included (a missing
   word reads worse than a word a reviewer can correct: 4205ea showed "Picture two townhouses considering" without
   "you're"), and report it as "pending human" **in every job**: the reviewer confirms or corrects it in the app, and
   a human decision on one job does not carry over to the next. (exp-01; run_1 #14; 4b18d1 "short-term bet"; 4205ea)
2. Read `word_times`' `dropped` and every `listen` entry (intake prints them), above all "speech with no word on it":
   a restart or a dropped word. (test-local-01)
3. A difference in the final-file re-transcription (`qa_check` row 4) near a ~25-30 s segment boundary is a finding for
   a human ear, not proof of a bad cut. Report it with the snippet. (run_3; run_4)

## Cuts and camera
4. Every pause cut is a visible jump on the uncut camera. Hide it: a `punch-in` on the cut, or an insert over it (an
   insert that ends within ~0.5 s of a cut should cover the cut). Never two scale changes within ~3 s. (clip01 #4;
   run_4 #2)

## Layout and text
5. Split frame: set `media.face_x` / `face_y` (source pixels) from the contact sheet when presenter is not centred, and
   look at one still of the box before the render. (test-local-01 #4; PR #33)
6. Text near the face goes against the **lowest** head position across the whole beat; check a full-size crop under
   the chin. (m1 #1; clip01 #9)
7. Place labels against the end state of any animated shape; the next element enters only after the old one has left.
   (run_3 #2; run_2 #3)
8. No `backdrop-filter` on repeated elements (heavy-overlay warnings, black frames); put filters on the element itself.
   (clip01 #2)

## Your own SVGs (`illustration-insert`)
9. A fade-out step on a group overrides its resting opacity (GSAP renders the from-value): put the faint opacity on
   the child shapes and fade the group from 1; check a still before the fade. (4b18d1 #1)
10. An insert that builds over time shows faint placeholder slots (and the goal) from its first frame, so half the pane
    is never empty for seconds. (4b18d1 #4)

## B-roll and sound
11. B-roll: the location must fit Australia or be neutral (read the tags); stop after ~2 searches per idea and fall back
    to a self-made graphic. (run_1 #7, #13)
12. The voice goes through `tools/audio_master.py` only. SFX only where the style's Sound row allows. (4b18d1; run_4 #3)

## Working habits
13. Before a long build, compare one still with the style's reference. (clip01 #1)
14. A tool that says NOT OK means stop and report (`needs_human`), not write your own replacement. (ADR-0012, ADR-0014)
