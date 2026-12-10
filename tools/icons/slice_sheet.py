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
HOLE_TOL = 60.0    # enclosed regions this close to magenta are background too
SOFT_BAND = 24     # px around the background where soft edges are un-mixed
UNMIX_FROM = 0.12  # magenta share below this is the item's own colour (purples)
INNER_FROM = 0.22
PINK_HUE = (285.0, 350.0)  # hue range of glow + magenta mixes (stariron/nightsilk purples are ~260)
GLOW_MAX_A = 0.5   # split only pixels that are at most this opaque as a glow
GLOW_BAND = 70     # px from the background where pink glow halos are split
# Strong-glow mode for magic items whose light/mist fills a wide halo (bright gold,
# icy mist): split also dense and violet-tinted mixes. Not for sheets with real pink or
# purple details (potions, ribbons, stariron), which it would discolour.
# Sheet -> tiers cut in strong-glow mode (None = all six). Mythril (T6) armour glows,
# but its T5 neighbour is purple stariron, so only T6 there.
GLOW_SHEETS = {"fire_staff": None, "frost_staff": None, "holy_staff": None,
               "plate_hands": {6}, "plate_feet": {6}, "plate_head": {6}, "plate_chest": {6},
               "horse": {6}, "ox": {6}}
GLOW_HUE = (255.0, 352.0)
# Sheets with clear glass: the magenta shows through it and tints it pink. There,
# pink-hued pixels inside the item get their magenta cast removed (pink -> neutral grey).
# Not for the red healing potion, whose crimson swirls sit near that hue.
GLASS_SHEETS = {"potion_energy", "potion_resist", "potion_might", "potion_swift", "potion_cleanse"}
GLOW_MAX_A_STRONG = 1.0
GLOW_BAND_STRONG = 260
GLOW_FADE = 1.7    # split glow alpha -> alpha ** GLOW_FADE  # inside the item only stronger magenta casts are un-mixed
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


def neutralize_glass(rgb: np.ndarray) -> np.ndarray:
    """Remove the pink cast magenta leaves in clear glass: pull R and B down to G."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = np.degrees(np.arctan2(np.sqrt(3.0) * (g - b), 2.0 * r - g - b)) % 360.0
    cast = np.clip(np.minimum(r, b) - g, 0, 255)
    pink = ((hue > PINK_HUE[0]) & (hue < PINK_HUE[1])).astype(np.float64)
    out = rgb.copy()
    out[..., 0] -= cast * pink
    out[..., 2] -= cast * pink
    return out


def cut_cell(rgb: np.ndarray, glow: bool = False, glass: bool = False) -> np.ndarray:
    """RGBA float array (0..1) for one cell."""
    dist = np.linalg.norm(rgb - MAGENTA, axis=2)
    # Plain background: the magenta reachable from the border plus enclosed holes
    # (gaps between stalks and flowers) that are just as magenta.
    bg = flood_from_border(dist < BG_TOL) | (dist < HOLE_TOL)
    # Un-mix everything else: pixel = a * fg + (1 - a) * magenta, where the magenta
    # share comes from m = min(R, B) - G (255 on the background, ~0 on neutral and most
    # colours). Small m is ignored so purple items (stariron, nightsilk) stay opaque;
    # glows and soft edges keep their own colour instead of a pink cast.
    m = np.clip(np.minimum(rgb[..., 0], rgb[..., 2]) - rgb[..., 1], 0, 255) / 255.0
    mix = np.clip((m - UNMIX_FROM) / (1.0 - UNMIX_FROM), 0.0, 1.0)
    near_bg = dilate(bg, SOFT_BAND)
    # Away from the background only clear magenta casts are un-mixed (glow inside the object).
    mix = np.where(near_bg, mix, np.where(m > INNER_FROM, mix, 0.0))
    alpha = 1.0 - mix
    # Coloured glows (fire, light) blend with magenta into pink halos that the m-based
    # un-mix cannot see. Near the background, pink-hued pixels are split into the
    # most transparent glow that still has a valid colour: a = max((255-R), G, (255-B)) / 255.
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = np.degrees(np.arctan2(np.sqrt(3.0) * (g - b), 2.0 * r - g - b)) % 360.0
    hue_rng, band, max_a = (GLOW_HUE, GLOW_BAND_STRONG, GLOW_MAX_A_STRONG) if glow else (PINK_HUE, GLOW_BAND, GLOW_MAX_A)
    pink = (hue > hue_rng[0]) & (hue < hue_rng[1]) & (m > 0.08) & dilate(bg, band)
    glow_a = np.maximum.reduce([(255.0 - r) / 255.0, g / 255.0, (255.0 - b) / 255.0])
    # Only clearly see-through mixes (glow_a low) are split; real pink details of an
    # item (glass, ribbons) are more opaque and keep their colour. Smooth hand-over.
    w = np.clip((max_a - glow_a) / 0.15, 0.0, 1.0) * pink
    alpha = alpha + w * (np.minimum(alpha, glow_a) - alpha)
    alpha[bg] = 0.0
    a = np.maximum(alpha, 1e-3)[..., None]
    fg = np.clip((rgb - (1.0 - a) * MAGENTA) / a, 0, 255)
    # A split glow reads as a soft light, not a coat of paint: show it fainter
    # (colour stays as un-mixed above), so pale halos don't muddy dark slots.
    alpha = alpha - w * (alpha - alpha ** GLOW_FADE)
    # Drop faint specks (JPEG noise).
    alpha[alpha < 0.06] = 0.0
    if glass:
        fg = neutralize_glass(fg)
    return np.dstack([fg / 255.0, alpha])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet")
    ap.add_argument("base")
    ap.add_argument("--size", type=int, default=128)
    ap.add_argument("--out", default=OUT_DIR)
    ap.add_argument("--glow", action="store_true", help="strong-glow mode (default for GLOW_SHEETS)")
    args = ap.parse_args()
    img = np.asarray(Image.open(args.sheet).convert("RGB")).astype(np.float64)
    h, w = img.shape[:2]
    cells = []
    for row in range(2):
        for col in range(3):
            y0, y1 = round(row * h / 2), round((row + 1) * h / 2)
            x0, x1 = round(col * w / 3), round((col + 1) * w / 3)
            tier = row * 3 + col + 1
            tiers = GLOW_SHEETS.get(args.base, set())
            glow = args.glow or (args.base in GLOW_SHEETS and (tiers is None or tier in tiers))
            cells.append(cut_cell(img[y0:y1, x0:x1], glow, args.base in GLASS_SHEETS))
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
