> Translated from OpenMotion `skills/openmotion-production/references/decisions.md` (github.com/nexu-io/openmotion,
> commit `34df9b1`, Apache-2.0, see `third_party/openmotion/`). Changed: Chinese text translated to English, links
> re-pointed to this folder. Content otherwise unchanged (ADR-0015).

# Turn the director's judgment into material, time and state

For tasks about material working with motion, screenshots, recurrence across segments, multi-segment strong motion, or an existing problem of "presentation feel" or state rolling back. Reuse the action script and the review record; add no mandatory table. It keeps judgment and implementation consistent; it does not prescribe style, number of shots, speed or particular transitions.

## Let the material support the actual motion

Priority of material sources, ways of obtaining them and availability checks all use the shared material rules (OpenMotion `materials.md`, not ported); this page covers how material works with motion, time and state.

Choose material and implementation together around the key motion clips: first confirm which objects, states, viewpoints and occlusions the material lets you control, build the key change with actual material, then expand the rest. Subject consistency means consistency of design identity; it does not require every shot to reuse the same pose; derived states still need their identity and structure checked. Real structural motion needs matching layers/models, states or continuous video; when the material does not support it, change the expression and adjust the related arrangement and duration.

Verify the representation first at the most extreme chosen viewpoint and the largest scale: for letterforms / parts that must flip or unfold sideways, the front outline, cut-outs and thick edges must be continuous; stacked flat slices that look good from the front do not mean they still hold seen from the side. When spikes, interior faces or wrong cut-outs appear, check outline fill, side boundaries and projection, rather than only changing the easing. Prefer fixing the representation in the current medium; when necessary change to controllable material or another expression; do not make real 3D a requirement for every task.

## The material's job decides how it takes up time

Before using a material, make clear what it is carrying right now: factual evidence, a relation diagram, the main performance, reading content or atmosphere. A material can change jobs, but the new job must hold in the picture.

A screenshot can prove an interface exists; a crop can reveal a focus that was not visible before; switching between two screenshots can show two states. To claim "being edited" or "the result changes with the operation", the picture also needs traceable evidence of change. With only static screenshots, you can choose an accurate local rebuild, a clearly labelled concept diagram, obtain real operation footage, or narrow the claim; choose according to the actual tools and authorisation. Real evidence need not take over a whole feature chapter.

In the rough cut, look at what happens between the moment the screenshot's focus is recognised and the next effective change. If it neither adds readable information nor builds a deliberate expectation, emotion or rhythm, shorten it, re-edit the context or change the expressive material. You may not push in on a static picture for seven seconds just because seven seconds were planned for that selling point. Seven seconds here is only a failure example, not a duration threshold; a complex reading task may also need longer.

"Not showing screenshots" is not a goal in itself. If, without the screenshots, only a title, arbitrary dots or decorative drift remain, the expression is still not solved.

## Resolve conflicts between content, motion and duration before implementing

Even a detailed prompt can cram in more reading, operations and transitions than the film's length allows. Distinguish the claims the viewer must read clearly, content that appears briefly as evidence, and atmospheric detail that need not be identified one by one; leave enough time for the claims and key visual events first. Pushing in the next segment before the previous one has been read does not become readable just because each item has an animation; showing several blocks of text at once does not automatically save understanding time either.

Check the actual competition in the current script: when the text becomes stable, whether the eye is still following the subject, and when the result can be recognised. If the user gave a reading formula, check by it; for general creation judge by language, font size and viewing environment, and do not generalise an English reading formula into a threshold for every film. When you meet incompatible hard requirements, first state the concrete conflict and the smallest trade-off; where you may decide yourself, prefer reducing repeated explanations, compressing secondary lists or simplifying motion, rather than speeding up the whole thing. A BPM grid organises motion accents; it may not squeeze out necessary reading, and it cannot replace the phrases of real music.

## What recurs is the object's current version, not just the same name

When the same object appears again in an edit, comparison, summary or delivery, make clear which state it refers to. Record only the properties that affect understanding, such as content, relative layout, key values, the selected item, form, or this change's motion duration, order and sound-picture link; there is no need to copy all CSS into a table.

In programmatic production, prefer that these semantic properties come from the same data / component / state definition, then put it into different shot sizes or layouts. Illustration:

```text
object.initial = initial content and layout
object.revised = apply the shown edit on top of initial
resultView.render(object.revised, framing)
```

