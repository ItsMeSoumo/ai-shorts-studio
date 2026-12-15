> Translated from OpenMotion `skills/openmotion-director/references/action-script.md` (github.com/nexu-io/openmotion,
> commit `34df9b1`, Apache-2.0, see `third_party/openmotion/`). Changed: Chinese text translated to English, links
> re-pointed to this folder. Content otherwise unchanged (ADR-0015).

# Action script: decision record, expanded as needed

## Reading guide

- Ordinary creation: read "Minimum record" and "Time conventions".
- Complex motion or a handoff: read the matching "Expansion modules".
- Need a format you can edit directly: use the "Copyable worksheet" and delete what does not apply.
- Need to understand the level of detail: see the two filled-in examples at the end; more ways to express things are in [Good and bad examples](examples.md).

## Limits of the template

The script should reduce ambiguity in execution; it does not replace the director's judgment. What is required is being able to answer the relevant decision questions, not filling fixed fields. A simple shot can be a few sentences; a complex passage can use a timetable, an object-state table or YAML. Do not output whole empty tables, and do not require a record for every frame.

Decide the content and the method of expression first, then pick fields. Do not invent clicks, cursors, flying objects or seamless transitions just because there are "trigger" or "handoff object" fields. Multi-shot, single-shot, fixed-camera and non-linear narratives are all compatible.

## Minimum record: every passage with its own job answers these questions

| Decision | What to make clear | Acceptable shorthand |
| --- | --- | --- |
| Intent and basis | What the viewer should understand, feel or notice; when facts are involved, what the basis is | "Feel quiet and precise; no claim of better performance" |
| Visible / audible expression | What really happens; how the change develops understanding, expectation or feeling, not just elements entering | "A beam of light sweeps the shell, revealing the seam; camera does not move" |
| Time organisation | Rough duration or event anchors; what comes before, overlaps, pauses; what must be read clearly | "Model name appears only after the seam is revealed, stays until read" |
| Context relation | How it picks up from or cuts off the segments before and after; can be omitted for a single segment | "Shape echo, then a hard cut; do not fake the same space" |
| Verification | Which passage to watch and what to observe to know the design works | "At normal speed the material change is visible, the text is not covered by the light sweep" |

Key expressions can be checked with "at first the viewer sees / expects what -> what actually happens -> so they understand / feel what"; this is not a mandatory three-part time structure. For a product feature, note whether the motion shows actual behaviour or a conceptual explanation. Do not turn this question into a fixed chaos-to-order, click-to-result or before-and-after routine.

Add object identity, exact coordinates and easing only when there is relevant ambiguity. Rules shared by the whole film are recorded once; shots record only exceptions.

For strong motion, write the key event in enough detail to tell two different viewing results apart: what can be seen at first, which relation of the subject changes, the moment the change is clearest, and how it finally settles or exits. When "flips open", "unfolds in turn" or "camera pulls back" are still ambiguous, add the axis of rotation and the exit direction, the split between real occlusion and independent cropping, or the order of subject action and camera change. Expand only the decisions that affect implementation and feel; do not force every action into the same phase or parameter table.

## Whole-film record

When visual language is selected or changed, record the subject-specific materials and consequential text roles, faces/weights and mixed-language treatment in the existing creative record. Reuse confirmed brand/template decisions; scenes record exceptions only.

Record the following, as far as relevant to this task, in short prose or tables:

- Brief: audience, priority of information, duration / aspect ratio, brand, sound, constraints on facts and material.
- Creative line: why this kind of motion expression is used, and how it relates to the material.
- Time structure: purpose of each segment, expected range or events, information density and changes in energy. It can be constant, abrupt, cyclic or progressive; a climax curve is not required.
- Motion language: the character of the motion and why it was chosen; how the main attention is distributed; what stays stable. Parameter ranges can be set after the prototype.
- Material and risk: real interface, conceptual illustration, placeholder content, technical capabilities still to be verified.

Segments in the whole-film overview need not be equal in length; "opening - pain point - feature - result - CTA" is only one possible structure, not a default header.

## Time conventions

1. In one record, state clearly whether you use whole-film time or segment-local time. If you mix them, write the offset. Event anchors also work, for example `when the narration says "find"`.
2. In planning, use ranges, relative relations or anchors; in implementation, bind to the actual material, timeline and frame rate. Do not use false millisecond precision early to hide a decision that has not been made.
3. Distinguish action time, reading time and deliberate stillness; text finishing its entrance does not mean it has been read. Verify by language, word count, font size, screen size and viewing environment; do not apply a fixed reading formula.
4. Use `with / after / before / overlap / at` or natural language to state key relations. Sequence and overlap can both hold; if the viewer must see cause and effect clearly, do not overlap too much just to be "smoother".
5. When several actions happen at once, state how attention is distributed. A parallel comparison may need two equally important objects; do not mechanically force a single subject.
6. When using music beats, map them to frames by the original beat index, to avoid accumulating rounding errors. Not every action has to hit a beat; content and understanding can come first.

