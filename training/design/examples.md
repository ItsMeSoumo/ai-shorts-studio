> Translated from OpenMotion `skills/openmotion-director/references/examples.md` (github.com/nexu-io/openmotion,
> commit `34df9b1`, Apache-2.0, see `third_party/openmotion/`). Changed: Chinese text translated to English, links
> re-pointed to this folder. Content otherwise unchanged (ADR-0015).

# Good and bad examples: learn the reasons for decisions, do not copy the order of events

Pick one example that fits the current problem. Whether a counter-example is a problem depends on its mismatch with the brief; the techniques used in it are not banned in themselves. Good examples show possible solutions and are not guaranteed to fit other content.

## 1. Automatic sorting: driven by information relations

**Brief**: let the viewer understand how files are grouped by attribute, then show the real product.

**Not suitable**: the title "smart sorting" slides in, three cards pop in one by one, each states one benefit, they hold, then the whole screen fades out.

**Why**: neither the basis of classification nor the result is shown. The entrance motion is unrelated to the product value and could be reused with any feature title.

**Workable plan A**: reveal the basis of classification first, files settle into their groups; finished groups close up first, the last group becomes the centre of attention; the selected folder expands into the real interface. Sorting is expressed through object identity and state change.

**Equally workable plan B**: keep the real interface fixed, present before and after results with one readable operation, and use a hard cut to enlarge the key difference if needed. With no files flying, it still forms a clear development over time.

**Observe**: can the grouping logic be understood? Does the real product support the behaviour shown? A continuous transition earns no special credit.

## 2. Restrained brand: driven by material and pauses

**Brief**: an earphone brand film expressing quiet and precision; the material is product close-ups.

**Not suitable**: because "it must not be still", the product keeps floating up and down, the camera keeps pushing in, the text scales as if breathing.

**Why**: continuous motion destroys viewing of details and clashes with the restrained character; the amount of motion replaces design.

**Workable plan**: fixed close-up; a change of light or focus reveals the seam; the model name appears stably; after the material is seen clearly, hard cut to the whole silhouette, using scale and pause to create contrast. The light / focus change must be really supported by material and tools.

**Observe**: is the material the centre of attention? Does the pause carry viewing rather than empty waiting? If the material is expressive enough, longer stillness can be kept.

**Do not generalise**: not every brand film should be slow, have few shots, hard cuts or a fixed camera.

## 3. Text rhythm: driven by language and sound

**Brief**: a short event teaser, text is the subject, the tone is punchy, a usable audio track exists.

**Not suitable**: every sentence fades in letter by letter, waits uniformly, then fades out letter by letter; or all words rotate and bounce at once.

**Why**: the former flattens the stress of the language; the latter makes reading and the visual centre of gravity go out of control.

**Workable plan**: ordinary words keep their position, the key verb is suddenly replaced; one clear size jump forms the stress; after a short pause, hard cut to the date. Decide from meaning and sound where to sync and where to leave space; not every word must hit a beat.

**Observe**: with sound off, can the necessary information still be read? With sound, does the stress hold? Does the deadline get stable reading time?

**Do not generalise**: word replacement and jump cuts are not more advanced than object morphs, and text films are not required to be fast.

## 4. Data explanation: driven by the basis of comparison

**Brief**: explain the difference between two sets of values without exaggerating the effect.

**Not suitable**: axes scale with the camera, bars bounce from random heights, numbers roll at high speed; the difference looks large but the basis changes.

**Why**: the motion damages the accuracy of comparison; it is not a speed or transition problem.

**Workable plan**: fix the axes and scale, reveal the two sets in the order of explanation; then show the difference range, keeping the necessary values still. You can also reveal both sets at once to support direct comparison; the order is decided by the narrative.

**Observe**: is the basis stable? Can the values be read? Does the reveal order help understanding rather than create a false cause and effect?

**Do not generalise**: a fixed camera is not required for every chart; geographic relations or high-dimensional space may need camera moves.

## 5. Live-action montage: driven by editing

**Brief**: show that the same product fits different usage scenes; real footage exists.

**Not suitable**: every live-action clip is shrunk into the same card, then the same wipe transition is used; the footage's action is only background.

**Why**: the external template overpowers the material's own performance, and the uniform packaging flattens scene relations.

**Workable plan**: connect footage by action, gaze or sound; action-match in some places, hard cut clearly when the environment changes. Allow dissolves where emotional continuity is needed; do not fake physical space for more continuity.

