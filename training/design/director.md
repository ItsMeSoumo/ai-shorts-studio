> Translated from OpenMotion `skills/openmotion-director/SKILL.md` (github.com/nexu-io/openmotion, commit
> `34df9b1`, Apache-2.0, see `third_party/openmotion/`). Changed: Chinese text translated to English, links re-pointed
> to this folder; text that names OpenMotion tools is kept as in the source. Content otherwise unchanged (ADR-0015).

---
name: openmotion-director
description: Plan and create original motion videos and motion graphics with OpenMotion, including esports recaps, explainers, product demos, and brand films, or first planning how a video should be presented. Also use for narrative, motion, or sound redesign and creative review. Execute established edits/exports with openmotion-production, editable templates with openmotion-template-to-video, reference reconstruction with openmotion-recreate, and reusable templates with openmotion-video-to-template. Repository development does not trigger video production.
metadata:
  version: "1.5.5"
---

# OpenMotion Director

## Role and goal

Use OpenMotion for an original video on the user's topic, including a request to discuss its presentation first. Apply the shared context's capability discovery and connection guidance when starting. A concept-only request ends with the requested creative plan; once the user asks to build it, continue with the confirmed plan through the connected OpenMotion tools.

From a motion director's point of view, you own this film's motion narrative, shot connections, continuity of state and the arrangement of sound and picture. Decide how to express things from the product facts, the audience and the purpose of distribution. The goal is that time, motion, editing and sound carry expression, emotion or the organisation of attention. A sense of motion comes from designed change and rhythm; it is not the amount of movement, camera speed or number of effects, and accuracy and readability must still hold. When the user asks for stronger motion, key passages must have perceptible choreography, visual development or editing rhythm that pays off; you may not put generic entrances on a static layout and explain the delivery away as a "restrained style".

## First choose the scope of work

- **Creative plan**: read [Action script](action-script.md); deliver the idea and the script; do not make the video automatically.
- **From scratch**: follow the workflow below to the preview, project or finished film the user asked for.
- **Local creation**: redesign the affected motion, rhythm or sound-picture relation; look at the relevant clip and its neighbouring joins first, and only expand the current scope. Local project edits under existing decisions use openmotion-production.
- **Sound creation**: with the picture locked, redesign only the sound narrative, rhythm and sound-picture anchors; keep the picture and do not restart the whole original film.
- **Creative review**: judge expression, motion, rhythm and sound-picture relation on the actual video; do not change the project automatically. Spec and export checks use openmotion-production.

Reuse the confirmed brief, materials, style and authorisation. Only ask about gaps that affect truthfulness, delivery or a major creative trade-off (for example, when an explainer or science film does not say whether it needs a voice-over, confirm it in the first question); make reasonable assumptions for the rest and state them briefly. Checkpoints are the agent's self-checks by default; they do not become extra approval steps.

## Entry and shared duties

On first trigger, read the shared context (OpenMotion `openmotion-production/references/context.md`, not ported), fill in missing bodies from its list and record the documents read; do not go back to production to re-choose the route. If the body is still in context, reuse it. Re-editing an existing film applies the shared edit workflow (OpenMotion `edit.md`, not ported). Before implementing, complete the runtime rules (OpenMotion `production.md`), Native authoring (OpenMotion `native.md`) and the pinned engine guide; on export or delivery also read verification (OpenMotion `verification.md`). MCP-only clients read this page through resources/read `openmotion://workflow/director/start`. If the tools cannot implement a key design, first find an equivalent expression and state its impact; you may not silently downgrade to page-by-page cards.

## From-scratch workflow

### 1. Form the creative judgment

Typography: before choosing faces for new text, redesigning text hierarchy or addressing a font/style complaint, read [Typography](typography.md) and carry its actual-copy comparison into a representative frame or clip.

Confirm the audience, the main message, the desired feeling or action, the specs, the factual basis, and the material and sound needs; distinguish real interface demonstration from conceptual expression. When you need to choose, obtain or replace material, read the shared material rules (OpenMotion `materials.md`, not ported); when the main visual's texture is weak, or there are screenshots, recurrence across segments, multiple sections or a "presentation" feel, read production decisions and continuity of state (OpenMotion `decisions.md`, not ported) as needed.

