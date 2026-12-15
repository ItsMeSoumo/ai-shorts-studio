## Fixed rules (added by the app to every style; marketing cannot edit or remove them, ADR-0023, ADR-0024)

A style sets the look. It cannot change these rules. **Every limit's number is written here and only here**; other
files point to this page. When the style disagrees with them, these win, in this order: compliance
(`training/06_compliance.md`) > identity (`training/02_brand_sheet.md`) > these limits > the style.

### Content and rights
- No number, price, rate or saving on screen without a source in small type (or the word "illustrative").
- General education only: no personal-advice framing.
- No other company's name, logo, brand UI or mascot, and no real person, client name, address or document other
  than presenter.
- Only assets whose licence is recorded (`library/library.json`, `assets/`). No music without a licence.
- References are study material only: never reuse their footage, audio, graphics, title wording or exact look.
  `reference_use` notes in the header say what to learn from each reference and what to leave out.
- Never change the meaning of the presenter's words; caption words match what he said.

### Limits (a style may go above a minimum, never below; QA measures each one)
| Limit | Value |
|---|---|
| Safe zone, 1080x1920 | every word and the product inside x 120–888 and y 288–1248; right edge 780 below y 840 (the action rail); burned-in captions end at or above y 1248 |
| Captions | ≥ 54 px |
| Hook or headline | ≥ 72 px |
| Body text | ≥ 48 px |
| Chips and labels | ≥ 34 px |
| the presenter's keyed video | never above 1.2x its native size (720p source) |
| Loudness | −14 LUFS ±1 integrated, true peak ≤ −1.5 dBTP, on the final MP4 |
