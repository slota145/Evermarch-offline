#!/usr/bin/env python3
"""Cut a 3 x 2 Gemini UI sheet (magenta background) into separate UI textures.

Usage: python3 tools/ui/slice_ui.py concept-art/ui-sheets/ui_frames.jpg ui_frames
       python3 tools/ui/slice_ui.py concept-art/ui-sheets/skills_bow.jpg skills_bow

Sheets: UI frames/buttons/slots and HUD frames/icons (game/assets/ui), character
portraits (game/assets/portraits) and skill icons (game/assets/icons/skills, names
from tools/ui/skill_sheets.json). Portraits and skill icons are filled tiles: their
inside keeps the original pixels and only the edge band is un-mixed, so purple and
pink paint inside the picture is never mistaken for background.

Each element is un-mixed from the magenta (same algorithm as item icons), cropped to its
own bounds and saved at half the source size to game/assets/ui/<name>.png. The theme
draws them as nine-patches (see game/ui/theme/nine_patch_style.gd), so they only need to
be big enough for crisp corners on high-DPI phones.
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "icons"))
from slice_sheet import BG_TOL, MAGENTA, cut_cell, dilate, flood_from_border  # noqa: E402

# Sheet -> element names in grid order (top row left to right, then bottom row).
SHEETS = {
    "ui_frames": ["window_wood", "panel_stone", "card_parchment", "plaque_wood", "tooltip_dark", "close_round"],
    "ui_buttons": ["btn_gold", "btn_wood", "btn_green", "btn_red", "btn_stone", "btn_steel"],
    "ui_slots": ["slot_stone", "slot_gold", "medallion_bronze", "tab_active", "tab_inactive", "bar_frame"],
    "hud_frames": ["portrait_ring", "minimap_ring", "tier_badge", "zone_banner", "actionbar_frame", "name_plate"],
    "hud_icons_1": ["icon_bag", "icon_map", "icon_crafting", "icon_mount", "icon_interact", "icon_menu"],
    "hud_icons_2": ["icon_market", "icon_party", "icon_contracts", "icon_construction", "icon_skills", "icon_settings"],
    "logo": ["logo"],
    "portraits_1": ["portrait_%02d" % i for i in range(1, 7)],
    "portraits_2": ["portrait_%02d" % i for i in range(7, 13)],
}
ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
with open(os.path.join(os.path.dirname(__file__), "skill_sheets.json")) as f:
    SKILL_SHEETS = json.load(f)
SHEETS.update(SKILL_SHEETS)
TILE_EDGE = 6  # px of the tile's rim that is un-mixed; everything inside stays as painted


def sheet_config(base: str) -> tuple:
    """(output dir, target size: scale factor (<1) or longest side in px, tile mode)."""
    if base.startswith("portraits"):
        return os.path.join(ROOT, "game", "assets", "portraits"), 256, True
    if base in SKILL_SHEETS:
        return os.path.join(ROOT, "game", "assets", "icons", "skills"), 160, True
    if base.startswith("hud_icons"):
        return OUT_DIR, 128, False
    return OUT_DIR, SCALE, False
GLOW = {"slot_gold"}  # elements with a soft glow halo (strong-glow un-mix)
SCALE = 0.5
MIN_RUN = 12  # px of opaque pixels a row/column needs to count as the element
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "game", "assets", "ui")


def find_elements(img: np.ndarray, count: int, close: int = 0) -> list:
    """Bounding boxes (y0, y1, x0, x1) of the `count` largest blobs that are not magenta,
    in reading order (top row left to right, then the next row). Elements may be larger
    than a grid cell, so blobs are found instead of cutting a fixed 3 x 2 grid."""
    step = 4
    small = img[::step, ::step]
    mask = np.linalg.norm(small - MAGENTA, axis=2) > BG_TOL
    # Close small gaps so an element made of separate pieces (three menu bars) is one blob.
    # Only for icon sheets, whose cells are far apart.
    mask = dilate(mask, close)
    h, w = mask.shape
    seen = np.zeros_like(mask)
    blobs = []
    for sy, sx in zip(*np.nonzero(mask)):
        if seen[sy, sx]:
            continue
        stack = [(sy, sx)]
        seen[sy, sx] = True
        ys, xs = [], []
        while stack:
            y, x = stack.pop()
            ys.append(y)
            xs.append(x)
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        blobs.append((len(ys), min(ys) * step, (max(ys) + 1) * step, min(xs) * step, (max(xs) + 1) * step))
    blobs = sorted(blobs, reverse=True)[:count]
    boxes = [b[1:] for b in blobs]
    # Two rows: split at the largest gap between element centres.
    boxes.sort(key=lambda b: (b[0] + b[1]) / 2)
    cy = [(b[0] + b[1]) / 2 for b in boxes]
    gaps = [cy[i + 1] - cy[i] for i in range(len(cy) - 1)]
    cut = gaps.index(max(gaps)) + 1 if gaps else len(boxes)
    # A single row (skills_cloth: 3 icons) has no real gap: keep it whole.
    mean_h = sum(b[1] - b[0] for b in boxes) / max(len(boxes), 1)
    if not gaps or max(gaps) < mean_h / 2:
        cut = len(boxes)
    rows = [boxes[:cut], boxes[cut:]]
    return [b for row in rows for b in sorted(row, key=lambda b: b[2])]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet")
    ap.add_argument("base", choices=sorted(SHEETS))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    img = np.asarray(Image.open(args.sheet).convert("RGB")).astype(np.float64)
    h, w = img.shape[:2]
    names = SHEETS[args.base]
    out_dir, size_spec, tile = sheet_config(args.base)
    out_dir = args.out or out_dir
    # Pieces of one element (menu bars; the logo's crest, letters and line) are merged.
    close = {"logo": 24}.get(args.base, 10 if args.base.startswith("hud_icons") else 0)
    boxes = find_elements(img, len(names), close)
    if len(boxes) < len(names):
        print(f"found {len(boxes)} elements, expected {len(names)}", file=sys.stderr)
        return 1
    os.makedirs(out_dir, exist_ok=True)
    for name, (y0, y1, x0, x1) in zip(names, boxes):
        m = 40  # margin of background around the element for the soft-edge un-mix
        y0, y1, x0, x1 = max(y0 - m, 0), min(y1 + m, h), max(x0 - m, 0), min(x1 + m, w)
        cell = img[y0:y1, x0:x1]
        c = cut_cell(cell, name in GLOW)
        if tile:
            inside = ~flood_from_border(np.linalg.norm(cell - MAGENTA, axis=2) < BG_TOL)
            core = ~dilate(~inside, TILE_EDGE)
            c[core, :3] = cell[core] / 255.0
            c[core, 3] = 1.0
        # Bounds from rows/columns with a real run of opaque pixels, so stray JPEG
        # specks on the background don't widen the crop.
        solid = c[..., 3] > 0.5
        ys = np.nonzero(solid.sum(axis=1) >= MIN_RUN)[0]
        xs = np.nonzero(solid.sum(axis=0) >= MIN_RUN)[0]
        pad = 2
        c = c[max(ys.min() - pad, 0):ys.max() + pad + 1, max(xs.min() - pad, 0):xs.max() + pad + 1]
        rgba = Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8), "RGBA")
        k = size_spec if size_spec < 1 else size_spec / max(rgba.width, rgba.height)
        size = (max(1, round(rgba.width * k)), max(1, round(rgba.height * k)))
        rgba = rgba.resize(size, Image.LANCZOS)
        path = os.path.join(out_dir, f"{name}.png")
        rgba.save(path, optimize=True)
        print(f"{name}.png {size[0]}x{size[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
