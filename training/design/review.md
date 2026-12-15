> Translated from OpenMotion `skills/openmotion-production/references/review.md` (github.com/nexu-io/openmotion,
> commit `34df9b1`, Apache-2.0, see `third_party/openmotion/`). Changed: Chinese text translated to English, links
> re-pointed to this folder. Content otherwise unchanged (ADR-0015).

# Motion review: verify by intent, not by counting effects

## Evidence and scope of the check

First confirm the current version, viewing specs, the actual video / preview, and known placeholder material. Watch the affected clips at normal speed; slow down and sample frames when needed. A frame sequence can check states, composition and joins; on its own it cannot prove natural rhythm, sound sync or smooth playback.

A full-film delivery needs the current version played through completely; a local change first checks the changed range and the neighbouring joins, and unrelated parts are not re-checked in full again and again. If you lack the ability to watch, state clearly that only a technical check or a frame check was done; you may not claim a motion review was completed.

## Core judgments

| Dimension | What to observe | Typical problems | Not a failure reason on its own |
| --- | --- | --- | --- |
| Expression and fact | Whether motion / editing / stillness supports the information or feeling; whether product behaviour is accurate | Gorgeous animation but the selling point does not hold; invented operations | No feature demo, no causal action |
| Visual appeal | Whether material texture, colour area / light-dark, letterform weight and composition create the impact and memorability the brief needs | A concept product looks like a placeholder illustration; bright colours with a messy hierarchy; complex wireframes stealing focus from the subject | 2D, few colours, a dark tone or minimalism itself |
| Motion organisation | Whether there is designed development, contrast, performance or accent over time | Only uniform entrances, then waiting for the page to change | Long shots, a quiet picture, mainly text |
| Attention and composition | Whether key changes can be found and followed; whether comparison relations are clear | Several things compete for the eye, the subject is lost, reading is interrupted by motion | Two equally important objects, a fixed camera |
| Rhythm and readability | Whether information density, motion, sound and pauses suit each other | Meaningless waits, the same beat throughout, results not readable | Slow, sequential execution, not hitting the music beats |
| Segment relations | Whether the chosen continuity or break holds; whether joins jump unexpectedly | The same object suddenly changes position, conflicting directions, a turn hard to understand | Hard cuts, fades, not seamless |
| Motion quality | Whether path, acceleration/deceleration, contact and deformation fit this film's motion logic | Unintended mechanical constant speed, floating, cheap bounces, jitter | Constant speed, elasticity, exaggeration themselves |
| Sound and picture | When there is sound, whether it helps rhythm, understanding or emotion | Sound effects misplaced, music covering the voice, picture misleading the narration | Silence, not giving every action a sound effect |
| Technical and delivery | Whether material, crop, fonts, frame edges, audio and export are correct | Black frames, missing images, font substitution, preview and export differ | Passing technical checks does not mean the creative dimensions above pass |

Judge visual appeal and motion organisation separately: a beautiful picture does not automatically prove dynamism, and a moving subject does not automatically prove it looks good. If the main motion comes only from auxiliary symbols, check whether the main content, space or performance still provides enough viewing value; valuable character performance and fixed composition can be kept. Record the user's viewing feedback and frame-sequence review separately; the latter cannot override feedback on the actual experience over time.

Use "holds / needs change / unverified", with evidence. Without a real scoring baseline, do not give a false overall score or an automatic pass threshold.

First compare with the motion intensity and reference the user asked for: when the user asks for strong motion, a film lacking motion choreography cannot pass just on "stillness can also be intentional"; when the user asks for quiet, you may not impose effects for "not enough motion". In both cases, point out the viewing benefit that the actual time organisation brings.