**Observe**: are the different scenes easy to recognise? Does the edit keep action and emotion? Does the sound connection mislead about events in the picture?

**Do not generalise**: this Skill sets no minimum number of transition types and no upper limit on hard cuts.

## 6. Local fix: protect the existing expression

**Brief**: "The join from second 8 to second 10 jumps; fix only that, keep the overall style."

**Not suitable**: redo the brief and the whole film's action script, changing it into a flashier set of continuous transitions.

**Why**: it expands the scope, and the actual join was not checked first.

**Workable plan**: look at the actual geometry, opacity, layers and timing before and after the join; if the original intent was same-object continuity, fix the matched state; if the original intent was a jump cut, check whether the glitch actually comes from a wrong frame. Re-watch the changed range and neighbouring segments.

**Observe**: is the original idea kept? Is the jump really gone? Were parts the user did not authorise left unchanged?

## 7. The same content can have different acceptable expressions

To show "finding things is easier", you can use proof by a real operation, a diagram of changing relations, or text rhythm stressing the experience of finding. The choice depends on audience, material, duration and brand. Not every plan has equal evidence: without data you may not add a speed-multiplier claim; without real operation footage you may not pretend it is a recording.

Repetition is not automatically a failure. A series format, regional versions of the same template, or a reference the user specified can deliberately keep the structure; just make sure the content and timing fit, rather than forcing a style change to avoid sameness.

## 8. Editable product: from showing the entry point to showing the change

**Brief**: let the viewer understand the work can keep being edited; the existing material is only studio screenshots.

**Not suitable**: title "edit freely", the camera pushes into a code screenshot, then the video card and the project card sit side by side.

**Why**: it proves there is an edit entry point and two kinds of deliverable, but does not let the viewer see what change an edit causes. Even if the transitions are smooth, this selling point is still mainly announced by text.

**Workable direction**: with real operation footage, show one accurate, readable edit and its result; without it, clearly mark a concept demo, explain the editing relation with one concrete change in a work, then prove the entry point with a real screenshot. You can also juxtapose different versions by editing, or let the rewriting of the text carry the expression. The choice is decided by evidence, information and brand; a cursor click, timeline or left-right comparison is not required uniformly.

**Observe**: can the viewer say what was changed and what was kept? Is the identity of the illustration clear? Is "scaling a container" mistaken for "content changed"?

## 9. Sound and picture: key points meet, not motion spread evenly

**Not suitable**: the music is 120 BPM, so every title enters every half second; one transition starts on a drum hit, but the most obvious reveal lands after the sound has already decayed.

**Why**: the beat grid replaces meaning and perceptual focus; technically being at the same tempo is not the same as sound and picture corresponding.

**Workable direction**: first locate one real musical accent and let the key reveal complete or the semantic switch match it; leave reading time and let other motions unfold across beats. A deliberate delay can also build expectation, or a musical rest can hold a quiet picture. Do not force drum hits into works without a track or with pure ambience.

**Observe**: at normal speed, can this correspondence be felt? Which phase of the motion is stressed? If there is only timecode proof and no watching/listening, mark the experience unverified.

## Reference sources and choices

The following are public materials consulted when writing this Skill, not runtime dependencies; using this Skill needs no network or installation of these projects, and does not inherit their approvals, commercial services or execution requirements.

- [HyperFrames main Skill](https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes/SKILL.md): consulted for the division of creation, implementation and actual output checks; not bound to its engine and default flow.
- [HyperFrames motion.md](https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes/references/motion.md): consulted for designing and checking by motion job; fixed durations, transition types or hard-cut quotas are not inherited.
- [HyperFrames internal motion-doctrine](https://github.com/heygen-com/hyperframes/blob/main/.claude/skills/motion-doctrine/SKILL.md): consulted for handoff objects and state checks; same direction, same axis and cutting in motion apply only when the matching continuity style is chosen.
- [iart motion-art-direction](https://github.com/iart-ai/motion-design-skills/blob/main/skills/motion-art-direction/SKILL.md): consulted for motion hierarchy, restraint and brand judgment; a single curve, a single energy direction or a number of climaxes is not a general rule.
- [Remotion official Skill](https://github.com/remotion-dev/skills/blob/main/skills/remotion-best-practices/SKILL.md): consulted for reading implementation rules by task and preview checks; not loaded when Remotion is not used.

These are references for working method, not evidence that this Skill has been proven to improve film quality. Verify specific films with the [review criteria](review.md).
