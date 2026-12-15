# Styles: pick one per short

A short has two layers:

| Layer | Where | Changes per video? |
|---|---|---|
| **Identity**: logo, brand colours, fonts (once final), caption basics, loudness, end rules | `../02_brand_sheet.md` | No. This is how viewers recognise Shorts Studio |
| **Quality bar**: cuts, safe zone, minimum sizes, motion quality, collisions | `../03_craft_rules.md` | No |
| **Rules**: claims, licences, privacy | `../06_compliance.md` | No |
| **Style**: layout, background, typography treatment, motion vocabulary, graphic patterns, SFX palette | one file in this folder | **Yes. This is where variety comes from** |

**Precedence when two files disagree:** compliance > identity > quality bar > style. A style can never
lower a minimum size, move text out of the safe zone, add music without a licence, or put an unconfirmed word
in big text.

## The styles
| id | Name | Status | Best for | Reference |
|---|---|---|---|---|
| `kinetic-story` | Kinetic story | approved | A question, an emotion, a story with a payoff; used only when a brief names it | `references/run2_clip01/` |
| `explainer` | Explainer (**default**) | approved | The default look for every short: what something involves or how it works: checklists, simple sums, concrete parts | `references/ishan_sharma_SN1pPQg-5PU/` |
| `open` | Open (Claude's own) | approved | When no style fits, or to explore new looks | none, by design |

Status meaning: **approved** = usable in production. **experimental** = usable in tests and, with
Soumodeep's OK, in production. **draft** = tests only. Since 2026-11-27 every style above is approved.

## Style isolation: one style per short, no leaks
1. **Read only the chosen style.** For a job, open the one style file the job uses (its look and taste; there is no effects list since ADR-0015), plus that
   style's own reference folder. Do not open other style files or other styles' references during the job.
2. **Whitelist, not blacklist.** The style header's `effects:` list is the complete set of allowed effects
   (`generic` + named signature effects; `-id` removes one). Anything not listed is off.
3. **Log every effect.** `EDIT_LOG.md` has an "Effects used" table: effect id, time(s), what it shows.
   Invented effects (only in `open`) start with `x-`.
4. **QA check #16 (style purity)** fails the short if any logged or seen effect is not in the whitelist.
   The reviewer re-checks it against the video.
5. **Past runs do not count as a guide**, except the chosen style's own `reference:` folder (for
   `kinetic-story` that is `references/run2_clip01/`, built from bake-off run_2). Shorts in other styles are not
   examples for this job.

## Options inside a style: the editor decides
A style gives a **menu, not one fixed look**: emphasis treatments, fonts and accent colours each have 2+ options
with "choose it when / avoid it when" guidance (see `explainer.md`, "Options and how to choose"). The editor
reads the clip's words, mood and pace, picks, and logs one line of why per choice in `EDIT_LOG.md`.
Options never leave the style's `effects:` whitelist or the identity palette.

## How a style is chosen
1. **The job brief names it:** `style: <id>`. In future, the editor or Soumodeep picks it from this list
   (each style file starts with a machine-readable header, so a picker UI can read it).
2. **`style: auto` or no style given:** use **`explainer`** (the default look, Soumodeep 2026-11-28). Do not
   switch to another style on your own; another style is used only when the brief names it.
3. **`style: open`:** Claude designs the look itself (see `open.md`).
4. Write the chosen style and one line of why in `qa/VERIFY.md` and `EDIT_LOG.md`.

**Variety rule (production):** the same style at most 3 shorts in a row on the channel. Whatever the style,
identity stays the same.

## Adding a new style from a reference
1. Soumodeep shares the reference (a link or a file).
2. Save a study copy, frames and contact sheets in `references/<reference-id>/`. Study only: never reuse its
   footage, images, music or fonts.
3. Measure: frames at 2–3 fps, colours sampled, loudness, cuts per minute, text sizes. Write a
   `BREAKDOWN.md` there (see `references/ishan_sharma_SN1pPQg-5PU/BREAKDOWN.md`).
4. Copy `_TEMPLATE.md` to `<style-id>.md`, fill it, set `status: draft`, and add a row to the table above.
   Register the style's signature effects in `EFFECTS.md` (new ids, owner = this style) and list them in the
   header's `effects:`. Reuse an existing id only when the effect is truly the same, and add this style as an owner.
5. Test it on one of the golden clips (`samples/`). The reviewer checks it.
6. Soumodeep approves → `status: approved` (or `experimental`). Note it in the change log below.

Take the **ideas** (structure, motion, pacing). Never copy a creator's exact look, characters, logo or assets.

## Change log
- 2026-11-25 (Studio Reviewer, approved by Soumodeep): styles split out of the brand sheet; added `kinetic-story`,
  `editorial`, `open` and the template.
- 2026-11-25 (Studio Reviewer, approved by Soumodeep): added `broll-montage` (draft) from the second clip_01
  reference (`references/broll_montage_clip01/`).
- 2026-11-25 (Studio Reviewer, approved by Soumodeep): style isolation: `EFFECTS.md` catalogue, `effects:`
  whitelist in every style header, read-only-the-chosen-style rule, QA check #16.
- 2026-11-25 (Studio Reviewer, approved by Soumodeep): added `explainer` (draft) from the Ishan Sharma Short
  (`references/ishan_sharma_SN1pPQg-5PU/`).
- 2026-11-26 (Soumodeep via Studio Reviewer): `kinetic-story` is the **default** for `auto` / no style; rewritten
  from bake-off run_2 + its rebuild `clip01-short-v1` v4; reference `references/run2_clip01/`.
- 2026-11-28 (Soumodeep via Studio Reviewer): `explainer` is the **default** for `auto` / no style, everywhere; the
  editor no longer picks another style on its own. `kinetic-story` is unchanged and used only when a brief names it.
- 2026-11-28 (Soumodeep via Studio Reviewer): `calm-teacher`, `editorial` and `broll-montage` removed with their references
  (`ali_abdaal_HI_QPwLlGw`, `editorial_exp04`, `broll_montage_clip01`, `grok_clip01`), see ADR-0013. Kept: `explainer`
  (default), `kinetic-story` (not touched), `open`.
