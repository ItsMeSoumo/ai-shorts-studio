# Fonts: licence record

| File | Family | Licence | Source | Commit | Date downloaded | SHA-256 |
|---|---|---|---|---|---|---|
| `Fraunces[SOFT,WONK,opsz,wght].ttf` | Fraunces (variable serif; titles, numbers) | SIL Open Font License 1.1 (`Fraunces-OFL.txt`) | https://github.com/google/fonts/tree/4024282d9b0cffcdb8e3024560862746178d741f/ofl/fraunces | `4024282d9b0cffcdb8e3024560862746178d741f` (2026-02-27) | 2026-11-24 | `177ff6c0f14e5550a3c624247cd1189611d4eb65d000b14944c63d967958abbb` |
| `Nunito[wght].ttf` | Nunito (variable rounded sans; captions, labels) | SIL Open Font License 1.1 (`Nunito-OFL.txt`) | https://github.com/google/fonts/tree/8b0a1d0f5983c89bc2b93f1b5fb55f9e252744b5/ofl/nunito | `8b0a1d0f5983c89bc2b93f1b5fb55f9e252744b5` (2026-03-12) | 2026-11-24 | `bb55a5ca5c2042335b3991af27c4d0705d0ef41cac6164ac737fd8f2a1e85207` |
| `Inter[opsz,wght].ttf` | Inter (variable neo-grotesk sans; opsz 14–32, wght 100–900; titles, captions, punches) | SIL Open Font License 1.1 (`Inter-OFL.txt`) | https://github.com/google/fonts/tree/0b58fb370093f9a9f4ff785d94405710b79de67c/ofl/inter | `0b58fb370093f9a9f4ff785d94405710b79de67c` (2026-03-03) | 2026-11-26 | `29160a80ff49ddcab2c97711247e08b1fab27a484a329ce8b813d820dc559031` |
| `Inter-Italic[opsz,wght].ttf` | Inter Italic (same axes) | SIL Open Font License 1.1 (`Inter-OFL.txt`) | same as above | `0b58fb370093f9a9f4ff785d94405710b79de67c` | 2026-11-26 | `acd98e64795781b2058f07b18475e0ecee2a0fe2b42a49e2f9e37d0d6bf66ce6` |
| `PlayfairDisplay[wght].ttf` | Playfair Display (variable high-contrast serif; wght 400–900) | SIL Open Font License 1.1, Reserved Font Name "Playfair Display" (`PlayfairDisplay-OFL.txt`) | https://github.com/google/fonts/tree/f4f3b47f2c7e88edeb26d0127d314f75be2b1bb3/ofl/playfairdisplay | `f4f3b47f2c7e88edeb26d0127d314f75be2b1bb3` (2026-11-18) | 2026-11-26 | `c40f2293766a503bc70cce9e512ef844a4ccb7cbcde792fe2ea31d191917d8d6` |
| `PlayfairDisplay-Italic[wght].ttf` | Playfair Display Italic (wght 400–900; `serif-punch`) | same as above | same as above | `f4f3b47f2c7e88edeb26d0127d314f75be2b1bb3` | 2026-11-26 | `a5e26dc5e2e77fb2803a0bf02fd4f81ee136ec8dea863ccdb0c59a263b21378b` |
| `SpaceGrotesk[wght].ttf` | Space Grotesk (variable sans; wght 300–700; Shorts Studio titles and numbers, as on the website) | SIL Open Font License 1.1 (`SpaceGrotesk-OFL.txt`) | https://github.com/google/fonts/tree/00a38a53f92aef923b9353f40128e8f4552ddae4/ofl/spacegrotesk | `00a38a53f92aef923b9353f40128e8f4552ddae4` (2026-04-24) | 2026-12-02 | `acad6de1fc93436f5c0f1f4137751ef04f1aea3063e7036535970ffcfbd79f72` |
| `Manrope[wght].ttf` | Manrope (variable sans; wght 200–800; FBA titles and numbers, as on the website) | SIL Open Font License 1.1 (`Manrope-OFL.txt`) | https://github.com/google/fonts/tree/b31870aff700ab7a1d74fa0c6887d95beb9e0037/ofl/manrope | `b31870aff700ab7a1d74fa0c6887d95beb9e0037` (2026-09-14) | 2026-12-03 | `3ae11c49db0455a3cc33e37d380f20fdb8c7f8b41dc07625c177e3d87a9d6ae6` |
| `DejaVuSans.ttf` | DejaVu Sans Book (eXp body text; free stand-in for Verdana) | Bitstream Vera licence + public-domain DejaVu changes (`DejaVuSans-LICENSE.txt`) | https://github.com/dejavu-fonts/dejavu-fonts/releases/tag/version_2_37 (`dejavu-fonts-ttf-2.37.zip`) | release `version_2_37` | 2026-12-03 | `7da195a74c55bef988d0d48f9508bd5d849425c1770dba5d7bfc6ce9ed848954` |
| `DejaVuSans-Bold.ttf` | DejaVu Sans Bold | same as above | same as above | release `version_2_37` | 2026-12-03 | `e6476c1b80502924294eed40894c5b18e06c181444ca953e5334262df9c27724` |

OFL 1.1 allows use in videos (including commercial) and embedding; the font files themselves may not be sold on their own.
Approved for Shorts Studio experiments by Studio Reviewer, 2026-11-24 (brand sheet "Temporary" fonts).
Inter and Playfair Display added 2026-11-26 on Soumodeep's approval, as type-palette options for the styles
(see `training/styles/explainer.md`). Sizes and SHA-256 were checked against the GitHub API, and both rendered in a Pillow test.
Manrope (FBA) and DejaVu Sans (eXp) added 2026-12-03 on Soumodeep's approval (ADR-0030 follow-up). eXp's brief asks for
Verdana, a Microsoft font whose licence does not allow shipping it in our image; DejaVu Sans (from Bitstream Vera, close in
shape and width) stands in. The Bitstream Vera licence allows use, embedding and redistribution; the fonts may not be sold
on their own, and a modified copy must be renamed.
Reserved Font Name: a modified Playfair Display may not be called "Playfair Display". Final brand fonts are still `TODO` in `training/02_brand_sheet.md`.
