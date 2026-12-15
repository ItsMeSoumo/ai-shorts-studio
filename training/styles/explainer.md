---
id: explainer
name: Explainer
status: approved
best_for: explaining what something involves or how it works; checklists, "what you actually pay for", simple sums; clips where each idea can be drawn as a simple picture
avoid_for: emotional stories with no concrete parts (use kinetic-story); clips where presenter never names a concrete thing
reference:   # every reference this style learned from (explainer-taste.md, 2026-11-28/29); the first is the main one
  - ishan_sharma_SN1pPQg-5PU
  - ishan_sharma_5HPfF6mCq2I
  - opus_split_maps
  - opus_blurred_serif
  - opus_wood_serif
  - opus_founder_archive
  - opus_bluewall_growth
  - opus_cobalt_cards
  - opus_bookshelf_glass
  - opus_monitor_course
  - opus_orange_accent
  - opus_fast_paper
  - opus_restaurant_doc
  - opus_ringlight_red
  - opus_story_arc
effects: [open]   # ADR-0015: no block or effect list; each scene is designed freely (training/RUNBOOK_OPEN.md)
music: ["calm", "warm", "hopeful"]   # ADR-0028: moods of the licensed music bed; none = no music
sfx: true                            # ADR-0028: our own soft SFX on the graphics that land (tools/sfx.py)
last_reviewed: 2026-11-29
---
# Style: Explainer (editorial)

The look chosen after reviewing clip_01 v1, v2 and v3 (2026-11-29). Every scene is designed freely in
`work/open/` (ADR-0015); this page sets the look, the story discipline and the limits, not the scenes.

## 1. Story first (the top priority)
Before any design, write in `work/ACTION_SCRIPT.md`:
- **One sentence:** the change the viewer goes through, from the first line to the last.
- **Each passage** (for example hook, pressure, the turn, the personal question, the needs, the payoff): what the viewer
  believes before, what they believe after, and the one visual that causes that change.
- **Every visual must change a relation** (found, crowded, gone, returned, compared), not just add a card. Drop any
  visual that does not move the story forward, even if it looks good. presenter alone on screen is fine when he carries
  the line.
- In `qa/REVIEW.md`, judge "Expression and fact" first: **can a viewer follow the story with the sound off?**

## 2. Look
| Element | Rule |
|---|---|
| Ground | Light warm `#F2F1EA`, plain. No navy ground, no texture or decoration added only to fill space |
| Text | Dark `#1C1C1E`; secondary grey for lead-in words |
| Accent | One navy `#1E3A6E` per short, for the accent word, drawings and markers |
| Type | Inter (sans) + Playfair Display italic for the one accent word in a phrase (`assets/fonts/`) |
| Drawings | Self-made flat line drawings in navy on the ground (house, people, pin, building); one recurring object can carry the whole story (clip_01: the house). Icons from `assets/icons/lucide/` only, inlined in your own SVG |
| B&W | presenter in black and white (`filter: grayscale(1)`) on the pressure or the turning line; at most twice per short |

## 3. Captions: editorial kinetic type
- No caption band. A small grey **lead-in** plus a big black **key word or phrase**, each word landing on the frame it is
  spoken (word times from `edit/words_final.json`).
- The accent word in Playfair italic navy. In one phrase: at most 3 sizes and 1 accent colour.
- Sizes at least the Fixed rules' minimums; this style draws labels in drawings at 56 px or more. Text sits
  top-left, above the visual and above the presenter's head; never over his face.
- Calm and clean: few words on screen (1–3 lines of 2–6 words), no boxes behind words. It must look planned, never
  loud. Words appear on the frame they are spoken; no fade or blur-in on caption words.
- **No permanent title.** The payoff line (clip_01: "Same address. Not the same decision.") appears at the end only.
- Caption text exactly as the transcript; listen-list words are "pending human", never guessed.

## 4. Layouts (the editor chooses per passage)
| Layout | Use it when | Rules |
|---|---|---|
| **presenter talks** | He carries the line; no visual is needed | Full-bleed cut-out from the key on the light ground. Big and close on the hook and punch lines. On talk-only lines keep him **large**, so the frame never looks empty: a small presenter with one small word above him is a fault (v3) |
| **Full-screen visual** | A drawing or animation shows what he says | The visual takes the **whole 1080x1920 frame**, edge to edge; no small card or box in the middle. **presenter is hidden; only his voice plays.** He comes back when the visual ends |
| **Full-screen B-roll** | A licensed clip shows what he says | Cover crop to 9:16, edge to edge, no card, border or frame. **presenter hidden; voice only.** If the crop looks soft (a 1080p landscape clip needs about 1.8x), do not use it full-screen; say so in `qa/REVIEW.md` |

