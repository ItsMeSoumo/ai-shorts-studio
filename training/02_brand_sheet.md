# 02 Brand sheet: how a Shorts Studio short looks and sounds

Status: **v2, identity only; styles live in `styles/`. Identity (logo, final colours, fonts, CTA) still `TODO`.**
Experiments may run with the temporary values below. A production job needs every `TODO` filled.

This file is the **identity layer**: what stays the same in every short, whatever the style.
Since ADR-0018 §6 marketing owns the creative side: where a style (or marketing's notes) says otherwise, it wins,
except the **Fixed rules** (`styles/_FIXED.md`: compliance, safe zone, minimum text sizes, licensed assets,
the presenter's scale cap, loudness; their numbers are written only there).
The **look and motion** of each short come from one style file in `styles/` (see `styles/README.md`).

## Goal of every short
presenter explains one property decision clearly and calmly, so an Australian home buyer or investor trusts
Shorts Studio and wants to watch more. Calm expert, not hype. Teach one idea per short.

## Styles
Pick one style per short from `styles/` (`explainer`, `kinetic-story`, `open`, and any added later). The job
brief names it (`style: <id>`); `auto` or no style means `explainer`.

## Rules for every style
| Element | Rule |
|---|---|
| Hook | the presenter's strongest **confirmed** line on screen by 1.0 s |
| Numbers | Only sourced numbers (`06_compliance.md`) |
| Captions | At least the Fixed rules' minimum, words land on the spoken word, inside the safe zone. The style sets the treatment (explainer: editorial kinetic type, no band) |
| Framing | Source is 720p, so presenter stays within the Fixed rules' scale cap |
| Illustrations | Simple icons we make ourselves (house, key, calendar, coins). No stock with logos |
| Ending | Stop 0.3–1.0 s after the last word on a summary title. `TODO` CTA line, approved by Soumodeep |
| Length | 30–60 s |

## Identity
| Item | Value |
|---|---|
| Logo | `TODO` file in `assets/logo/` (SVG or PNG with transparency). Until then keep y 205–300 empty |
| Brand colours | `TODO` from the logo or website. **Temporary (chosen by Soumodeep 2026-11-29 from clip_01 v2):** light warm ground `#F2F1EA`, text `#1C1C1E`, one navy accent `#1E3A6E`. The old navy-ground values (`#0B1B3A`→`#132C5C`, peach, gold, coral) stay only for styles that still name them (kinetic-story) |
| Fonts | `TODO` final licence-checked pair. **Temporary:** Inter (sans) + Playfair Display italic (accent word), both OFL, in `assets/fonts/` |
| Background | Set by the style. Explainer: presenter keyed onto the plain light ground. `TODO` decide whether to use a real, owned photo of an office or home interior instead (must be the studio's own or licensed) |

## Captions (detail)
- Clean verbatim: fix small slips ("sometime" → "sometimes"), never change meaning.
- Hide captions while a big title says the same words.
- Also export `captions.srt` for YouTube.

## Pace
- Remove pauses over ~0.4 s; never cut inside a word.
- No static frame over ~3 s.

## Sound
- Voice first, at the Fixed rules' loudness.
- The reference seems to use a continuous soft bed. For us: no music until a licensed track is chosen (`TODO`). If used, ~20 dB under the voice.
- SFX: soft pop/tick when a graphic lands, soft whoosh on title moves (peak ≥ 0.15 s before the next word). Only licensed or self-made sounds.

## Change log
- 2026-11-24: draft from VenomsTech guides, Ansh Mehra video and exp-01.
- 2026-11-24: style filled from the chosen reference (Ali Abdaal short), measured from frames, colours and loudness.
- 2026-11-25 (Studio Reviewer, approved by Soumodeep): split into identity (this file) and styles (`styles/`);
  the calm-teacher reference moved to `styles/calm-teacher.md`; caption size ≥ 54 px.
- 2026-11-29 (approved by Soumodeep after clip_01 v2/v3): temporary colours and fonts set to the light editorial look;
  caption treatment left to the style.
