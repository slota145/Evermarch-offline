#!/usr/bin/env python3
"""Seamless ground detail textures for the terrain shader (G2).

Usage: python3 tools/textures/gen_ground.py <out dir> [--sheet preview.png]

Writes one 512 px PNG per layer (grass, path, rock, sand, clay, snow, mud, moss).
Every texture tiles seamlessly and is stored *relative to its own mean colour*
(mean = 0.5 grey): the terrain shader multiplies the vertex colour by 2 * texture,
so biome palettes, roads and zone tints keep their colours and the texture only
adds the painted detail. Needs numpy and Pillow.
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

N = 512
SS = 2  # supersampling of drawn strokes
LAYERS = ["grass", "path", "rock", "sand", "clay", "snow", "mud", "moss"]


# --- building blocks (all periodic) -------------------------------------------------

def _freq():
    f = np.fft.fftfreq(N) * N
    return np.hypot(*np.meshgrid(f, f))


def fbm(seed, beta=2.0, lo=1.0, hi=N):
    """Filtered noise in 0..1: power ~ k^-beta between `lo` and `hi` cycles per tile."""
    rng = np.random.default_rng(seed)
    spec = np.fft.fft2(rng.standard_normal((N, N)))
    k = _freq()
    k[0, 0] = 1.0
    spec *= k ** (-beta / 2.0)
    spec[(k < lo) | (k > hi)] = 0.0
    spec[0, 0] = 0.0
    out = np.real(np.fft.ifft2(spec))
    a, b = np.percentile(out, [1, 99])
    return np.clip((out - a) / (b - a), 0.0, 1.0)


def blur(img, sigma):
    k = np.fft.fftfreq(N)
    kx, ky = np.meshgrid(k, k)
    g = np.exp(-2.0 * (math.pi * sigma) ** 2 * (kx * kx + ky * ky))
    if img.ndim == 3:
        g = g[..., None]
    return np.real(np.fft.ifft2(np.fft.fft2(img, axes=(0, 1)) * g, axes=(0, 1)))


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def voronoi(seed, g, jitter=0.9):
    """Jittered-grid cells: distance to the nearest and second nearest point, cell id."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    f1 = np.full((N, N), 1e9, np.float32)
    f2 = np.full((N, N), 1e9, np.float32)
    ident = np.zeros((N, N), np.int32)
    cell = N / g
    k = 0
    for j in range(g):
        for i in range(g):
            px = (i + 0.5 + (rng.random() - 0.5) * jitter) * cell
            py = (j + 0.5 + (rng.random() - 0.5) * jitter) * cell
            dx = np.abs(x - px)
            dy = np.abs(y - py)
            d = np.hypot(np.minimum(dx, N - dx), np.minimum(dy, N - dy))
            closer = d < f1
            f2 = np.where(closer, f1, np.minimum(f2, d))
            ident = np.where(closer, k, ident)
            f1 = np.where(closer, d, f1)
            k += 1
    return f1, f2, ident


def warp(img, wx, wy):
    """Samples `img` at pixel offsets (periodic, nearest)."""
    y, x = np.mgrid[0:N, 0:N]
    return img[(y + wy.astype(int)) % N, (x + wx.astype(int)) % N]


def mix(a, b, t):
    a = np.asarray(a, np.float32)
    b = np.asarray(b, np.float32)
    return a + (b - a) * np.asarray(t, np.float32)[..., None]


