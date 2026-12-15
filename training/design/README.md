# Design guidance (from OpenMotion)

How the editor plans, designs and reviews each scene when it designs freely (ADR-0015). These files are English
translations of OpenMotion's director and review guidance, kept as close to the source as possible; licence and
change record in `third_party/openmotion/NOTICE.md`.

| File | Read it for |
|---|---|
| `director.md` | The overall way to plan and make an original motion video, from creative judgment to delivery |
| `action-script.md` | How to write the per-scene decision record (intent, expression, timing, context, verification) |
| `motion-craft.md` | Turning "premium, dynamic, smooth" into visible choreography |
| `motion-phrases.md` | Good and weak motion phrases, by contrast |
| `examples.md` | Good and bad examples, with the reason for each decision |
| `typography.md` | Choosing faces and hierarchy from the real words, and checking readability on a phone |
| `review.md` | The review rubric, the "slide-deck feel" diagnosis, symptom-to-fix table and issue record |
| `decisions.md` | Turning the director's judgment into material, time and state; rough cut and fix loop |
| `native.md` | Writing the native HyperFrames project (composition contract, GSAP timelines, media clips) |
| `production.md` | Running the production: runtime rules and final video delivery |
| `verification.md` | Technical and media verification before delivery |
| `portable-project.md` | Keeping the project self-contained and portable |
| `sound-narrative.md` | Deciding what sound should do before choosing it |
| `sound.md` | Sound execution, sound-picture anchors, voice-over and captions |

**Our own references (material, not templates).** `motion-tokens.md`: timings measured frame by frame on 15
reference clips (word pop, card entrance, stagger, arrows, count-up, camera moves). `assets/icons/lucide/`: one
licensed icon set (60 icons, ISC/MIT) for drawings in your scenes.

**Full upstream skills (verbatim, not translated).** All nine OpenMotion skills and fifteen design-library skills
(huashu-art-motion with its explainer grammars and art-style recipes, motion-design, NYT data charts, sticky
flowcharts, review-animations, the GSAP skills, ui-animation, motion-lab) are copied unchanged in
`third_party/openmotion/skills/` and `third_party/openmotion/design-skills/`. English versions are added here over time.

**Engine guide.** OpenMotion's "pinned engine guide" is HyperFrames' own authoring guide, shipped with the installed
HyperFrames CLI (Apache-2.0). In the studio container read it at
`/opt/vendor/node_modules/hyperframes/dist/skills/hyperframes/SKILL.md` and its `references/`; on the laptop it is
under the HyperFrames package's `dist/skills/hyperframes/`. Do not copy it into the repo; it must match the pinned CLI.

The source was written for OpenMotion's own tools (Studio, MCP, media generation). Where a file names those tools,
read it as the guidance's intent; in this studio the prep, checks and render use our tools (ADR-0012, ADR-0015).
Links marked "(OpenMotion ..., not ported)" point to source files we did not copy.