When the brief stresses cool and a vivid memorable point, point out the visual event most worth watching in the actual clip, and how it differs from ordinary content display. Then check whether the other passages of the film set it up, develop it or form an effective contrast, or whether there is only one highlight and the rest still waits for the page to turn. If the middle and late parts rely on subject performance as the attraction, the prototype should cover that performance and its landing; if they carry reading or the ending, check their contrast job in the whole film. Do not assume the rest holds just because the opening passed, and do not force every segment to create another climax. If the memorable point can only be summarised as "smooth, lots of particles, 3D", go back to the material and the idea; not all passages need the same intensity, and do not score by the number of visual events.

## Typography complaints

For a font or typesetting complaint, follow [Typography](typography.md#diagnose-a-typography-complaint): resource → hierarchy/reading → content fit. Check the affected frame and its actual reading window. Name the observed impact and compare the relevant correction in the existing issue record.

## Diagnosing a slide-deck ("PPT") feel

When you see a page-by-page presentation feel, locate it at the most likely level; you need not go through all of them every time:

1. **Expression**: is there only a static list of selling points? Can actual operation, change of relations, text rhythm, editing or visual performance carry the important information? Change the unit of expression first.
2. **Structure**: is there a repeated cycle of full layout, uniform entrance, stillness, clear? Check whether the repetition comes from the content or from the convenience of the scene component.
3. **Attention and connection**: does every shot change make the viewer search for the subject again? Was there no continuity where it should continue, or did it actually need a clear break?
4. **Time**: is the action too long, the reading too short, or do shot lengths and energy lack contrast? Do not speed everything up uniformly.
5. **Detail**: once the structure holds, then change path, easing, delay, blur, sound or secondary motion.

Distinguish clearly between **presenting an action** and **developing an expression**: pushing into a screenshot can reveal a key area, but if it has no readable new detail, no change of relation, and builds no rhythm or emotion, motion narrative cannot be judged as holding on the camera move alone. Fewer cards, object continuity and fewer cuts are not independent quality indicators either.

For product selling points, check whether the evidence the action actually shows is enough to support the copy; "a parameter was changed" and "the result changed because of it" are different information. Without real operation footage, an accurate and labelled concept demo can be used; it may not pretend to be a screen recording. For brand or text films, check how perception, expectation and accent develop; do not force a feature demo.

"Keeping only the key still frames, is expression lost?" is a helper question. Even if no information is lost, rhythm, emotion and visual musicality may be the main value of the work; do not reject a text film or a brand film on this basis.

## Symptom to fix

| Visible symptom | Check to tell apart | Fix to try |
| --- | --- | --- |
| Every shot looks like the same page with new copy | See whether layout, main action and time structure all repeat | Re-choose shot size, unit of expression or editing method by content; keep it if the series repetition is intended |
| Lots of animation but hard to understand | At normal speed, point out what object and information the viewer should watch | Reduce competing motion, keep stable anchors, or make the parallel comparison clearer |
| "Too slow" | Time separately: movement, reading, waiting with no information | Shorten ineffective waits or moves, keep understanding time; do not speed up the whole film |
| The subject is unfolding, but you only feel the whole group scaling / rotating | Look at the screen share, occlusion and camera speed at the moment of the key local change | Leave a recognisable window, then adjust the camera or local relay; not just increase stagger delay |
| Text already read gets cut by unrelated components | See whether the text path and the foreground exit compete for the same area | Clear the path first and then continue the line, or change the order of text movement; keep the planned reveal; do not just raise the text layer every time |
| The transition jumps | Check the actual state on both sides of the join and the chosen handoff mechanism | For a continuous object align the geometry; for a motion match then check speed; for a deliberate jump cut check that the expression is clear |
| Looks like a cheap template | Check whether bounces, floating and uniform slide-ins are applied without reason | Rewrite the motion logic by object and brand; not simply swap in another set of presets |
| Looks busy but has no product evidence | Look at concept animation and real features separately | Add a real demo or narrow the copy claim; do not cover a factual gap with effects |

## Sound-picture check

Keep the confirmed sound job and check per sound execution and checking (OpenMotion `sound.md`, not ported): does it build segment relations, support important changes, leave room for understanding; or is the same music layer spread from start to end, then the same cue given to every motion? Repetition and continuity are not problems in themselves; judge whether they fit this film. Watch for loudness differences when comparing; choose sound-on, muted or separate-track checks according to the question.

With music / sound effects, check the sound anchors in the script that carry a job: whether the real event in the track, the final film time and the perceptual focus of the visual event correspond; judge deliberate off-beats by intent. Focus on hearing and watching the whole short phrase nearby, not just the one frame that happens to coincide.

If there are no anchors and key turns are unrelated to the music, first judge whether the music deliberately provides a continuous atmosphere, or rhythm design was missed. When the user clearly asks for hitting the beat, show concrete evidence of correspondence; a consistent track, a known BPM or normal playback cannot replace it. Do not sacrifice reading of the copy or fake musical accents to improve beat hits, and do not quantise all motion starts to the same beat.

### Check whether sound and picture cross the cut together

In the current film, play the effective states on both sides of a key cut at original speed. See whether the viewer can keep following the original subject, or immediately understand the new focus of attention. For works with sound, listen at the same time whether the beat, phrase, voice or ambience continues or deliberately breaks per the script. If the old focus disappears, the new focus is slow to be established, and the sound also leaves at the same time, locate that gap. When sound and picture problems are hard to separate, first watch the picture muted, or listen to the music alone to check restarts, cut tails and gaps, then return to the film with sound. Record neighbouring frames, audio timing and actual watching/listening evidence separately. When you cannot listen, mark the listening experience unverified.

## Checks against scripts becoming alike

Compare within this film, and with the user's existing series or references (if available):

- With the product name removed, is the motion still the same flow that could be applied to any product? If so, does this match the user's need for a series template?
- Are the number, order and duration of shots and the arc of motion decided by the content? Which are just copied from examples?
- Was a click invented to fill `trigger`, a handoff object forced in to fill `handoff`, or a climax made up to fill an energy curve? Delete meaningless fields and motions.
- Are different types of tasks all forced into "chaos - converge - unfold interface"? This structure is not the default narrative of this Skill.
- If brand language is deliberately unified, are different motion jobs still arranged according to content? Consistency itself is not a failure.
- If a motion that worked was changed just to "be different from the last one", withdraw the change that brings no benefit.

There is no required number of changes, motion coverage, number of transition types or distribution of shot lengths.

## Issue record and fix loop

Record only actionable issues; each uses the following information, in any format:

```text
Location / version:
Observation: what actually happens in the picture or sound.
Impact: why it harms this expression, viewing or delivery.
Cause candidates: separate from the observation; write the smallest distinguishing check if needed.
Change: which object, event, shot or time relation to change, concretely.
Verification: which range to re-watch and what to observe; status pass / still has a problem / unverified.
```

Handle first: factual and key-understanding problems, and delivery blockers such as failure to play; next, main arrangement and rhythm problems; last, non-essential polish. A fix may involve both code and the script; do not assume adding to the prompt solves it.

Each round, first handle the few issues with the biggest impact, verify, then decide whether to continue. When the same problem keeps coming back without new evidence, do not keep changing parameters; go back to check the assumption or the tool limit, and state the concrete gap. Stop once the requirement is met and the necessary checks pass.

## Comparison with references for strong-motion goals

Check against motion expression references: the content's own development, the time shape of key motions, handoffs of attention, contrast between segments and visual finish. A reference having cards / hard cuts does not automatically make it poor; this film having no cards / using seamless transitions does not automatically make it pass. Judge by task and spec, record improvements and regressions, and do not infer a reproducible process from an author's "made in one go" claim.

Check cross-shot problems with a window that contains the effective states before and after. Clearing early when the intent was to cover is a locatable deviation; judge a deliberate empty beat by its expression. Quality statements must distinguish actual frame observation, motion viewing at normal speed, audio timing checks and listening; leave blank any perceptual ability you do not have.