class Strokes:
    """Antialiased shapes drawn over an image, wrapped around the tile edges."""

    def __init__(self, base):
        img = Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8), "RGB")
        self.img = img.resize((N * SS, N * SS), Image.BILINEAR)
        self.draw = ImageDraw.Draw(self.img, "RGBA")

    @staticmethod
    def _rgba(col, alpha):
        return tuple(int(max(0.0, min(1.0, c)) * 255) for c in col) + (int(alpha * 255),)

    def _offsets(self, xs, ys):
        out = []
        for ox in (-N, 0, N):
            if max(xs) + ox < 0 or min(xs) + ox > N:
                continue
            for oy in (-N, 0, N):
                if max(ys) + oy < 0 or min(ys) + oy > N:
                    continue
                out.append((ox, oy))
        return out

    def polygon(self, pts, col, alpha=1.0):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        fill = self._rgba(col, alpha)
        for ox, oy in self._offsets(xs, ys):
            self.draw.polygon([((x + ox) * SS, (y + oy) * SS) for x, y in pts], fill=fill)

    def ellipse(self, x, y, rx, ry, angle, col, alpha=1.0):
        pts = []
        ca, sa = math.cos(angle), math.sin(angle)
        for k in range(14):
            a = k / 14 * math.tau
            ex, ey = math.cos(a) * rx, math.sin(a) * ry
            pts.append((x + ex * ca - ey * sa, y + ex * sa + ey * ca))
        self.polygon(pts, col, alpha)

    def blade(self, x, y, angle, length, width, bend, col, alpha=1.0):
        """Tapered curved stroke from (x, y)."""
        left, right = [], []
        for k in range(6):
            t = k / 5
            a = angle + bend * t
            cx = x + math.cos(angle + bend * t * 0.5) * length * t
            cy = y + math.sin(angle + bend * t * 0.5) * length * t
            w = width * (1.0 - t) ** 0.8 * 0.5 + 0.2
            nx, ny = -math.sin(a) * w, math.cos(a) * w
            left.append((cx + nx, cy + ny))
            right.append((cx - nx, cy - ny))
        self.polygon(left + right[::-1], col, alpha)

    def array(self):
        small = self.img.resize((N, N), Image.LANCZOS)
        return np.asarray(small, np.float32) / 255.0


def vary(rng, col, amount):
    return [c * (1.0 + (rng.random() - 0.5) * amount) for c in col]


# --- layers --------------------------------------------------------------------------

def grass():
    rng = np.random.default_rng(11)
    base = mix((0.19, 0.34, 0.11), (0.30, 0.48, 0.16), fbm(1, 2.2))
    base *= (0.9 + 0.2 * fbm(2, 1.2, lo=8))[..., None]
    s = Strokes(base)
    palette = [(0.17, 0.33, 0.10), (0.24, 0.42, 0.13), (0.31, 0.50, 0.16),
               (0.40, 0.58, 0.19), (0.50, 0.66, 0.24)]
    for tone, col in enumerate(palette):  # dark strokes first, sunlit ones on top
        for _ in range(520 - tone * 60):
            x, y = rng.random() * N, rng.random() * N
            fan = rng.uniform(0, math.tau)
            for _ in range(rng.integers(2, 5)):
                s.blade(x + rng.normal(0, 2.0), y + rng.normal(0, 2.0), fan + rng.normal(0, 0.5),
                        rng.uniform(16, 34), rng.uniform(4.0, 7.5), rng.normal(0, 0.7),
                        vary(rng, col, 0.16), 0.9)
    return s.array()


def path():
    rng = np.random.default_rng(12)
    base = mix((0.44, 0.34, 0.21), (0.60, 0.48, 0.31), fbm(3, 2.4))
    base *= (0.88 + 0.24 * fbm(4, 1.4, lo=6))[..., None]
    s = Strokes(base)
    for _ in range(1400):  # grit
        r = rng.uniform(0.8, 2.0)
        tone = rng.uniform(0.7, 1.3)
        s.ellipse(rng.random() * N, rng.random() * N, r, r, 0.0,
                  (0.52 * tone, 0.42 * tone, 0.28 * tone), 0.8)
    for _ in range(120):  # pebbles pressed into the dirt
        x, y = rng.random() * N, rng.random() * N
        rx = rng.uniform(4, 13)
        ry = rx * rng.uniform(0.6, 0.95)
        a = rng.uniform(0, math.pi)
        col = vary(rng, rng.choice([(0.62, 0.58, 0.50), (0.55, 0.50, 0.42), (0.70, 0.64, 0.52)]), 0.14)
        s.ellipse(x + 2.2, y + 2.6, rx * 1.08, ry * 1.08, a, (0.24, 0.17, 0.10), 0.6)
        s.ellipse(x, y, rx, ry, a, col)
        s.ellipse(x - rx * 0.2, y - ry * 0.25, rx * 0.55, ry * 0.5, a, [c * 1.18 for c in col], 0.7)
    return s.array()


