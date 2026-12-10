#!/usr/bin/env python3
"""Seamless detail masks for the water shader (G2).

Usage: python3 tools/textures/gen_water.py <out png> [--sheet preview.png]

One 512 px RGB texture: R = ice cracks, G = frost / snow blotches on ice,
B = duckweed cover (swamp). Needs numpy and Pillow; shares the building blocks
of gen_ground.py.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_ground import N, Strokes, fbm, smooth, voronoi, warp  # noqa: E402


def cracks():
    out = np.zeros((N, N), np.float32)
    for seed, g, width, gain in ((51, 4, 2.6, 1.0), (52, 8, 1.6, 0.55), (53, 15, 1.1, 0.25)):
        f1, f2, _ = voronoi(seed, g, 1.0)
        wx = (fbm(seed + 10, 2.4, lo=2, hi=10) - 0.5) * 30
        wy = (fbm(seed + 20, 2.4, lo=2, hi=10) - 0.5) * 30
        edge = warp(f2 - f1, wx, wy)
        out = np.maximum(out, (1.0 - smooth(0.0, width, edge)) * gain)
    return out


def frost():
    blot = smooth(0.52, 0.72, fbm(61, 2.6, lo=2, hi=24))
    grain = fbm(62, 1.0, lo=24)
    return np.clip(blot * (0.75 + 0.5 * grain), 0.0, 1.0)


def duckweed():
    rng = np.random.default_rng(71)
    cover = fbm(72, 2.4, lo=2, hi=20)
    s = Strokes(np.zeros((N, N, 3), np.float32))
    placed = 0
    while placed < 5200:
        x, y = rng.random() * N, rng.random() * N
        if cover[int(y) % N, int(x) % N] < rng.uniform(0.25, 0.8):
            continue
        r = rng.uniform(1.8, 3.6)
        tone = rng.uniform(0.6, 1.0)
        s.ellipse(x, y, r, r * rng.uniform(0.75, 1.0), rng.uniform(0, 3.14), (tone, tone, tone))
        placed += 1
    return s.array()[..., 0]


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    tex = np.stack([cracks(), frost(), duckweed()], axis=-1)
    img = Image.fromarray((np.clip(tex, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    Path(args[0]).parent.mkdir(parents=True, exist_ok=True)
    img.save(args[0], optimize=True)
    if "--sheet" in args:
        sheet = Image.new("RGB", (N * 3, N))
        for k in range(3):
            sheet.paste(Image.fromarray((tex[..., k] * 255).astype(np.uint8), "L").convert("RGB"), (k * N, 0))
        sheet.save(args[args.index("--sheet") + 1])


if __name__ == "__main__":
    main()
