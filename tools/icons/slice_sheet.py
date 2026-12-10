#!/usr/bin/env python3
"""Cuts a generated icon sheet (6 icons, 3 x 2 grid, flat magenta background) into
per-tier item icons with transparency.

Usage: tools/icons/slice_sheet.py <sheet.png|jpg> <item_base> [--size 128]
  e.g. tools/icons/slice_sheet.py ore.jpg ore  ->  game/assets/icons/items/ore_t1.png ... ore_t6.png

Grid order: top row T1 T2 T3, bottom row T4 T5 T6 (see docs/ICON_PROMPTS.md).
Background removal: the magenta region connected to the cell border is cut out, then
edge and glow pixels are un-mixed from magenta (alpha + colour), so soft glows keep
their own colour instead of a pink fringe. All six icons are cropped to one shared
box, so the relative sizes between tiers are kept.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

MAGENTA = np.array([255.0, 0.0, 255.0])
BG_TOL = 90.0      # colour distance to magenta still counted as plain background
SOFT_BAND = 24     # px around the cut where pixels are un-mixed from the background
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "game", "assets", "icons", "items")


def dilate(mask: np.ndarray, steps: int = 1) -> np.ndarray:
    """4-neighbour binary dilation."""
    m = mask.copy()
    for _ in range(steps):
        g = m.copy()
        g[1:] |= m[:-1]
        g[:-1] |= m[1:]
        g[:, 1:] |= m[:, :-1]
        g[:, :-1] |= m[:, 1:]
        m = g
    return m


def flood_from_border(allowed: np.ndarray) -> np.ndarray:
    """Pixels of `allowed` connected to the image border."""
    seed = np.zeros_like(allowed)
    seed[0], seed[-1], seed[:, 0], seed[:, -1] = allowed[0], allowed[-1], allowed[:, 0], allowed[:, -1]
    while True:
        grown = dilate(seed, 1) & allowed
        if (grown == seed).all():
            return seed
        seed = grown


def cut_cell(rgb: np.ndarray) -> np.ndarray:
    """RGBA float array (0..1) for one cell."""
    dist = np.linalg.norm(rgb - MAGENTA, axis=2)
    near = dist < BG_TOL
    # Only background reachable from the border (magenta-ish details inside stay).
    bg = flood_from_border(near)
    # Un-mix a band around the object: pixel = a * fg + (1 - a) * magenta.
    # "Magentaness" m = min(R, B) - G is 255 on the background and ~0 on neutral/most colours.
    band = dilate(bg, SOFT_BAND) & ~bg
    m = np.clip(np.minimum(rgb[..., 0], rgb[..., 2]) - rgb[..., 1], 0, 255) / 255.0
    alpha = np.ones(dist.shape)
    alpha[bg] = 0.0
    alpha[band] = np.clip(1.0 - m[band], 0.0, 1.0)
    a = np.maximum(alpha, 1e-3)[..., None]
    fg = (rgb - (1.0 - a) * MAGENTA) / a
    fg = np.where(band[..., None], np.clip(fg, 0, 255), rgb)
    # Drop faint specks (JPEG noise) and lift barely-visible halo pixels to nothing.
    alpha[alpha < 0.06] = 0.0
    return np.dstack([fg / 255.0, alpha])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet")
    ap.add_argument("base")
    ap.add_argument("--size", type=int, default=128)
    ap.add_argument("--out", default=OUT_DIR)
    args = ap.parse_args()
    img = np.asarray(Image.open(args.sheet).convert("RGB")).astype(np.float64)
    h, w = img.shape[:2]
    cells = []
    for row in range(2):
        for col in range(3):
            y0, y1 = round(row * h / 2), round((row + 1) * h / 2)
            x0, x1 = round(col * w / 3), round((col + 1) * w / 3)
            cells.append(cut_cell(img[y0:y1, x0:x1]))
    # One shared square crop (relative to the cell) for all six: keeps tier sizes.
    ch = min(c.shape[0] for c in cells)
    cw = min(c.shape[1] for c in cells)
    union = np.zeros((ch, cw), bool)
    for c in cells:
        union |= c[:ch, :cw, 3] > 0.05
    ys, xs = np.nonzero(union)
    if len(ys) == 0:
        print("no icons found", file=sys.stderr)
        return 1
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    side = max(ys.max() - ys.min(), xs.max() - xs.min()) * 1.06 + 4
    os.makedirs(args.out, exist_ok=True)
    for i, c in enumerate(cells):
        rgba = Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8), "RGBA")
        box = (round(cx - side / 2), round(cy - side / 2), round(cx + side / 2), round(cy + side / 2))
        icon = rgba.crop(box).resize((args.size, args.size), Image.LANCZOS)
        path = os.path.join(args.out, f"{args.base}_t{i + 1}.png")
        icon.save(path, optimize=True)
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
