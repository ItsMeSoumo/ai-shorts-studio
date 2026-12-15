# 03 Craft rules

Numbers are defaults from published practice (VenomsTech guide, Founder's Content skill, 3D editing skill) and
our own tests. Change them only with a reason written in the job's `VERIFY.md`.

## 1. Transcription
- **Use `tools/word_times.py` (ADR-0012), do not write your own.** It runs the two models below, merges them, clamps
  word ends to the measured pauses and prints a `listen` list (words only one engine heard, or dropped at a chunk
  boundary). It drops words with no speech under them (both engines invent "Thank you." in a silent tail), and flags
  stretched words and speech with no word on it (a restart the engines skipped). Check every `listen` entry against
  the audio and fix it by position. The rules below explain why.
- Provider: Groq `whisper-large-v3`, `response_format=verbose_json`, `timestamp_granularities[]=word`,
  `prompt` = names and terms. Key: `GROQ_API_KEY` from the environment (the job runner sets it), never in code, logs or chat.
- Send small audio: 16 kHz mono WAV/FLAC of the clip, not the video (free tier file limit is 25 MB per Groq docs).
- Groq gives no per-word confidence. Use segment `avg_logprob`; anything below about -0.5, and any word that
  does not make sense in the sentence, goes on the "listen" list.
- Groq can invent words at its internal ~30 s chunk boundary. Cross-check that region against a second model
  or the audio energy.
- Fix misheard words by position, never with search-and-replace across the transcript.

## 2. Picking the clip
- 30–60 s, one idea, makes sense with no context, ends on a takeaway.
- The first sentence must work as a hook: a story, a contrast or a question.
- Prefer clips with no prices or numbers unless the number is sourced (see `06_compliance.md`).

## 3. Cuts
- Lock the cut before any graphics.
- Remove pauses over ~0.4 s down to a natural beat (about 0.25 s mid-sentence, 0.45 s after a sentence).
  Skip a cut that saves less than ~0.25 s: every cut in one shot is a visible jump.
- Cut edges sit in silence: keep 0.15 s after speech and 0.20 s before it. Never inside a word.
- Set the silence threshold from the recording's noise floor (noise floor + ~6 dB). Quiet recordings need a lower
  threshold (exp-01 used -47 dB; -35 dB cut soft speech).
- All edges on the frame grid (multiples of 1/fps). Audio and video use the same edge times.
- Remove fillers (um, uh, er) and restarts; keep the last clean take. Two finished sentences that start the same
  way are never cut automatically: list them and decide.
- After cutting, re-transcribe each join and show "last words | first words".

## 4. Green screen (the presenter's setup)
- Crop the sides first: the room shows outside the green on the left and right.
- Key with `tools/keyer.py` (ADR-0010). Do not write a new keyer: tune its settings in a JSON file
  (`crop`, `lo`, `hi`, `gr_opaque`, `gr_clear`; `python -I tools/keyer.py defaults` prints them), check stills with
  `keyer.py test`, then `keyer.py run` for the whole clip with the default `--workers` (all cores; its memory is
  bounded, so do not pass `--workers 1` to save RAM: on the 2 GB pilot that made the key ~40 % slower).
  Backdrop: dark teal-green ~RGB 30,102,78.
  Check that his teal glasses survive the key.
- Feather the edges; check every still for green fringe and leftover blobs near the frame edges.
- His head comes close to the top of the source frame: leave headroom in the layout.

## 5. Layout and safe zone (1080x1920)
- All text and graphics inside the safe zone in the **Fixed rules** (`styles/_FIXED.md`, the one place its numbers
  are written; the HyperFrames engine's zone, tighter than the older x 90–930, y 220–1500 that only covered YouTube
  Shorts and Instagram Reels).
- Measure text widths in a headless browser, including the peak of any zoom animation. Do not eyeball.
- Text never covers his face.
- Layout options: (a) cutout on background with graphics above, (b) split: graphic top half, presenter bottom half
  in a rounded card, (c) full-frame graphic with presenter in a small bubble for list or number moments.

## 6. Captions
- 1–3 words per page (up to 5 only for slow, calm lines), current word highlighted, starts on the first frame of its
  first word, at least 0.3 s on screen. Break at sentence ends and before "and", "but", "so".
- Silence means no caption. Hide captions while big on-screen text says the same words.
- Size: at least the Fixed rules' caption minimum, bold, on a backing pill or with a stroke unless the style says
  otherwise (B run_1 used ~40 px: unreadable on a phone). Captions never cover the mouth.
- Always also write `captions.srt` (max 2 lines × 42 characters) for upload.
- Use word times from the final audio, not from a provider subtitle file.

## 7. Story rules (stops the "AI slop" look)
- Hook text on screen within 1 second; something moves on frame 0. No logo or title card first.
- Nothing static longer than ~3 s: zoom change, graphic, or layout change.
- Show, don't label: when presenter names an idea with steps or a contrast, the graphic acts it out (for example two
  buyers side by side, a timeline of 15 years vs 18 months). A word alone on screen is the weak choice.