- Each visual or B-roll moment 2.5–7 s, landing on the spoken keyword (−0.15 / +0.2 s).
- Every frame shows something meaningful: no near-empty frame with a lone word (v2, ~21 s).

## 5. Camera on presenter
- Change his size **only on hard source cuts and on 2–3 punch lines**, within the Fixed rules' scale cap. No slow
  push on every long line.

## 6. B-roll
- Only where it shows what he says; 3–4 moments in a ~45 s short.
- Licensed stock from `library/` only (Pixabay, Pexels), each licence in `library/library.json`. Copy what you use
  into the job folder and list it in `open.assets`. No other company's brand visible.

## 7. Limits
- Safe zone, sizes, loudness and sourcing: the Fixed rules (added below this style in every job).
- **Frame fill (QA row 13b):** the empty band at the top of the plain light ground is expected in this look. Say so in
  `RESULT.json`; never add decoration only to pass the check.
- Sound: the `music:` and `sfx:` settings in the header (RUNBOOK_OPEN step 4). Music is a soft bed under the voice;
  SFX are rare and soft, never a "money" sound.

## 8. Process rules for this style
- Write `qa/REVIEW.md` with the rubric **before** the render; do not render while "Expression and fact" or "Rhythm and
  readability" says "needs change".
- Deliver with `python -I tools/deliver.py run jobs/<job-id>`.

## 9. Taste (from the taste training on 22 clips, `explainer-taste.md`)
- **The principle:** code gives the safety checks; you decide scene by scene what shows the meaning of the line.
  No look is forced on every scene. Log every choice with one line of why in `EDIT_LOG.md`.
- Scene changes: carry an element across, build in steps, or change one relation of the same object. Plain hard cuts
  are fine at a new idea.
- Ideas he liked (material, not templates: draw your own version only when it shows the line):

| Idea | From the taste training |
|---|---|
| A list that writes itself on the spoken items | Ref 21, Ref 18 |
| A sourced amount that assembles in parts | Ref 19 |
| A self-made flat scene that builds as he speaks (people, home, costs) | Ref 1 |
| Circles with icons around one subject, thin arrows drawing in, floating words | Ref 1, Q1 |
| Chips one after another, then a label drawn round the object | Ref 3.2, Q9 |
| A data card that builds, numbers count up, an outline round the row that matters (sourced figures only) | Ref 16, 18, 21 |
| Big serif words for the key takeaway, presenter in black and white | Ref 2 |
| Icon tiles in pairs or rows, one icon set (Lucide, `assets/icons/lucide/`) | Ref 12, Q20 |

## Do not
- Take anything from the clips he rejected in the taste training (lamp_money, office_desk, window_serif,
  quiet_office, teal_words, red_caps).
- An "AI-made" look: glowing dots, glass cards, floating thumbnails.
- Use the reference's illustrations, title wording or emoji.
- Show another company's name or logo, or a real person's face other than presenter.
- Use any asset (font, icon, clip, music, shader) whose licence we have not recorded.
- Put a number on screen without a source.

## Change log
- 2026-11-25: created as a draft from the reference (Ishan Sharma, SN1pPQg-5PU).
- 2026-11-26 – 11-28: options, fonts, split layout, taste training on 22 clips (`explainer-taste.md`).
- 2026-11-29: rewritten for frame `open` (ADR-0015) after clip_01 v1–v3. Removed the block effect ids, the split and
  letterbox frames, the navy ground and the fixed title. Added: story first, the light editorial look and kinetic
  captions (v2), full-screen visuals and B-roll with presenter hidden, fewer camera moves (v3), presenter large on talk-only
  lines and no near-empty frames (v3 review). The 3.5 s cap on voice-only moments (taste Q17) is replaced by the
  full-screen rule (2.5–7 s per visual), decided on 2026-11-29.
- 2026-12-01: limit numbers moved to the Fixed rules (ADR-0024); the taste digest folded in as section 9 and the
  "Do not" list, so the editor reads one style file. Dropped the digest's "never fast_paper, restaurant_doc"
  (skipped then for asset licences): both are references now, and the Fixed rules already forbid reusing footage.