A specific engine can use a shared object, render function, component parameters, a pre-comp or the same instance; no single architecture is required. Different shots can change framing, overall scale and environment, but the edited result may not be unintentionally reverted because a thumbnail was rewritten. If you need undo, a different version or a recollection, give an understandable reason.

Check the actual "edit settled frame" and the "later recurrence frame"; if needed align the object locally, exclude overall scaling, and check whether the semantic state is kept. A seamless neighbouring join does not prove the state is still right ten seconds later; identical source parameters cannot replace the final picture.

The check follows the property that was edited. Layout and colour can use paired frames; time states such as duration, rhythm and motion order need an actual motion clip or a locatable event regression. A static thumbnail can be used for delivery display, but it cannot alone prove that these dynamic edits carried over. Several playback views showing the same work should reference the same current content and time state, rather than sharing only font size / colour while writing a separate old animation. There is no need to repeat every motion in the film; choose a suitable recurrence by viewing purpose and keep enough output evidence to verify the key edit.

## In the whole-film rough cut, check time allocation, not only the best passage

The rough cut can reuse the current engine and show the whole film with low-cost materials and few details; main motions and joins are expressed in actual time, not replaced by static storyboards with only end states. The goal is to change structure cheaply, not to add another delivery ritual.

Focus on longer, repeated or already-flagged-as-flat ranges: when the main information was established; which change after that keeps the viewing going; whether there is actual reading, expectation, emotion or another job in between. If the main motion ended long ago and it is only waiting for the chapter time to run out, adjust the relation of this segment with its neighbours. Do not speed up the whole film, and do not make every object move forever.

Keep the different ways the same film can be organised: continuous object performance, editing montage, text rhythm, development of relations within a fixed composition, real operation, and so on, are all usable. Judge whether changes in space, scale and time come from the content, rather than forcibly assigning one effect to each segment.

## A failed review goes back to the concrete implementation

Record only the few issues that most affect the goal right now, and advance with the existing "observation -> cause candidates -> change -> verification" record. If "state continuity" was written but it actually rolls back, check the creation code and state source of the recurring object; if "avoid the PPT feel" was written but it is still a long screenshot, check the expressive job it was given and the rough cut's time allocation. Change the representation or arrangement that the cause points to, then look at the actual output.

Spend the fix budget first on this task's core quality problems. Fixing font size, overlaps, encoding and tool warnings is necessary technical work, but does not prove that subject development, whole-film rhythm or sound-picture narrative has passed. You may not rename an old problem as "restraint", "reading" or "deliberate off-beat" to avoid evidence; these choices can hold, but they need an actual viewing benefit consistent with the brief.

When comparing several versions, keep the effective changes; do not redo everything to look new. Keep what has real benefit; when the same error has no new basis, first check logs, representation or tool capability, rather than cycling blindly between a few easing values. The iteration limit follows this user's request or the task budget; do not set a fixed number of rounds as the norm for all creation.

## Expand from a passed prototype to the whole film

Keep the passed version's actual files, the local/whole-film time mapping and key motion states; when expanding, prefer reusing the effective implementation and adding neighbouring context and necessary holds, rather than regenerating a similar animation from the plan description. When a passed motion is adjusted because of a new overall need, a clear problem or a change of mind by the user, state the change and re-check the affected range. Source/timing consistency prevents rollback but cannot replace full-film playback; music bridges, tails and the new mix are verified separately, and the prototype passing by ear does not automatically cover new audio.

## Sound and picture share key events

When precise sync is needed, let the related motion and sound effect reference the same event time or be generated from the same event table, so two independent time numbers do not drift apart over revisions. The event should point to the visual perceptual focus; the audio file's own attack offset needs a separate check. Music, anticipating sounds and tails across segments need not lock to the start of a motion; not every change has to hit a beat.

A deliberate offset needs actual watching and listening to judge whether it holds; you may not explain any delay as design just from the compositing code. When current abilities cannot listen, complete the timing and technical verification that can be done, and keep the listening experience unknown.

## Basis and limits

The whole-film rough cut is for checking time, rhythm and composition early, with reference to [School of Motion's production process](https://schoolofmotion.com/blog/guide-completing-motion-design-project). Organising related motions on a timeline can use the current engine's existing capabilities, such as [GSAP Timeline](https://gsap.com/docs/v3/GSAP/Timeline/). The state continuity and failure diagnosis above are general implementation advice drawn from actual errors, not proof from these sources that this Skill works; it must still be verified with actual output.