- Effects land on the spoken word, within -0.15 s / +0.2 s.
- Open a question early and close it late. The last shot answers the first.
- Between source cuts: hard cuts. No crossfades, whips or spins unless the brand sheet says so.
  Graphics and the presenter's layout moves are **animated and eased**, not cut (see section 9).
- Big on-screen text (hook, titles) keeps every spoken word: a word still on the listen list is shown in its most
  likely reading, never dropped, and stays on the listen list for the reviewer.

## 8. Sound
- **Voice: run `python -I tools/audio_master.py run work/voice_cut.wav work/voice_final.wav --report qa/audio.json`
  (ADR-0012). Do not write your own voice chain.** It denoises at the measured floor, levels the voice, expands
  the pauses, compresses only the peaks, then does two-pass loudnorm to the Fixed rules' loudness, WAV peak ≤ -3 dBTP
  (so the MP4 stays ≤ -1.5). Exit 3 = a check failed (loudness, peak, or pauses above -50 dBFS): report it in
  `VERIFY.md` and ask a human; do not hand-tune a chain. Low-threshold compression with make-up gain raised the
  room by ~29 dB on 2026-11-28 (see `05_mistakes_log.md`).
- Render picture and sound separately, then mux. One ffmpeg graph for both caused 0.77 s drift in a 70 s ad.
- SFX at most +3 dB over the voice and ducked ~6 dB under speech. A whoosh peaks ≥ 0.15 s before the next word.
- No file used twice in a row. Every SFX file has a licence note in `assets/sfx/LICENCES.md`.
- The repo holds the generator, not the WAVs (`*.wav` is git-ignored; the generator is seeded, so the files are the
  same every time). Make them once per job: `python -I assets/sfx/make_sfx.py jobs/<job-id>/work/sfx`, and copy
  `LICENCES.md` next to them.

## 9. Motion: camera, B-roll and graphics quality
This section is **style-neutral**: it sets the quality bar for any motion. *Which* effects a short may use comes
only from the chosen style's `effects:` list (`styles/EFFECTS.md`). If a rule here mentions an effect id, it
applies only when the style allows that effect.
The bar: **every graphic acts out one word or idea presenter says at that moment, and the frame never sits still
for more than ~2–3 s.**

