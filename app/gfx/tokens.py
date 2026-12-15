"""Brand tokens: the fixed identity layer. Values come from training/02_brand_sheet.md ("Temporary") and the
renderer bench (Tests C-F). Change them here, never inside a block."""
from __future__ import annotations

WIDTH, HEIGHT, FPS = 1080, 1920, 30

# Colours (02_brand_sheet.md, temporary values)
NAVY0, NAVY1 = "#0B1B3A", "#132C5C"
GOLD, PEACH, CORAL = "#F0CC6C", "#F0B478", "#E43C54"
WHITE = "#FFFFFF"

# Type: Inter (OFL, assets/fonts/LICENCES.md). Copied into each project as assets/fonts/Inter.ttf.
FONT_FAMILY = "Inter"
FONT_SOURCE = "assets/fonts/Inter[opsz,wght].ttf"
FONT_PROJECT_PATH = "assets/fonts/Inter.ttf"
CAPTION_SIZE = 54          # craft rule 6: captions >= 54 px
# Serif for `serif-punch` only (explainer type palette): Playfair Display italic, OFL
SERIF_FAMILY = "Playfair Display"
SERIF_SOURCE = "assets/fonts/PlayfairDisplay-Italic[wght].ttf"
SERIF_PROJECT_PATH = "assets/fonts/PlayfairItalic.ttf"
ACCENTS = {"gold": GOLD, "peach": PEACH, "coral": CORAL, "white": WHITE}

# Letterbox frame (explainer `letterbox-title`): title bar, a 5:4 panel for the presenter's uncut camera, caption bar
TOP_BAR_H = 560            # logo band y 205-300 stays empty; title at y ~320-540
PANEL_Y0, PANEL_Y1 = 560, 1424
PANEL_H = PANEL_Y1 - PANEL_Y0   # 864 = 720 * 1.2

# Safe zone (craft rule 5) and the caption band below the chin
SAFE_X0, SAFE_X1, SAFE_Y0, SAFE_Y1 = 90, 930, 220, 1500
CAPTION_TOP, CAPTION_HEIGHT = 1440, 60
# Letterbox captions: 80 px cannot fit the bar above y 1500, so 60 px in a 72 px pill at y 1428-1500 (job 4b18d1)
LETTERBOX_CAPTION = {"size": 60, "top": 1428, "height": 72, "max_chars": 22}

# Split frame (explainer `split-layout`, taste Ref 22 / Q24): while a visual plays it sits on top and presenter moves
# into a rounded box below it (about 88 % of the width), with one caption line between the two. When he only talks
# (SOLO) he fills the 5:4 panel (720 px x 1.2) and the topic title sits above him. Moves follow craft rule 9a.
SPLIT_VISUAL = (65, 220, 1015, 1030)      # x0, y0, x1, y1 of the visual pane (inside the safe zone, y >= 220)
SPLIT_BOX = (65, 1150, 1015, 1690)        # presenter in SPLIT: 950 x 540; face in the top half stays above y 1500
SOLO_BOX = (0, 520, 1080, 1384)           # presenter in SOLO: 1080 x 864
SPLIT_RADIUS = 36
SPLIT_CAPTION = {"size": 80, "height": 96, "max_chars": 17, "split_top": 1042, "solo_top": 1396}
TITLE_TOP, TITLE_HEIGHT = 250, 250        # topic title band in SOLO (above the panel)
FACE_Y_SHARE = 0.48                       # the presenter's face centre, as a share of the source height (measured on 4b18d1)
FACE_IN_BOX = 0.5                         # ... is placed at this share of the box height in SPLIT
SPLIT_SCALE = 1.0                         # zoom in the box: head and shoulders with room above (taste Ref 22)

# Presenter cutout (kinetic-story layout): bottom-anchored, fades into the ground; never above 1.2x the source
PRESENTER_BOTTOM = 1600
MAX_PRESENTER_SCALE = 1.2
LAYOUT_STATES = {"FULL": {"scale": 1.12, "y": 0}, "SHARE": {"scale": 1.0, "y": 20}}
SLOW_PUSH = 0.03           # craft rule 9a: 2-4 % push on a long line
LAYOUT_MOVE_SECONDS = 0.5  # craft rule 9a: 0.4-0.6 s, power2.inOut
LAYOUT_MOVE_LEAD = 0.14    # starts 0.10-0.15 s before the graphic lands
MIN_LAYOUT_GAP = 2.0       # at most one layout move per ~2 s
PUNCH_WIDE = 1 / 1.08      # letterbox punch-in: the wide framing, relative to the tight 1.2x panel framing
MIN_PUNCH_GAP = 3.0        # never two punch-ins within ~3 s


def font_face() -> str:
    return (f"@font-face {{ font-family: '{FONT_FAMILY}'; src: url('{FONT_PROJECT_PATH}') format('truetype'); "
            "font-weight: 100 900; font-style: normal; } "
            f"@font-face {{ font-family: '{SERIF_FAMILY}'; src: url('{SERIF_PROJECT_PATH}') format('truetype'); "
            "font-weight: 400 900; font-style: italic; }")