## Expansion modules: pick only what you need

### A. Objects, states and space

For aggregation, disassembly, morphing, product operation, diagrams or tracking across shots.

| Object ID | Information role / source | Key states | Space or layer | What must be kept |
| --- | --- | --- | --- | --- |
| Custom | Subject, comparison, background, etc. | Initial / middle / end as needed | Local or screen coordinates, occlusion | Identity, content, proportion, etc. |

When the layout is not set, use normalised coordinates or relative relations; add exact values after the layout is set. When morphing is needed, write the corresponding points, the split between container and content, the masks and the parts that may not deform. Say clearly what may be exaggerated and what must stay accurate; deforming a brand mark follows this job's creative authorisation, and real product text and data may not be changed into a wrong meaning.

### B. Motion events

For several actions working together, repeated rhythm or a precise product demo. The number of event rows is decided by the actions.

| Range / trigger | Object and change | Path or manner of change | Relation to other actions | Gaze / sound | Observation point |
| --- | --- | --- | --- | --- | --- |
| Custom | From what to what | Specify only if needed | Before, overlap, sync, etc. | Attract, hold or shift attention | Visible success condition |

Add phases such as start, acceleration, contact, rebound, settle as needed; not every action needs a full physical performance. Sound supports cause and effect or emotion; there is no requirement to add a sound effect for every movement.

### C. Camera and composition

For push, pull, pan, tilt, changes of shot size, parallax, 3D or re-framing.

- What the camera and the objects each move, and what the movement is meant to reveal.
- Start and end shot size, focus, where the eye lands; add path and perspective when needed.
- What stays stable for reading, what deliberately leaves frame or is occluded.
- A fixed camera needs no invented camera move; when stressing a before-and-after comparison, keeping the composition may work better.

### D. Shot handoff

Reuse the "context relation" record; at important joins add only the one or two sentences not yet clear: what the last focus of attention in the previous segment is, what the next segment must establish first, whether the two continue, contrast or clearly cut, and how the viewer keeps up. Important joins include places where the viewing focus changes significantly, where object identity is easy to confuse, or where problems have already appeared; write a repeated relation once for the whole film and expand only exceptions; do not invent a mandatory table. Keep the identity of real and conceptual material clear; do not use a seamless effect to fake a continuous operation.

For cut points that affect understanding or rhythm, write in the same record the last effective state of the previous shot, the first followable state of the next shot, and which layer of sound crosses the cut or why it stops here. An example: the score stays in place, the background changes first, then the number on the left updates, and the music continues the same phrase. Silent works only need to write the picture handoff.

Write the content relation first, then choose the mechanism. The following are options, not an exhaustive list:

| Chosen mechanism | What to record | What not to force |
| --- | --- | --- |
| Same object continues / container expands | Object identity, join boundary, content and mask, layer, whether it is the same instance | Seamless whole film, always cutting in motion |
| Action match | Cut point, visible direction, speed / phase relation, where attention lands | All shots on the same axis and direction |
| Composition or shape match | Which visual relations echo, which content is replaced | Invented physical continuity |
| Hard cut / jump cut | Reason for the turn, cut point, focus before and after, whether understanding is interrupted | Handoff object, displacement or tweening |
| Fade / dissolve | The time or emotional relation expressed, overlap range, legibility of text and subject | A mechanical ban on fades |
| Sound connection | Audio source, range crossing the boundary, picture cut point, check for conflicting information | A visual transition at the same time |
| Single shot developing continuously | How the internal state advances, where re-focusing is needed | Shot boundaries split out for the template's sake |

If you choose same-object continuity, record the geometry and appearance before and after the join; if you choose a motion match, also record speed. Do not apply continuity's numeric requirements to a deliberate jump cut.

If you choose a mask, wipe or object expansion that "covers the previous scene", check what the uncovered area actually shows: whether the old scene ended too early, or whether the new scene's bottom layer covered the old scene first. When the old content exits is decided by the chosen handoff intent, not by the component's default end. Hard cuts, fade-out/fade-in and deliberate empty beats do not fall under this constraint; a hard cut can also land directly on a clear next composition.

### E. Text, data and sound