### 9a. Camera motion (presenter is the camera)
The source is a locked-off shot, so all "camera" motion comes from animating his keyed cutout
(`layout-move`, `punch-in`, `slow-push`). The style decides which states it uses and how often.
- The four layout states:
  - **FULL**: no graphic on screen. Centred, largest (within the Fixed rules' scale cap), bottom-anchored.
  - **SHARE**: a graphic in the top zone. Scale 0.8–0.9 of FULL, slid down or to one side so the graphic has room.
  - **BUBBLE**: full-frame graphic or B-roll. Small rounded card or circle in a lower corner (layout c, section 5).
  - **OFF**: end card only.
- Moves are animated over 0.4–0.6 s with ease-in-out (`power2.inOut` or similar), and start 0.1–0.15 s before the
  graphic enters, so the space is free when it lands. The graphic never pushes over his face.
- On a long line with no graphic, use a slow push-in of 2–4 % over the line, so nothing is static over ~3 s.
- **At most one layout move per ~2 s.** Constant reframing every 1–2 s looks nervous (C run_1, opinion).
- **Bottom-anchored:** his body is cropped by the frame bottom. Never a floating cutout with an empty band
  below him (B run_1: bottom ~25 % empty navy), and never a visible edge or strip (C run_1).

### 9b. B-roll motion
- **Full frame** only when `upscale_9x16` ≤ 1.2 and for ≤ ~3.5 s. presenter goes to BUBBLE or OFF, and the voice
  continues. Darken or gradient the top and bottom so the text reads.
- **Card** for everything else: rounded corners (24–32 px), soft shadow, in the top zone, with a 2–4 word label
  taken from his line.
- **Never static:** add a slow push-in or pan of 3–6 % over the clip's time (Ken Burns). Its direction leads into
  the next move.
- Enter with scale 0.92→1 plus fade over 0.3–0.4 s, ease-out. Exit in 0.25 s. (Swapping footage inside the
  same card is the signature effect `card-swap`: only where the style allows it.)
- In on the spoken word (−0.15 / +0.2 s). On screen ≥ 1.5 s.
- **Location fits the audience:** Australian or location-neutral. Reject foreign signage, landmarks and cars on
  the wrong side of the road (B run_1 used an Osaka train). Check the tags, then look at the frame.
- Muted and conformed to the short's fps. Grade it down slightly so it sits behind the text.

### 9c. Motion-graphics quality
- **Patterns** (ghost words, mood colour, icon metaphors, prop cards, trackers, highlight boxes and so on) are
  **not** listed here. They are signature effects in `styles/EFFECTS.md`, and only the style that lists them
  may use them.
- **Easing:** enter `expo.out` or `power3.out` over 0.3–0.5 s, exit `power2.in` over 0.2–0.3 s. Never linear.
  Small overshoot (`back.out` ≤ 1.4) on icons only, never on text. One easing family per video.
- **Readable rest:** every element holds still and readable for ≥ 0.6 s between its enter and exit.
- **Sizes:** the Fixed rules' minimums for headline, body text, chips and labels.
- **No collisions:** no two text boxes overlap on any frame, with a gap of at least 16 px. Measure the bounding
  boxes on every frame in the graphics-only pass (B run_1: "Same address" overlapped "Somebody else").
- **Fill the frame:** no empty band over ~15 % of the height for more than ~1 s.
- **Restraint:** 1–2 accent colours, one idea per moment. If a graphic does not act out the words, cut it.

## 10. Tools
ffmpeg/ffprobe, Python (numpy, Pillow; no OpenCV), Groq API, HyperFrames (HTML + GSAP; the default renderer, pinned
version, rendered only through `tools/hf_gate.py`: check → snapshot → render, see `01_workflow.md` step 8). Install nothing new without writing what and why in `EDIT_LOG.md` and flagging it to the reviewer.

## Change log
- 2026-11-24: first version.
- 2026-11-25 (Studio Reviewer, approved by Soumodeep): added section 9 (camera, B-roll and motion-graphics quality)
  from the Grok reference and the clip_01 bake-off reviews. Caption size rule (6). Rule 7 now separates hard
  cuts (source) from animated moves (graphics and layout), and keeps unconfirmed words out of big text.
- 2026-12-02 (Studio Reviewer, approved by Soumodeep): unconfirmed words are no longer dropped from big text; they show
  in their most likely reading and the reviewer confirms or corrects them in the app (job 4205ea lost "you're").
- 2026-11-25 (Studio Reviewer, approved by Soumodeep): section 9 made style-neutral; the Grok patterns moved to
  `styles/kinetic-story.md` and `styles/EFFECTS.md`, so they cannot leak into other styles.
- 2026-11-26 (Studio Reviewer, approved by Soumodeep): section 10 points to the HyperFrames check gate (ADR-0002).
