#!/usr/bin/env python3
"""Cut a 3 x 2 Gemini UI sheet (magenta background) into separate UI textures.

Usage: python3 tools/ui/slice_ui.py concept-art/ui-sheets/ui_frames.jpg ui_frames

Each element is un-mixed from the magenta (same algorithm as item icons), cropped to its
own bounds and saved at half the source size to game/assets/ui/<name>.png. The theme
draws them as nine-patches (see game/ui/theme/nine_patch_style.gd), so they only need to
be big enough for crisp corners on high-DPI phones.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "icons"))
from slice_sheet import BG_TOL, MAGENTA, cut_cell  # noqa: E402

# Sheet -> element names in grid order (top row left to right, then bottom row).
SHEETS = {
    "ui_frames": ["window_wood", "panel_stone", "card_parchment", "plaque_wood", "tooltip_dark", "close_round"],
    "ui_buttons": ["btn_gold", "btn_wood", "btn_green", "btn_red", "btn_stone", "btn_steel"],
    "ui_slots": ["slot_stone", "slot_gold", "medallion_bronze", "tab_active", "tab_inactive", "bar_frame"],
}
GLOW = {"slot_gold"}  # elements with a soft glow halo (strong-glow un-mix)
SCALE = 0.5
MIN_RUN = 12  # px of opaque pixels a row/column needs to count as the element
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "game", "assets", "ui")


def find_elements(img: np.ndarray, count: int) -> list:
    """Bounding boxes (y0, y1, x0, x1) of the `count` largest blobs that are not magenta,
    in reading order (top row left to right, then the next row). Elements may be larger
    than a grid cell, so blobs are found instead of cutting a fixed 3 x 2 grid."""
    step = 4
    small = img[::step, ::step]
    mask = np.linalg.norm(small - MAGENTA, axis=2) > BG_TOL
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
    rows = [boxes[:cut], boxes[cut:]]
    return [b for row in rows for b in sorted(row, key=lambda b: b[2])]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet")
    ap.add_argument("base", choices=sorted(SHEETS))
    ap.add_argument("--out", default=OUT_DIR)
    args = ap.parse_args()
    img = np.asarray(Image.open(args.sheet).convert("RGB")).astype(np.float64)
    h, w = img.shape[:2]
    names = SHEETS[args.base]
    boxes = find_elements(img, len(names))
    if len(boxes) < len(names):
        print(f"found {len(boxes)} elements, expected {len(names)}", file=sys.stderr)
        return 1
    os.makedirs(args.out, exist_ok=True)
    for name, (y0, y1, x0, x1) in zip(names, boxes):
        m = 40  # margin of background around the element for the soft-edge un-mix
        y0, y1, x0, x1 = max(y0 - m, 0), min(y1 + m, h), max(x0 - m, 0), min(x1 + m, w)
        c = cut_cell(img[y0:y1, x0:x1], name in GLOW)
        # Bounds from rows/columns with a real run of opaque pixels, so stray JPEG
        # specks on the background don't widen the crop.
        solid = c[..., 3] > 0.5
        ys = np.nonzero(solid.sum(axis=1) >= MIN_RUN)[0]
        xs = np.nonzero(solid.sum(axis=0) >= MIN_RUN)[0]
        pad = 2
        c = c[max(ys.min() - pad, 0):ys.max() + pad + 1, max(xs.min() - pad, 0):xs.max() + pad + 1]
        rgba = Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8), "RGBA")
        size = (max(1, round(rgba.width * SCALE)), max(1, round(rgba.height * SCALE)))
        rgba = rgba.resize(size, Image.LANCZOS)
        path = os.path.join(args.out, f"{name}.png")
        rgba.save(path, optimize=True)
        print(f"{name}.png {size[0]}x{size[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