- Text: exact copy, semantic stress, units of splitting, final reading state; text itself may be the main action.
- Data: values and source, basis of comparison, axes / units, whether a morph misleads; a motion reveal may not change the meaning of proportions.
- Sound: use a real, available audio track, a temporary rhythm, or silence; judge separately whether voice-over and captions are needed, and avoid stacking duplicate captions on large display type already performed in sync. When captions are on, bind real timing and preset styles per voice-over and editable caption coordination (OpenMotion `sound.md`, not ported); re-verify related timing after the final audio track changes.
- When the user did not ask for it, do not force voice-over, captions, music or sound effects just to fill the table.

When sound needs to take part in the narrative or be redesigned, first decide segment relations, motion feedback, primary and secondary elements and silence per sound narrative (OpenMotion `sound-narrative.md`, not ported), then fill in the time anchors below. An alignment table cannot replace a sound plan.

#### Sound-picture anchors: use when sound has a job

Apply the shared sound execution and actual time anchors (OpenMotion `sound.md`, not ported); record the chosen relations in this script; do not copy a separate anchor specification.

### F. Implementation handoff

Record the engine, project version, aspect ratio / frame rate, material location, locatable object names, and the conversion between local and global time. Describe only the APIs actually used.

When motion and audio in several places must change duration together, reuse the host's event labels or shared time data to reduce repeated time constants; simple events need no extra file.

Complex joins can use local object mapping or a shared container; do not prescribe code architecture first. When the technology does not support the original plan, compare the alternative expression with the least impact; important differences must be stated.

## Copyable worksheet

The following is a starting point for editing, not a strict schema. Delete irrelevant items; short prose is allowed instead.

```yaml
segment: custom name
intent: what the viewer understands or feels
evidence: fill in the basis when facts are involved; mark conceptual expression
time: whole-film range / local duration / event anchor, with the time basis stated
expression: the actual change and the understanding / feeling it brings; not only the entrance style
timing: key order, overlap, pauses and reading arrangement
context: relation to the content before and after; omit when there are no neighbouring segments
observe: what to check during actual playback

# Add the modules below only when relevant; do not keep empty fields
objects: object identity, key states, space and invariants
events: key motion events, not frame by frame
camera: camera / shot-size change and its purpose
handoff: states and timing the chosen connection mechanism needs
text_audio: exact copy, sound events and timing, the matching visual event and phase; the reason for a deliberate off-beat
implementation: material and tool constraints, parameters still to be decided
```

## Filled-in example 1: product behaviour, using the motion and handoff modules

Intent: let the viewer understand the classification relation; this is a concept animation, and the real feature is proved in the product interface afterwards.
Time: local 0-6 s, only a draft to be verified.
Objects: `files` keep their identity; `groups` are classification containers; `selected_group` persists afterwards.

| Local time | Visible change | Relation and observation point |
| --- | --- | --- |
| 0-0.7 s | The basis of classification appears; scattered files start to group | Establish the basis first; must not look like random snapping |
| 0.5-2.6 s | Several groups of files move in batches to their containers | Paths and start times may differ; need not be all at once or all in sequence |
| 2.3-3.2 s | Finished groups close up; the last group keeps settling | Primary and secondary change with completion; no extra uniform bounce |
| 3.2-4.6 s | The result is stable; short copy explains the basis of classification | Confirm it is read clearly in actual playback; duration may be adjusted |
| 4.6-6 s | The selected folder expands and leads into the next segment's real interface | Continuous boundary; no ghosting of old and new containers |

Handoff: continue the visual identity of `selected_group`. At the join, record its actual boundary, colour, corner radius and mask; the inner interface appearing may not cover text that still needs reading. There is no need to prescribe a motion direction for the whole film here.
Review: can the classification be understood? Is there reading time for the result? Does the join jump? These actions suit only this task and are not a general event table.

## Filled-in example 2: contemplative brand film, without the object handoff module

Intent: show the precision and quiet of the earphone shell, without presenting unproven sound-quality figures.
Expression: fixed close-up; a grazing light slowly passes over real shell footage, revealing the seam; camera and model name stay stable. If there is only a flat photo, first verify whether a lighting change can be made believably; do not fake a 3D structure.
Time: decide when the model name appears from the moment the seam is clearly seen; then keep enough reading time. Sound can be absent, decided by the brief.
Connection: after the material detail ends, hard cut straight to the whole silhouette, using the change of scale to create release; add no flying object or container expansion.
Observe: does the stillness make the material detail the centre of attention? Is the lighting change natural? After the hard cut, can the same product be recognised?

This is a complete action script; it does not fail for lacking a timetable, a causal click or a matched speed.