def rock():
    f1, f2, ident = voronoi(21, 4, 1.0)
    wob_x = (fbm(5, 2.0, lo=3) - 0.5) * 26
    wob_y = (fbm(6, 2.0, lo=3) - 0.5) * 26
    f1, f2, ident = warp(f1, wob_x, wob_y), warp(f2, wob_x, wob_y), warp(ident, wob_x, wob_y)
    rng = np.random.default_rng(13)
    tones = rng.uniform(0.9, 1.08, 64)[ident]
    warm = rng.uniform(0.0, 1.0, 64)[ident]
    col = mix((0.47, 0.45, 0.43), (0.56, 0.51, 0.43), warm) * tones[..., None]
    # Facets: one flat light direction per face, lit upper-left edge.
    gy, gx = np.gradient(blur(f1, 2.0))
    col *= (1.0 + 0.10 * np.clip(-(gx + gy) * 0.9, -1.0, 1.0))[..., None]
    sf1, sf2, _ = voronoi(22, 15)
    col *= (0.93 + 0.07 * smooth(0.0, 5.0, sf2 - sf1))[..., None]  # hairline chips
    col *= (0.86 + 0.28 * fbm(7, 1.6, lo=10))[..., None]
    crack = smooth(1.0, 4.5, f2 - f1)
    return col * (0.55 + 0.45 * crack)[..., None]


def sand():
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / N
    wave = fbm(8, 2.6)
    phase = y * 13.0 + wave * 2.4 + 0.25 * np.sin(math.tau * x * 2.0 + wave * 3.0)
    ripple = 0.5 + 0.5 * np.sin(math.tau * phase)
    crest = ripple ** 1.6
    col = mix((0.74, 0.60, 0.37), (0.94, 0.83, 0.58), crest)
    col *= (0.93 + 0.14 * fbm(9, 2.2, hi=6))[..., None]
    grain = blur(np.random.default_rng(14).random((N, N)), 0.7)
    return col * (0.9 + 0.2 * (grain - grain.mean()) / grain.std() * 0.35)[..., None]


def clay():
    f1, f2, ident = voronoi(31, 5, 0.95)
    wob_x = (fbm(10, 2.2, lo=4) - 0.5) * 18
    wob_y = (fbm(15, 2.2, lo=4) - 0.5) * 18
    f1, f2, ident = warp(f1, wob_x, wob_y), warp(f2, wob_x, wob_y), warp(ident, wob_x, wob_y)
    rng = np.random.default_rng(16)
    col = mix((0.58, 0.42, 0.27), (0.72, 0.56, 0.37), rng.random(40)[ident])
    col *= (0.9 + 0.2 * fbm(17, 2.0))[..., None]
    edge = f2 - f1
    col *= (1.0 + 0.12 * (smooth(6.0, 14.0, edge) - smooth(14.0, 44.0, edge)))[..., None]  # curled rim
    sf1, sf2, _ = voronoi(32, 12)
    col *= (0.82 + 0.18 * smooth(0.6, 3.0, sf2 - sf1))[..., None]  # fine cracks
    return col * (0.3 + 0.7 * smooth(2.0, 6.5, edge))[..., None]


def snow():
    drift = fbm(18, 2.2, lo=3, hi=40)
    col = mix((0.84, 0.89, 0.96), (0.97, 0.98, 1.0), smooth(0.1, 0.9, drift))
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / N
    streak = fbm(19, 2.4, lo=3)
    wind = 0.5 + 0.5 * np.sin(math.tau * (y * 9.0 + x * 2.0 + streak * 1.8))
    col *= (0.955 + 0.045 * wind)[..., None]
    col *= (0.97 + 0.06 * fbm(20, 1.2, lo=20))[..., None]
    s = Strokes(col)
    rng = np.random.default_rng(23)
    for _ in range(260):  # sparkles
        r = rng.uniform(0.7, 1.6)
        s.ellipse(rng.random() * N, rng.random() * N, r, r, 0.0, (1.0, 1.0, 1.0), 0.9)
    return s.array()


