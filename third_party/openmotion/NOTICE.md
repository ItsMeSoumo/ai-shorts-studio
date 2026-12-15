# OpenMotion: third-party notice

Parts of this repository are adapted from **OpenMotion** (https://github.com/nexu-io/openmotion), commit
`34df9b1aeae201c127ce2f7a1db3f42deed486aa`, read on 2026-11-29. OpenMotion is licensed under the
Apache License 2.0; the full text is in `LICENSE` next to this file.

## What was used and how it was changed

| Our file | OpenMotion source | Change |
|---|---|---|
| `training/design/director.md` | `skills/openmotion-director/SKILL.md` | Chinese translated to English; links re-pointed |
| `training/design/action-script.md` | `skills/openmotion-director/references/action-script.md` | Chinese translated to English; links re-pointed |
| `training/design/motion-craft.md` | `skills/openmotion-director/references/motion-craft.md` | Chinese translated to English; links re-pointed |
| `training/design/motion-phrases.md` | `skills/openmotion-director/references/motion-phrases.md` | Chinese translated to English; links re-pointed |
| `training/design/examples.md` | `skills/openmotion-director/references/examples.md` | Chinese translated to English; links re-pointed |
| `training/design/review.md` | `skills/openmotion-production/references/review.md` | Chinese translated to English; links re-pointed |
| `training/design/typography.md` | `skills/openmotion-production/references/typography.md` | Already English; links re-pointed |
| `training/design/decisions.md` | `skills/openmotion-production/references/decisions.md` | Chinese translated to English; links re-pointed |
| `training/design/sound-narrative.md` | `skills/openmotion-director/references/sound-narrative.md` | Chinese translated to English; links re-pointed |
| `training/design/sound.md` | `skills/openmotion-production/references/sound.md` | Chinese translated to English; links re-pointed |
| `training/design/native.md` | `skills/openmotion-production/references/native.md` | Already English; links re-pointed |
| `training/design/verification.md` | `skills/openmotion-production/references/verification.md` | Already English; links re-pointed |
| `training/design/production.md` | `skills/openmotion-production/references/production.md` | Already English; links re-pointed |
| `training/design/portable-project.md` | `skills/openmotion-production/references/portable-project.md` | Already English; unchanged |

Every adapted file starts with a note naming its source and the change, as Apache-2.0 section 4(b) requires.
Translations are ours and may contain errors; the source text governs its meaning.

## Verbatim copies of the skills (unmodified)

Copied byte for byte from the same commit (SHA-256 of every file checked against the source on 2026-11-29). Not
translated and not changed; English versions of the guidance live in `training/design/`.

| Our folder | OpenMotion source | Licence |
|---|---|---|
| `skills/openmotion/`, `skills/openmotion-design/`, `skills/openmotion-director/`, `skills/openmotion-media/`, `skills/openmotion-production/`, `skills/openmotion-recreate/`, `skills/openmotion-template-to-video/`, `skills/openmotion-video-to-template/` | `skills/<same name>/` | Apache-2.0 (`LICENSE` in this folder) |
| `skills/openmotion-game/` | `skills/openmotion-game/` | Apache-2.0; parts MIT, Higgsfield AI (`skills/openmotion-game/LICENSE-HIGGSFIELD`) |
| `design-skills/huashu-art-motion/` | `library/design/skills/huashu-art-motion/` | MIT, alchaincyf (its `LICENSE`) |
| `design-skills/review-animations/` | `library/design/skills/review-animations/` | MIT, Matt Pocock (its `LICENSE`) |
| `design-skills/ui-animation/` | `library/design/skills/ui-animation/` | MIT, Matthew Blode (its `LICENSE`) |
| `design-skills/motion-lab/` | `library/design/skills/motion-lab/` | MIT, yangxu128 and Motion.Lab contributors (its `LICENSE`) |
| `design-skills/gsap-core/`, `gsap-frameworks/`, `gsap-performance/`, `gsap-plugins/`, `gsap-react/`, `gsap-scrolltrigger/`, `gsap-timeline/`, `gsap-utils/` | `library/design/skills/<same name>/` | MIT, GreenSock (each `LICENSE`) |
| `design-skills/motion-design/`, `frame-data-chart-nyt/`, `frame-flowchart-sticky/` | `library/design/skills/<same name>/` | Apache-2.0, Open Design (`design-skills/LICENSE-open-design`, `design-skills/NOTICE-open-design.md`) |

Scripts inside these folders (`.py`, `.mjs`, `.js`) are kept as upstream wrote them; they are reference material and
are not run by this studio, not linted (`pyproject.toml` excludes `third_party`) and not imported.

## Not used
OpenMotion's application code, Studio, MCP server, account connector, media generation, game and design-studio
skills, templates and bundled assets are not included. Third-party works inside OpenMotion keep their own licences.

## Why
ADR-0015 (`docs/adr/0015-free-hand-scenes-openmotion-way.md`).
