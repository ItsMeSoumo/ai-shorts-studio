# Explainer: what Soumodeep likes (his words)

How this file works. One reference video at a time. For each one, Studio Reviewer asks "what did you like in this
video?", Soumodeep answers, and his words are written here exactly as he said them. Lines marked **Draft rule** are
the editor's reading of his words; they are not final until he confirms them. Confirmed rules move into
`explainer.md` later. Questions are collected at the end of this file and asked after the last reference.
Nothing is rendered or automated until Soumodeep says so.

## Principle (his words, 2026-11-28)
> "Hum har chiz automate nhi kar payenge code se agent needs to take decision here ki scene wise konsa thik lag raha hai"

**Draft rule:** code gives the options and the safety checks (safe zone, minimum sizes, collisions). The editor agent
decides, scene by scene, which option looks right. No rule here should force one look on every scene.

---

## Reference 1: Ishan Sharma, "Have you tried this?" (`references/ishan_sharma_SN1pPQg-5PU/`, 48.5 s)

### 1.1 The infographic at 0:03
> "0:03 second mein jo infographics style hai mujhe waisa style chaiye"

What is on screen at 0:02.6–0:03.8 (the editor's look at the frames; Soumodeep has not confirmed this description):
a flat illustrated person inside a circle at the centre; small circles with building icons float in around it and
scale in; thin curved arrows draw from the buildings to the person; a caption sits under the person ("various
clients"); the next words ("Who pay you for") float in at different sizes and opacities, with one blurred word
("SKILL") fading in behind. Light grey panel, dark text, one teal accent, black bars above and below.

**Draft rule:** an infographic scene is a few small circular icons arranged around one central subject, joined by
thin drawn arrows, with the spoken words floating next to them.

### 1.2 Text of different sizes
> "overall podcast mein tumne notice Kiya hoga text chote bade ho rahe hai but they are looking good they are arranged in such a way ki wo ache lag rahe hai waisa style mujhe chahiye kabhi chota kabhi bada kabhi coloured but they shouldn't be annoying"

**Draft rule:** inside one phrase, words may differ in size and sometimes in colour. The arrangement must look
planned, and it must never be so busy or loud that it annoys.

### 1.3 Plain text and floating text
> "Text kabhi kabhi normally bhi a rahe hai kabhi kabhi float hoke animations ke sath wo acha hai"

**Draft rule:** use both. Some lines appear plainly; others float in with an animation. The editor picks per scene.

---

## Reference 2: Ishan Sharma, "Do you have guts to do this?" (id `5HPfF6mCq2I`, 58.0 s)
Media: `shorts-references/ishan_sharma_5HPfF6mCq2I/` (not in git; copied there on 2026-11-28 before the old project's `references/` was deleted).

### 2.1 Double zoom (camera motion)
> "0:13-0:14 ke aspas dekhna ek double zoom in camera motion effect hai aisa kuch kar sakte hai camera motion mein double zoom in aur double zoom out"

The editor's look: stills at 12.6–14.8 s, 0.3 s apart, show the framing tighter at 12.6–12.9 s and wider from 13.2 s,
while the lower-third changes from "CHRO's" to "Image consultants". Stills alone do not show a double zoom, so the
zoom factor, duration and easing still have to be measured from the video.

**Draft rule:** the camera moves get two new options: double zoom-in (two quick zoom-ins in a row) and double
zoom-out. The editor picks per scene. Their size and speed come from the measurement, within the quality-bar limit.

### 2.2 Fonts and captions
> "Use the exact fonts they are using 100% copy no issues"
> "Main baton mein secondary big font"
> "And primary font se 80-90% caption text in white showing 2-3 words at a time in frames"

The editor's look at `type_closeups.png`: three kinds of type. (a) a bold white sans for the title ("Do you have
guts to do this?") and for lines such as "How to sell effectively?" (with a soft glow); (b) a smaller white sans for
plain words ("who are like", "this is"); (c) a big bold yellow italic serif for the main phrases ("the best
thing", "so many things"). The yellow lower-thirds ("CHRO's", "Image consultants") are a bold sans.

**Draft reading (to be confirmed):** primary font = the bold sans; secondary font = the big italic serif used for
the main phrases; captions = white, in the primary font at 80–90 % of its size, 2–3 words on screen at a time.

**Draft rule:** identify the exact fonts from the video before using them. Use the same fonts if their licence allows
commercial video; if it does not, buy the licence or use the closest open-licence font. (His instruction was
"copy 100 %"; the licence check is the editor's flag, and it is in the open questions below.)

---

## Reference 3: OpusClip "split_maps" (study preview, 12 s, 540x960; `tmp/opus_styles/split_maps.mp4`, not in git)

### 3.1 Split screen most of the time
> "Video main b roll wala system acha hai always try to have this thing 2 split screens atleast 90% of the time outro ke 10% time mein presenter ko full screen diya ja sakta hai but mostly ya to split screen mein infographics chalega ya b roll chalega ya full screen mein b roll and infographics chalega but full screen mein presenter ka less screen presence do"

The editor's look at the clip: the first 3.5 s is a two-pane screen: the presenter on top, and below him a white area with a
small card (a "Location" toggle switching off) and big caption words under it ("location", "does nothing", "Claude
skill"). From about 5 s the screen is full-screen content with no presenter: a photo of an oven in a field in a rounded
card, small chips under it, and caption words ("has no signs", "plates and", "it's literally"). At about 11 s a
UI-style card ("geo-sleuth, a skill for Claude") fills the screen.

**Draft rule:** at least 90 % of the video is a two-pane split screen: presenter in one pane, and either an infographic or
B-roll in the other. Full-screen scenes of B-roll and infographics, with little of presenter on screen, are allowed. presenter
is full screen only in the outro (about the last 10 %). The editor chooses per scene which of the three to use.

### 3.2 The "no signs, no landmarks" animation
> "Baki animations sahi hai no signs no landmark wala usko replicate kar sakte hai bad mein"

The editor's reading (to be confirmed): the small chips that appear one after another under the photo ("x No signs",
"x No number plates", "x No landmarks"), then a blue box with a label ("Just an oven") drawn around the object. He
says the other animations in the clip are fine, and that this one can be copied later, not now.

**Draft rule:** none yet. This animation is parked until he says to build it.

---

## Reference 4: OpusClip "lamp_money" (study preview, 12 s; `tmp/opus_styles/lamp_money.mp4`, not in git)
> "Iska kuch nhi"

Nothing to take from this one.

**Draft rule:** do not build anything from `lamp_money` for the explainer (its tilted metric card and glowing progress
ring were tried once in a bake-off job, `clip_03` explainer v3; they are not part of the explainer).

---

## Reference 5: OpusClip "office_desk" (study preview, 12 s; `tmp/opus_styles/office_desk.mp4`, not in git)
> "Iska bhi kuch nhi"

Nothing to take from this one either.

**Draft rule:** do not build anything from `office_desk` for the explainer.

---

## Reference 6: OpusClip "blurred_serif" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_blurred_serif/`)
> "Absolute genius mujhe aisi hi video chaiye overall video mujhe iski jaisi hi chaiye different positions for font as i told before as well"
> "And very very clean fonts"
> "Copy the overall cleanliness"
> "See this frames yourself and try to replicate"

The editor's look at the frames (a 1 fps grid and four larger frames are saved next to the clip; Soumodeep has not
confirmed this description):
- **Two kinds of scene.** (a) The presenter full frame, over a dark backdrop that fades to near-black towards the
  bottom, where the text sits. (b) A full-screen light off-white ground with a faint gradient, and white UI-style cards
  with a soft shadow; the text sits above the card.
- **Type.** One clean sans in regular and bold (white on dark, dark grey on light), plus an italic serif on one key
  word per phrase ("This", "believe", "Ultimate Editors"): white on dark, deep blue on light. In one phrase the words
  have different sizes: small joining words ("makes", "a month", "back in") next to bold words and big numbers.
  Words arrive one at a time, blurring in.
- **Positions change from scene to scene.** Lower-middle (about 60–66 % down the frame, starting at the left and then
  centred), the very top (about 4–10 %), the upper part of the light scene (about 12–17 %), the bottom (about 83 %), and
  a number chip (about 78 %): a round photo, a big "$3,000", and a small label under it. A numbered blue diamond badge
  sits over "Step One".
- **Cleanliness.** Few words on screen (1–3 lines of 2–6 words), generous margins, one blue accent, no boxes behind the
  words. The last scene is a collage of cards at different sizes with softly blurred edges and one dark card in the
  middle.

**Draft rule:** the whole explainer should have this clip's calm, clean look: lots of empty space, one accent colour,
very clean type (a sans in two weights plus an italic serif accent word), words building in one by one, a different
position for the text in different scenes (one position per phrase), a number chip for figures, and UI-style cards on a
light ground for infographic scenes. The editor studies these frames and tries to match them.

---

## Reference 7: OpusClip "window_serif" (study preview, 12 s; `tmp/opus_styles/window_serif.mp4`, not in git)
> "Ye video bhi pasand nhi aaya"

He did not like it. Nothing to take from this one.

**Draft rule:** do not build anything from `window_serif` for the explainer.

Note: all the OpusClip files are 12 s previews, not full videos. What is written about them describes those 12 s only.

---

## Reference 8: OpusClip "wood_serif" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_wood_serif/`)
He named two things he likes:

### 8.1 Camera motion with the face at the centre
> "The best 2 thing about this video is the Capcut style camera motion face hamesha centre of the screen pe aur baki sab move karte hai"

The editor's look (a 1 fps grid and a close strip are saved next to the clip): in all 12 frames the face stays at about
the same place, centred left to right, near the upper part of the frame, while the shelf, the logo and the plant behind
him change position and size from frame to frame. Stills cannot show the motion itself, so its speed and size still have
to be measured from the video.

**Draft rule:** a face-locked virtual camera: the presenter's face stays at the centre of the frame, and the zoom and pan are
applied around it, so the background, the B-roll and the text move around him. This needs his head position in every
frame (from the key matte).

### 8.2 B-roll at the back
> "Dusri best chiz hai the b roll at the back kyuki hum log to already green screen use kar rahe hai aise b roll acha lag sakta hai"

The editor's look: at about 3–4.5 s a full-frame B-roll clip (a person caring for an elderly woman) fills the frame
behind the presenter, who is cut out over it, with big glowing yellow words on top.

**Draft rule:** because presenter is already keyed, B-roll can play behind his cutout, across the whole frame, instead of
in a card or a pane.

He did not say anything about this clip's text. For information only, the editor saw: glowing typewriter-style
capitals (white, and big yellow), a small italic serif accent word, and small clean serif captions of 2–4 words in the
lower middle. The clip is in Portuguese; only the look matters. The fonts are not identified.

---

## Reference 9: OpusClip "quiet_office" (study preview, 12 s; `tmp/opus_styles/quiet_office.mp4`, not in git)
> "Is video se kuch lene ki zarurat nhi"

Nothing to take from this one.

**Draft rule:** do not build anything from `quiet_office` for the explainer.

---

## Reference 10: OpusClip "founder_archive" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_founder_archive/`)
> "Very nice video u"

He named three things he likes. The editor's look at the frames is under each (the 1 fps grid, an arrow strip, a
three-B-roll strip and a scene-change grid are saved next to the clip; Soumodeep has not confirmed these readings).

### 10.1 The arrow animations at about 4–5 s (infographic style)
> "Isme se infographics style uthao 4-5 second ke karib arrow wale kuch animations hai dekh ke sikh lo wo"

On a plain white ground, four small UI-style cards (channel name, small logo) sit staggered at different heights; a big
serif number in the middle ("14,000,000") has a thin, then thick yellow marker underline drawn under it, and a small
serif label above its right end ("subscribers"). At about 4.5 s the number swaps to "8,000,000,000" with the label
"views", and hand-drawn black arrows draw on, each one growing from a short stroke into a curved arrow with a head: two
from the upper cards down to the number, two from the lower cards up to it. The draw-on takes about 0.4 s.

**Draft rule:** an infographic scene = a few small cards around one big number, a marker underline under it, and
hand-drawn arrows that draw on from the cards to the number when the number changes. The structure is copied; the
content is ours (the clip uses real channel names and logos, which we must not use).

### 10.2 Several B-roll at once
> "Aur baki b roll ghusane ka style multiple b roll ek sath kaise dalne hai sikho usne 3 b roll bhi sath mein Dale to awkward nhi lag raha"

At about 1.8–3.2 s three B-roll panels fill the frame from the top, one after another: a dark stage shot with the words
"that forever" (from 1.8 s), a light top-down shot with "changed" (from 2.2 s), then a dark shot with a glowing logo
frame at the bottom (from about 3 s). Each panel is the full width and about a third of the height, with straight
edges; they alternate dark, light, dark; each carries at most one short word or phrase.

**Draft rule:** several B-roll clips can share the screen as a stack of equal full-width panels that enter one by one,
alternate light and dark, and carry one short phrase each. That is what keeps it from looking awkward.

### 10.3 Scene changes with effects
> "Scene change bohot ache effects ke sath kar raha hai"

About ten cuts in 12 s (at about 1.1, 1.8, 2.3, 3.2, 5.6, 6.4, 7.2, 7.9, 9.3 and 11.4 s). What the editor saw at the
cuts: the title text ("I built the $50M") stays in place across the first cut while the picture behind it changes
from the presenter to a white page; the stacked panels build in one by one; the infographic's cards and underline
animate in after a hard cut; a dark chat screen is replaced by a light one with the same layout, so it reads as one
screen changing, not a cut; the top of the screenshots is softly blurred. The words are small and appear one at a time.

**Draft rule:** do not do plain cuts: carry an element across the cut, build scenes in steps, or swap screens that share
the same layout. The editor picks per scene.

---

## Reference 11: OpusClip "bluewall_growth" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_bluewall_growth/`)
> "Absolute genius b roll styling for someone using the green screen use this style note it down"

The editor's look at the frames (a 1 fps grid and an opening strip are saved next to the clip; Soumodeep has not
confirmed this description):
- **Keyed presenter at the bottom.** From about 6 s the presenter is a cutout in the lower half of the frame, centred,
  and B-roll or a screenshot fills the rest of the frame behind and above him, edge to edge. In one scene he stands on
  a plain white ground.
- **Labels between the B-roll and him.** A name tag in a dark box (tall, bold, condensed capitals) sits in the middle of
  the frame, then blurs out and turns into a logo; a white UI-style card with a soft shadow floats near the top; a web
  page screenshot fills the frame with the presenter overlapping its lower part.
- **Depth.** While a label or card is on top, the B-roll behind it is blurred, so the label reads clearly.
- **A full-frame B-roll scene without the presenter** (about 2–3.3 s) with huge white words, one to three at a time,
  placed at different spots on the frame ("The Follow", "not", "a meaningful", "on").
- **Captions** are small white sans, 3–6 words, in the lower middle (about 78–88 % down the frame).
- **Pace:** about seven cuts in 12 s (at about 1.9, 3.3, 6.1, 6.6, 7.8, 8.5 and 10.3 s).

**Draft rule:** for scenes with presenter keyed: his cutout sits at the bottom centre (about the lower half of the
frame); B-roll, screenshots and cards fill the rest, behind and above him; labels and cards float between the B-roll
and him; the B-roll behind a label or card is softly blurred. The editor picks per scene. This is the style he wants
for B-roll because presenter is on a green screen.

---

## Reference 12: OpusClip "glass_timeline" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_glass_timeline/`)
> "Visuals ache hai but zyada tar chize AI made lagti hai to zyada kuch sikhne ki zarurat nhi hai bass ye sikho ki kaise real icons use ho rahe hai"

He likes the visuals, but most of it looks AI-made to him, so the only thing to learn from this clip is how real icons
are used.

The editor's look at the frames (a 1 fps grid is saved next to the clip; Soumodeep has not confirmed this reading):
one continuous shot, no cuts, of a presenter in a dark room with floating elements around him. The icons: (a) a real
app logo (the Instagram gradient icon) as a small badge on the corner of a glass card; (b) two small line icons, one
for "Followers" and one for "Non-followers", each in a small rounded square tile, side by side near the top of the
frame, with a bold name and a one-line sub-label under each ("Already know you", "Never heard of you"); (c) a
chat-bubble icon next to small comment cards. All icons have one consistent line style and one or two colours. The
rest (glowing dots, the glass card, the floating thumbnails) is what he calls AI-made.

**Draft rule:** use real vector icons, all from one set so the stroke and style match, in small rounded tiles, each with
a bold label and one short sub-label; use them in pairs or short rows to show a contrast or a list. Do not build the
rest of this clip (glowing dots, glass cards, floating thumbnails). A real brand logo as a badge is only allowed for a
brand we may show (see question 16).

---

## Reference 13: OpusClip "cobalt_cards" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_cobalt_cards/`)
> "Learn when the users says "waiting for the right moment" wo ye chiz kab bolta hai text kaise appear ho rahe hai wo dekh aur note kar"

He asked for one thing: how the text appears at the moment the speaker says "waiting for the right moment".

What the editor measured (spoken times from a transcript of the clip's own audio with `word_times.py`; appearance from
frames every 0.2 s, and every 0.04 s for the word "right"; times are good to about 0.1–0.2 s; Soumodeep has not
confirmed this reading):
- The speaker says "forget [5.82] waiting [6.18] for [6.50] the [6.66] right [6.78] moment. [6.98]".
- On screen, "waiting" is there by 6.4 s, "for" by 6.6 s, "the" by 6.8 s, "right" by 7.0 s (it is absent at 6.80 s and
  fully there at 6.84 s), "moment." by 7.2 s. Each word shows up as the speaker says it, about 0.05–0.2 s later.
- **How a word appears:** it pops in at full brightness within one or two frames, with no fade, no blur and no slide. Once
  a word is on screen it stays until the scene ends.
- **Where:** the five words sit on a small square photo tile (people seen from above walking on a pavement), in a zigzag
  going down the tile: "waiting" top left, "for" right, "the" left, "right" right, "moment." at the bottom. The words are
  small and plain white; the last word, "moment.", is bigger and bolder. The tile floats on a plain light ground with a
  soft shadow. Just before, the word "Forget" is big and bold over the same tile.
- **How it ends:** the whole tile blurs and the presenter comes back, with the next word, "This", large.

**Draft rule:** show a phrase one word at a time, each word popping in on the frame it is spoken (no fade), small and
plain, placed in a zigzag down the frame or image, with the last word of the phrase bigger and bolder. The words stay
until the scene ends. The image behind should illustrate the idea (here, people passing by for "the right moment"). The
editor picks per scene.

---

## Reference 14: OpusClip "teal_words" (study preview, 12 s; `tmp/opus_styles/teal_words.mp4`, not in git)
> "Kuch sikhne layak nhi"

Nothing worth learning from this one.

**Draft rule:** do not build anything from `teal_words` for the explainer.

---

## Reference 15: OpusClip "red_caps" (study preview, 12 s; `tmp/opus_styles/red_caps.mp4`, not in git)
> "Isse bhi sikhne layak nhi lagta explainer main"

Nothing worth learning from this one for the explainer.

**Draft rule:** do not build anything from `red_caps` for the explainer.

---

## Reference 16: OpusClip "bookshelf_glass" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_bookshelf_glass/`)
> "Infographics style acha hai isme"

He likes the infographics style in this clip.

The editor's look at the frames (a 2 fps grid is saved next to the clip; Soumodeep has not confirmed this reading):
one continuous shot with no cuts, the presenter at a desk in front of a bookshelf. All the graphics sit in the empty
space above his head, over the bookshelf, and never cover his face.
- A white pill with a short headline stays at the top for the first half.
- Dark rounded "profile cards" (a round photo, a name with a blue tick, a small follower count) fly in one after
  another as the speaker names people: two side by side, then four in a 2 x 2 block, and they leave together.
- Then a single wide stat card: its number counts up from 0 to the figure he says (0, 2.4M, 5.1M, 5.2M) while a thin blue
  bar fills under it. A second card slides in below it and counts up to its own figure (0 to 37.8K, in red). At the end
  everything is gone.
- Captions: one word at a time, white bold sans, always in the same place, centred on his chest (about 65 % down the
  frame); names of two or three words stay together.

**Draft rule:** UI-style stat cards in the empty space above the presenter's head, entering one by one as each name or
figure is spoken; a stat card counts its number up from 0 to the spoken figure while a thin bar fills under it; a second
card stacks below the first; all cards leave together; nothing covers the face. The clip shows real people's photos and
names; we use our own neutral content (see question 16).

---

## Reference 17: OpusClip "monitor_course" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_monitor_course/`)
> "Overall video ek professional video editor jaisi lag rahi hai i would like you to inspect this video or important learnings uthao"

He asked the editor to inspect the clip and pick the important learnings. So everything below is the editor's own
reading, not his words, and it stays a draft until he confirms it. Evidence: a 2 fps grid and the spoken-word times
(from a transcript of the clip's own audio with `word_times.py`) are saved next to the clip; cut times come from scene
detection; all times are good to about 0.1–0.2 s.

**What the clip is.** The speaker says: "As a professional video editor, people always ask me, how do you edit your
videos? What is the secret sauce behind all of those smooth transitions [6.2], text animations [7.3], colors [7.9], and
sounds [8.5]?" The clip then shows each thing as he says it.

**Learnings (draft rules, all by the editor):**
1. **A cut or a new visual lands on a keyword.** Cuts at 4.12 ("What" 4.0), 5.40 ("all of" 5.3), 6.96 ("text" 7.0), 7.80
   ("colors" 7.9) and 8.28 ("sounds" about 8.5), eight cuts in 12 s. Each keyword gets a visual that shows it: a lens-warp
   transition for "transitions", animated text for "text animations" (a letter morphing from C to O, labels joined by
   thin arrows), a flat saturated blue ground with the presenter in a tilted phone-shaped card for "colors", a sound
   waveform for "sounds".
2. **Text sits behind the presenter's head.** In frames at 0–2.5 s and 9–10 s the words at the top are partly hidden
   behind his head ("professional", "my"), which gives depth. This needs the key matte.
3. **Size and font change inside one phrase.** "How do you" is bold sans and "edit your videos?" is an italic serif;
   "smooth" is big with a small faded "transitions" under it; "today" is bold and "lucky day" is italic serif; filler words
   ("if you're", "about") are small. Key words big, joining words small.
4. **The text position changes every scene** (the top of the frame, the chest, left-middle, centre), always one place
   per phrase, and one to three words at a time.
5. **The ground colour changes by scene, the type stays simple.** Warm dark presenter shots; black-and-white B-roll
   (behind the scenes) with big white words; then plain white, saturated blue and black grounds with one idea each.
   The type itself stays white or black.
6. **Zoom and blur on the presenter.** The presenter shot gets closer over time, and at 9.0 s there is motion blur as he
   leans in; the transitions use warp and blur rather than plain cuts.
7. **Fonts** (not identified): a bold Helvetica-like sans for most words, a high-contrast italic serif for accent words,
   and a wide extended black sans for a wordmark.

---

## Reference 18: OpusClip "orange_accent" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_orange_accent/`)
> "Bohot ache animations hai dekho i think ye wale animations chaiye honge to claude ko khud hi code likhna padega dekho tum"

He likes the animations and wants them in the style. He asks the editor to judge whether Claude can write them as code.
The notes below are the editor's reading of the clip (draft, not his words).

**What the animations are (from a 2 fps grid):**
1. Opening: a blurred dark icon above the presenter, three italic serif words ("THIS FREE", "AI TOOL", "TURNS").
2. White ground with a small pixel mascot that builds up in steps: spotlight, boom mic, clapperboard, "REC" corner brackets and a running timecode. One italic serif word per beat.
3. Full-frame presenter with one small bold word at a time ("and it's", "completely"); the word "free" pops in orange.
4. A product card on a soft grey gradient ("IT'S CALLED", a mascot, "Open Montage").
5. A GitHub card on white that builds up and counts up (4.4k, then 62.3k stars, 8k forks), while the presenter sits at the bottom edge with a soft blurred top.
6. Back to the presenter with small bold captions.

**Editor's verdict on "can the code do it": mostly yes, with two parts that are not code-only.**
- Yes, in HTML/CSS/GSAP: the word-by-word captions, the orange pop word, the count-up (we have a `count-up` block), the card build-up, the corner brackets with a timecode, the background gradients, the blurred top edge, the presenter at the bottom.
- Needs assets: the pixel mascot and the clapperboard character. Draw them as SVG ourselves (simple pixel shapes) or skip them. We must not copy their mascot or the GitHub/product branding as is.
- Real brands: a GitHub card for a real repo shows another brand's logo and real numbers. That conflicts with our compliance rule (no other brands' logos), so it is an open question below.

Draft rules (unconfirmed): one italic serif word per beat for the hook; pop the key word in the accent colour; build a data card step by step and count the number up; keep the presenter low in the frame while a card is shown.

---

## Reference 19: OpusClip "fast_paper" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_fast_paper/`)
> "Isme to bohot high quality assets use hue hai aur isko easily automate shayad nhi kiya ja sakta tu khud check karle ekbar aur bata if not possible easily we will skip it for now"

He did not say what he likes. He asked the editor to check whether it can be automated easily, and to skip it if not.
**Editor's verdict (draft): skip for now.** Reasons from a 2 fps grid of the clip:
- Every scene is a photo composite: a flat-lay of paper, notes and coins, a Greek flag with a map card laid on it, a fan of
  dollar notes, a studio portrait. Each needs a different, high-quality image, and the images are made for that exact line.
- The central figure is a cut-out caricature or portrait of a real, named person. We cannot use a real person's likeness
  without rights, and it is not a licensed asset.
- The ripple background and the number flip (3 → 381) are code-friendly, but the scenes around them are not.
- What stays useful and cheap: the big number that flips or counts up, and a one-idea-per-scene rhythm. Both are already
  covered by earlier references.

Result: no rule taken from this clip. Marked "skipped, assets", as he asked.

---

## Reference 20: OpusClip "restaurant_doc" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_restaurant_doc/`)
> "Storyline ke liye classic old school assets use hue hai i assume wo bhi copy nhi kiya ja sakta"

He did not say what he likes. He assumes the old-school assets cannot be copied. The editor checked a 2 fps grid.
**Editor's verdict (draft): he is right about the assets, skip the clip's look; keep three small cheap ideas.**
- Not copyable: the newspaper pages ("Evening Standard", "Time Out"), the archive photos of a real shop and restaurant, the
  dated film-frame look. They are the speaker's own archive and another publisher's pages. Not licensed for us.
- Cheap ideas that need no archive and are already near our rules:
  1. A name tag with a thin hand-drawn arrow (name in italic serif, role small) when the speaker first appears.
  2. A small rounded photo card on a plain ground with a short label and a date line above it ("14 June 1985"), one idea per scene.
  3. One accent word in italic serif inside plain small captions ("progression", "about spices").
- If the client later gives his own old photos or documents, the same card layout works as a template, with his files.

Result: no rule confirmed; the three ideas are drafts, marked "only if he likes them".

---

## Reference 21: OpusClip "ringlight_red" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_ringlight_red/`)
> "12 second pe wo b roll image and uspe animation acha tha nothing else to copy"

He likes one thing only: the B-roll image and its animation near the end ("12 second" is the clip's end; the clip is 12.0 s,
so it is the last moments, about 8.5–12 s). Nothing else to copy.
**What it is (editor's reading of a 2 fps and a 6 fps grid):** a dark studio B-roll shot stays in the lower half. A "Top
Podcasts" chart card fades and slides in above it (title, a short ranked list with small cover pictures). Then a thin red
rectangle draws around the third row, and stays. So: a data card appears on top of a B-roll, then one line is highlighted.
- Code-friendly: the card entrance, the list rows, the red outline that draws around one row. All are HTML/CSS/GSAP.
- Not copyable as is: the real chart, with real show names and cover pictures (other brands). Our version would be an
  invented or own-data list ("Top 3 ...") with no logos.
- Draft rule (unconfirmed): when a point is about a list or ranking, show a card on the B-roll, build the rows, then draw a
  red (accent) outline around the one that matters. Related to Ref 18's card build-up; one card style could serve both.

---

## Reference 22: OpusClip "story_arc" (study preview, 12 s, 540x960; saved outside git in `shorts-references/opus_story_arc/`)
> "Isse tum splitting aur ache se Sikh sakte ho kaise video ke niche speaker hai and visuals ke liye upar b roll animations chal rahe hai also kaise speaker ko ek box ke andar sundar tarike se fit kiya gaya hai"

He wants the editor to learn the split layout from this clip: the speaker at the bottom, the B-roll or animation at the top,
and the speaker fitted nicely inside a box. (Sizes below are read from a 2 fps grid, so they are about, not exact.)

**What the clip does (editor's reading):**
1. **Two layouts, switched by need.** Split layout (about 0–2 s and 4.3–11 s) when there is a visual to show; the presenter
   full frame (about 2–4.3 s and the end) when he only talks, with a slow zoom in. So the split is used for a visual, not all the time.
2. **The split.** The top is about two thirds of the frame and holds the visual on a plain light or black ground. The speaker
   sits in the bottom third in a rounded-corner box that is about 88% of the frame width, centred, with a small margin on
   the left and right and a small margin to the bottom edge. The box is cropped on the speaker's face and shoulders, so
   the face stays inside the box with room above the cap.
3. **The caption sits between the two**, just above the box, in one small bold line, so it never covers the visual or the face.
4. **The visual builds as he speaks.** A chart card enters; a red glowing curve draws; each label ("Initial Conflict",
   "Rising Action", "Climax", "Falling Action", "Resolution") appears on the word he says, with a small white dot on the curve.
5. **Title type:** bold sans plus an italic serif accent ("Traditional **Story Arc**"; "Why Your **Video Fails**" in red).

**Draft rules (unconfirmed):** use split only while there is a visual; the speaker box about 88% wide, rounded, bottom third;
caption above the box; draw charts and show each label on its spoken word.
**Music (his words: "Story arc ki music bhi achi hai wo bhi Sikhne layak tha").** Measured from the clip's audio: the whole mix
is -14.0 LUFS with a loudness range of only 2.3 LU and a peak of -0.8 dBFS, so the level is steady and the music does not
jump. I could not measure tempo or key (no audio-analysis library here) and I have not heard the mix balance between voice
and music, so I am not writing a rule for them yet. Draft rule: a steady music bed under the voice, the same level through
the whole short. The music track itself is a licensing question, see question 25.

**Conflict to ask:** Ref 3 (split screen) and Ref 11 (cut-out on B-roll) are two different bases; see question 24.

---

## Open questions (asked together, after the last reference)
1. Ref 1, 0:03: which part is the one he likes most: the circles, the arrows, the floating words, or the light grey
   ground?
2. Ref 1: how many sizes and how much colour in one phrase still feels "not annoying"?
3. Ref 2, double zoom: our source video is 720p, so the craft rules cap any zoom at 1.2x (a bigger zoom looks
   blurry). The reference may zoom more. Keep the 1.2x cap, or change it?
4. Ref 2, fonts: the exact fonts are not identified yet. If one is a paid font, does the company buy the licence, or
   do we use the closest free one?
5. Ref 2, captions: "80–90 % of the primary font": of what size is the primary font (the title size)?
6. Ref 3, split screen: in the full-screen B-roll and infographic scenes, should presenter be gone completely (his voice
   only), or kept as a small bubble?
7. Ref 3, split screen: the split is top and bottom (as in the clip). A half-height pane would need presenter at about
   1.33x from our 720p source, and the craft rules cap that at 1.2x (the explainer panel is 864 px high for this
   reason). Make the presenter's pane about 45 % of the height, or change the cap?
8. Ref 3: the old explainer rule says presenter about 60 % and inserts about 40 %. His new rule (split screen at least
   90 %) replaces it. Confirm, so the old line can be removed when `explainer.md` is cleaned up.
9. Ref 3, "no signs, no landmarks": is that the chips animation, as read above? And when is "later"?
10. Ref 3 and Ref 6 disagree on the base layout. Ref 3: a two-pane split screen at least 90 % of the time, presenter full
    screen only in the outro. Ref 6 ("overall video like this"): the presenter full frame with text over him, and
    full-screen light scenes with cards. Which one is the base, or a mix, and in what share?
11. Ref 6, positions: the very top (about y 80–190) and the bottom (about y 1590) are outside our safe zone (x 90–930,
    y 220–1500), which exists for the Shorts and Reels buttons. Keep every position inside the safe zone?
12. Ref 6, sizes: its smallest words are about 25 px wide-equivalent at 1080, below our minimums (captions 54 px,
    headlines 72 px, chips 34 px). Keep our minimums?
13. Ref 2 asks for the exact fonts of that video; Ref 6 asks for "very very clean fonts". Which is the explainer's final
    font set? The italic serif and the sans in Ref 6 are not identified yet either.
14. Ref 8, layouts: there are now three layouts in his notes: a two-pane split screen (Ref 3), the presenter full frame
    with text over him (Ref 6), and B-roll behind the keyed presenter (Ref 8). Should the editor choose among all
    three scene by scene, and in what share? The 1.2x zoom cap (question 3) also applies to the face-locked camera.
15. Ref 10, B-roll: a stack of three B-roll clips needs about three licensed clips per scene. On the last test job,
    four Pixabay searches gave one usable clip. The B-roll tool already supports Pexels too. Allow more stock sources,
    or film our own B-roll?
16. Ref 10, brands: the reference's cards, chats and logo frame show real brands (YouTube channels, Netflix, MrBeast).
    We cannot show other companies' names or logos. Confirm that our version uses neutral content of our own (for
    example suburb or loan cards)?
17. Ref 10, B-roll stack: is a full-screen stack of B-roll with presenter not on screen at all (his voice only) fine for
    the 1.8–3.2 s kind of moment? It touches question 6 and the 90 % split rule.
18. Ref 11 and Ref 8, where is the presenter's cutout? Ref 8: his face stays at the centre of the frame. Ref 11: the cutout sits
    in the lower half, at the bottom centre. Which one is the rule, or does the editor choose per scene?
19. Ref 11 and Ref 2, captions: Ref 2 says 2–3 words at a time; the Ref 11 captions have 3–6 words. Which?
21. Ref 13 and Ref 6, how a word enters: in Ref 13 it pops in with no fade; in Ref 6 (blurred_serif) the editor saw words
    blur in. One style for the explainer, or does the editor choose per scene?
22. Ref 17, effects: the lens-warp transition and the letter-morph text need shader or SVG work, and the licence of the
    ready-made shader transitions in the HyperFrames registry is not stated. Build them in the first version, or later?
20. Ref 12, icons: which icon set do we use? An open-licence set such as Lucide (ISC licence; one icon from it was
    already used in an earlier test job) keeps one style and costs nothing. Okay, or does he want a specific set?
23. Ref 18, real brands: a GitHub card with a real repo name, logo and numbers looks strong, but it shows another
    brand. Allowed if the facts are true and sourced, or only our own generic card (no logo)?
24. Ref 22 and Ref 3 and Ref 11, the base layout: split (speaker in a rounded box at the bottom, visual on top) or cut-out
    over the B-roll? Or the editor chooses per scene (split when a chart or card is shown, cut-out when it is B-roll)?
25. Ref 22, music: the clip's music is liked, but we cannot copy a track. Where does our music come from (a licensed
    library, free music with a licence we record, or none for now)? Today the pipeline has no music tool.

---

## Answers (confirmed by him, in the question round)
Round 1 (28 Nov 2026), each answer was a choice between options given by the editor:
- Q3 zoom cap: **keep 1.2x** (720p source).
- Q6, Q10, Q14, Q18, Q24 base layout: **the editor chooses per scene**: split when a chart or card is shown, presenter full
  frame when he only talks, cut-out over B-roll when it is B-roll. No fixed share. (This replaces the old "split at
  least 90 %" idea of Ref 3 as a hard rule, and the old "presenter 60 % / inserts 40 %" line in `explainer.md`; Q7 and Q8 are settled by it.)
- Q11, Q12 safe zone and minimum sizes: **keep both** (x 90–930, y 220–1500; captions 54 px, headlines 72 px, chips 34 px).
- Q25 music: **no music for now**, a separate small step later.

Round 2 (28 Nov 2026):
- Q4, Q13 fonts: **closest free OFL fonts**. The editor tests 2–3 candidates on frames; he picks one sans and one italic serif.
- Q16, Q23 real brands, his words: "premium icons and svgs use honge". Editor's reading (to confirm in round 3): our cards use
  icons and SVG drawings of our own, no other company's name or logo. What "premium" means for the licence is not settled; see Q20.
- Q15 B-roll supply: **add Pexels** next to Pixabay (the tool already supports it; each clip's licence recorded in `library.json`).
- Q19, Q21 captions: **2–3 words at a time, words pop in** (no fade, no blur-in).

Round 3 (28 Nov 2026):
- Q20 icons: **free open-licence set now (Lucide, ISC)**; a paid "premium" pack only later, after the editor reads its licence
  and he chooses the pack. This also settles Q16/Q23: our cards use our own icons and SVG drawings, no other company's logo.
- Q22 shader effects, his words: "licence ki mkc jaha se mile use karo" (roughly: do not worry about the licence, take it from wherever
  it is available). **Editor's decision, not followed as said:** the quality bar says licensed assets only, so an unlicensed shader
  is not used. Instead the editor reads the licence of the HyperFrames registry items (research only); if it allows use, they are
  used; if it is not stated, the editor writes the effect itself. Nothing is built in this step.
- Q17 voice-only scenes: **yes, up to 3.5 s** (B-roll full screen, speaker off screen); longer than 3.5 s the speaker comes back.
- Q5 sizes: **title 96 px, captions 80 px** (about 83 %).

Round 4 (28 Nov 2026), the last one. All 25 questions are now answered:
- Q1 Ref 1, liked most: **circles and icons, thin arrows, floating words** (not the light grey ground as a point of its own).
- Q2 size and colour: **at most 3 sizes and 1 accent colour in one phrase**.
- Q9 Ref 3 chips animation, his words: "animation sahi samjhe aur abhi banao bad mein nhi". The editor's reading was right, and it goes
  **into the first version** (chips one after another under a photo, then a box with a label around the object).