def mud():
    rng = np.random.default_rng(24)
    base = mix((0.22, 0.17, 0.11), (0.36, 0.28, 0.18), fbm(25, 2.2))
    base *= (0.88 + 0.24 * fbm(26, 1.3, lo=8))[..., None]
    s = Strokes(base)
    for _ in range(170):  # clods
        x, y = rng.random() * N, rng.random() * N
        rx = rng.uniform(4, 12)
        ry = rx * rng.uniform(0.55, 0.9)
        a = rng.uniform(0, math.pi)
        col = vary(rng, (0.38, 0.30, 0.19), 0.2)
        s.ellipse(x + 1.8, y + 2.2, rx * 1.1, ry * 1.1, a, (0.10, 0.07, 0.04), 0.6)
        s.ellipse(x, y, rx, ry, a, col)
        s.ellipse(x - rx * 0.2, y - ry * 0.25, rx * 0.5, ry * 0.45, a, [c * 1.2 for c in col], 0.6)
    col = s.array()
    pool = fbm(27, 2.6, lo=2, hi=9)
    wet = smooth(0.74, 0.82, pool)
    rim = smooth(0.66, 0.74, pool) - wet
    col = col * (1.0 + 0.28 * rim)[..., None]
    puddle = mix((0.15, 0.13, 0.10), (0.24, 0.24, 0.22), smooth(0.82, 1.0, pool))
    return col * (1.0 - wet)[..., None] + puddle * wet[..., None]


def moss():
    f1, f2, ident = voronoi(41, 13)
    rng = np.random.default_rng(28)
    bump = np.clip(1.0 - f1 / (N / 13 * 0.62), 0.0, 1.0) ** 0.7
    col = mix((0.13, 0.27, 0.09), (0.36, 0.52, 0.15), bump)
    col *= rng.uniform(0.82, 1.16, 200)[ident][..., None]
    col = mix(col, col * np.array([1.25, 1.12, 0.7], np.float32), smooth(0.45, 0.8, fbm(29, 2.4)))
    col *= (0.9 + 0.2 * fbm(30, 1.2, lo=14))[..., None]
    s = Strokes(col)
    for _ in range(220):  # needles
        x, y = rng.random() * N, rng.random() * N
        s.blade(x, y, rng.uniform(0, math.tau), rng.uniform(10, 20), 1.6, rng.normal(0, 0.3),
                vary(rng, (0.42, 0.30, 0.15), 0.3), 0.85)
    for _ in range(46):  # fallen leaves
        x, y = rng.random() * N, rng.random() * N
        rx = rng.uniform(5, 9)
        a = rng.uniform(0, math.pi)
        col_leaf = vary(rng, rng.choice([(0.62, 0.40, 0.14), (0.52, 0.30, 0.12), (0.66, 0.52, 0.18)]), 0.2)
        s.ellipse(x + 1.2, y + 1.6, rx, rx * 0.5, a, (0.06, 0.10, 0.04), 0.5)
        s.ellipse(x, y, rx, rx * 0.5, a, col_leaf)
    return s.array()


def relative(tex):
    """Detail around the mean colour: 0.5 = no change (the shader multiplies by 2x)."""
    mean = tex.reshape(-1, 3).mean(axis=0)
    return np.clip(tex / mean * 0.5, 0.0, 1.0)


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    made = {name: np.clip(globals()[name](), 0.0, 1.0) for name in LAYERS}
    for name, tex in made.items():
        rel = relative(tex)
        clipped = float((tex / tex.reshape(-1, 3).mean(axis=0) * 0.5 > 1.0).mean())
        Image.fromarray((rel * 255 + 0.5).astype(np.uint8), "RGB").save(out / f"{name}.png", optimize=True)
        print(f"{name}: clipped {clipped * 100:.2f}%")
    if "--sheet" in args:  # true colours, each tile repeated 2x2 to show the seams
        sheet = Image.new("RGB", (N * 4, N * 2))
        for k, name in enumerate(LAYERS):
            tile = Image.fromarray((made[name] * 255).astype(np.uint8), "RGB").resize((N // 2, N // 2), Image.LANCZOS)
            for dy in (0, 1):
                for dx in (0, 1):
                    sheet.paste(tile, ((k % 4) * N + dx * N // 2, (k // 4) * N + dy * N // 2))
        sheet.save(args[args.index("--sheet") + 1])


if __name__ == "__main__":
    main()