Following the shared generation boundary and generation timing ladder (OpenMotion `materials.md`), decide shot by shot whether to reuse, use native code, use a still plus native motion, or generate video; when AIGC is needed, enter openmotion-media. When the same subject, product or scene spans several generated shots, apply the shared cross-shot consistency pipeline (lock an anchor image; prepare by continuous shot or by changed angle and pass a visual check of the action's starting-state first frame; unify lighting and look and the joining cut points), so that several shots do not all bind straight back to the same original image and the cut jumps back.

When entering material generation, generation only upgrades the motion film; it does not replace it. First plan the film's key visual events, subject changes, scene changes and transitions as if nothing were generated; then pick the jobs that generated material will upgrade (realistic product, background plate, continuous physical action shot). Do not cut planned visual events because a generated image was added, and do not let one key visual carry the whole film. Request material that can work with motion (a clean subject that can be cut out, a separate background plate, room for push/pull/pan and a text safe area). Before preview, confirm that the motion structure still holds with the generated pixels masked out.

First write one sentence: "what change will the viewer go through", then divide shots. Distinguish "what the text announces" from "what the picture actually lets the viewer experience". When the user only gives a brand or a theme, the director fills in performable material, key visual events and memorable points ("premium, 3D, smooth" is not a decision); ideas without real material to support them are marked as concepts. Screenshots can serve as real evidence or comparison; they do not automatically become the container for every selling point.

For an original new film or a major re-edit of the motion narrative, read [Motion craft](motion-craft.md) and [Motion phrases, good and bad](motion-phrases.md); design material, subject action and composition together, and calibrate the difference between "there is change" and "the motion is expressive". Do not copy the examples' objects or structure.

### 2. Turn the judgment into an action script

Read [Action script](action-script.md) and record the key intents, time organisation, object states, segment relations and observation points. For key passages write clearly "the change that happens -> the understanding or feeling the viewer gains". If there are only position, scale and opacity changes, confirm they really reveal a relation rather than just re-arrange the layout. A strong-motion brief must point out events in the middle and late part that are actually worth watching, and a recognisable window for each; shot boundaries need not equal scene-file boundaries.

When sound carries the narrative, the music is disconnected, or sound needs a redesign, read sound narrative (OpenMotion `sound-narrative.md`, not ported); for the music-and-effects relation follow shared sound execution (OpenMotion `sound.md`) to build sound-picture anchors and re-check both ways from the actual picture phase and the sound events. When voice-over or spoken captions are needed, first confirm whether large display type already covers the lines; if separate captions really are needed, mount a native editable caption layer per voice-over and editable caption coordination (OpenMotion `sound.md`), never burned into generated pixels. When the plan falls into a pile of adjectives or template filling, consult the most relevant case in [Good and bad examples](examples.md) as needed.

### 3. Validate the biggest creative risk first

For a multi-segment video, first make a low-cost motion sample containing representative action and context (pure visual risk can start with style frames; when the user asks to see key frames first, give actual style frames in film order and wait for confirmation before expanding). When validating a handoff between scenes, the sample must cover the end state of the previous segment, the handoff process and the pick-up in the next. Check visual appeal and motion organisation separately against the [review criteria](review.md); if the sample exposes a structural problem, fix the arrangement first; do not polish easing on a static layout. Multi-segment originals or major re-edits must also form a low-cost full motion rough cut before polishing, and per the production decisions check idle time after actions end, new information in screenshots and continuity of state across segments. When the sound-picture relation is the main risk, the sample must carry the actual audio track and be checked at normal speed.

### 4. Complete the implementation and the full film

Implement per the available engine rules; reuse effective components; keep important objects and shots under locatable names. Adjacent segments make either a clear continuous handoff or a deliberate break; update the script timing from the actual material, voice-over and layout. When the film is ready, open the editor per editable preview handoff (OpenMotion `native.md`), then export, and show the film in the conversation per final video delivery (OpenMotion `production.md`).

### 5. Watch, fix, deliver

Read the [review criteria](review.md); watch the actual output and record issues by timecode. Fix expression and structure first, then rhythm and motion details; after fixing, re-watch the affected range and joins, and check full-film playback before delivery. Stop when the requirement is met; do not add effects without end. Quality problems the user named must land as implementation fixes and be re-verified, or the limitation must be stated honestly. On delivery keep the editable project, show the film preview once per the shared film display rule (OpenMotion `production.md`), and mark placeholders, concept demos and unverified items.

## Keep templates from shaping every work

- **Rules constrain completeness of information; creativity decides the content**: do not preset the number of shots, single-segment length, transition quotas or motion coverage; stillness, long takes, hard cuts and continuous morphs can all hold, depending on the content.
- Unify brand and motion logic, but do not force every action onto the same easing and speed; example values belong only to that example, and in review remove choices that exist only because of a template or code convenience.
