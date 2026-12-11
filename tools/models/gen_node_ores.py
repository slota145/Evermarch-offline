"""Ore nodes per tier (T1 copper ...), each with its three mining stages.

Run headless:  blender -b -P tools/models/gen_node_ores.py -- [out_dir] [species]

Per species and variant k (1..3), one glb each (vertex colours "Col", sRGB, flat shaded, no textures):
  <Species>_k.glb        full node: rock mound with veins and every nugget
  <Species>_Half_k.glb   half mined: the big top nuggets are gone, fresh pale rock where they were
  <Species>_Empty_k.glb  mined out: a low ring of rock around a shallow crater, a few chips
Z up, base at z=0. game/data/visuals.json "node_models" maps ore_t<N> to these (models / half / stumps).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_ore_node as go  # noqa: E402  (hull, rock_block)
import gen_trees as gt  # noqa: E402  (paint, polar, SUN)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "game/assets/nature/ores"
ONLY = ARGS[1] if len(ARGS) > 1 else ""

V = Vector


def shade(pal, normal, jitter, rng, top=0.5):
    """Painted light like the trees: towards sun / sky -> light, undersides -> dark."""
    k = top * normal.z + (1.0 - top) * normal.dot(gt.SUN) + rng.uniform(-jitter, jitter)
    k = max(-1.0, min(1.0, k))
    return pal[1].lerp(pal[2], k) if k > 0.0 else pal[1].lerp(pal[0], -k)


def nugget(bm, rng, centre, r, squash=0.85, points=14):
    """A faceted, roughly round lump of metal (convex hull of a jittered sphere)."""
    pts = []
    rot = rng.uniform(0, math.tau)
    for i in range(points):
        z = 1.0 - 2.0 * (i + 0.5) / points
        a = rot + i * 2.39996
        s = math.sqrt(max(0.0, 1.0 - z * z))
        k = r * rng.uniform(0.86, 1.1)
        pts.append(centre + V((math.cos(a) * s * k, math.sin(a) * s * k, z * k * squash)))
    return go.hull(bm, pts)


# --- T1 copper -------------------------------------------------------------------------
CU_ROCK = (V((0.34, 0.32, 0.30)), V((0.55, 0.52, 0.48)), V((0.71, 0.68, 0.63)))
CU_FRESH = (V((0.50, 0.47, 0.42)), V((0.66, 0.62, 0.56)), V((0.80, 0.76, 0.69)))
CU_METAL = (V((0.48, 0.25, 0.15)), V((0.80, 0.48, 0.31)), V((1.0, 0.78, 0.62)))
CU_PATINA = V((0.28, 0.60, 0.52))


def seams(bm, rng, centres, width=0.036, rise=0.014):
    """Y-shaped metal cracks lying on the stones: each centre is (stone centre, outward direction, size).
    Points are dropped onto the surface by ray casts, then joined by thin raised strips.
    Returns (faces, points on the cracks)."""
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    faces, pts_all = [], []

    def drop(p, d):
        hit = tree.ray_cast(p + d * 0.6, -d, 1.2)
        return (hit[0], hit[1]) if hit[0] is not None else (None, None)

    for c, d, size in centres:
        t1 = d.cross(V((0, 0, 1)))
        t1 = t1.normalized() if t1.length > 1e-4 else V((1, 0, 0))
        t2 = d.cross(t1).normalized()
        start = rng.uniform(0, math.tau)
        hub = c + (t1 * rng.uniform(-0.2, 0.2) + t2 * rng.uniform(-0.2, 0.2)) * size
        for b in range(3):
            a = start + b * math.tau / 3 + rng.uniform(-0.35, 0.35)
            arm = t1 * math.cos(a) + t2 * math.sin(a)
            length = size * rng.uniform(1.0, 1.3)
            kink = (t1 * -math.sin(a) + t2 * math.cos(a)) * rng.uniform(-0.12, 0.12) * size
            line = [drop(hub + arm * length * t + (kink if 0 < t < 1 else V((0, 0, 0))), d) for t in (0.0, 0.5, 1.0)]
            line = [(p, n) for p, n in line if p is not None]
            for (a0, n0), (a1, n1) in zip(line, line[1:]):
                run = a1 - a0
                if run.length < 1e-3:
                    continue
                w0 = run.cross(n0).normalized() * width * 0.5
                w1 = run.cross(n1).normalized() * width * 0.5
                faces += go.hull(bm, [a0 - w0 - n0 * 0.02, a0 + w0 - n0 * 0.02, a1 - w1 - n1 * 0.02, a1 + w1 - n1 * 0.02,
                                      a0 - w0 + n0 * rise, a0 + w0 + n0 * rise, a1 - w1 + n1 * rise, a1 + w1 + n1 * rise])
                pts_all += [a0, a1]
    return faces, pts_all


def crater_ring(bm, rng, radius, height, roundness, flat=0.0):
    """What is left after mining: a closed ring of irregular stones of uneven height around the crater.
    Main stones overlap along the ring, filler stones close the gaps outside and inside, some stones carry
    a smaller one on top. roundness: 0 = blocky facets .. 1 = rounded; flat > 0 = slab-like (layered rock).
    Returns (rock faces, fresh faces): faces looking into the crater or up are fresh rock."""
    rock, fresh = [], []

    def chunk(centre, yaw, l, w, h):
        e = 0.3 + 0.7 * roundness
        pts = []
        dirs = [V(d) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        dirs += [V((x, y, z)) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        if roundness > 0.5:
            dirs += [V((x, y, 0)) for x in (-1, 1) for y in (-1, 1)] + [V((x, 0, z)) for x in (-1, 1) for z in (-1, 1)]
        for d in dirs:
            d = (d.normalized() + V((rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), rng.uniform(-0.12, 0.12)))).normalized()
            q = V(tuple(math.copysign(abs(c) ** e, c) for c in d)) * rng.uniform(0.86, 1.04)
            if flat > 0.0 and q.z > 0.3:
                q.z = 0.3 + (q.z - 0.3) * (1.0 - flat)
            x, y, z = q.x * l, q.y * w, (q.z * 0.5 + 0.5) * h
            c, s_ = math.cos(yaw), math.sin(yaw)
            pts.append(centre + V((x * c - y * s_, x * s_ + y * c, max(0.0, z - h * 0.06))))
        return go.hull(bm, pts)

    def add(faces):
        for f in faces:
            c = f.calc_center_median()
            flat_r = V((c.x, c.y, 0)).length
            inner = f.normal.dot(-V((c.x, c.y, 0)).normalized()) > 0.35 or (f.normal.z > 0.7 and flat_r < radius * 0.95)
            (fresh if inner else rock).append(f)

    n = rng.choice((8, 9, 10))
    rot = rng.uniform(0, math.tau)
    arc = math.tau * radius / n
    angles = [rot + i * math.tau / n + rng.uniform(-0.08, 0.08) for i in range(n)]
    for i, a in enumerate(angles):
        h = height * rng.uniform(0.55, 1.35)
        r = radius * rng.uniform(0.95, 1.05)
        # tangential length overlaps the neighbours: no wedge-shaped gaps along the ring
        add(chunk(gt.polar(a, r, 0.0), a + math.pi / 2 + rng.uniform(-0.25, 0.25),
                  arc * rng.uniform(0.62, 0.75), radius * rng.uniform(0.22, 0.3), h))
        if rng.random() < 0.4:  # a smaller stone resting on top
            add(chunk(gt.polar(a + rng.uniform(-0.2, 0.2), r + rng.uniform(-0.05, 0.05), h * 0.75),
                      rng.uniform(0, math.tau), arc * 0.3, radius * 0.14, height * rng.uniform(0.35, 0.55)))
        b = a + math.pi / n
        add(chunk(gt.polar(b, radius * rng.uniform(1.1, 1.16), 0.0), b + math.pi / 2 + rng.uniform(-0.3, 0.3),
                  arc * 0.42, radius * 0.18, height * rng.uniform(0.4, 0.65)))  # fills the gap outside
    return rock, fresh


def stone(bm, rng, centre, r, h):
    """A chunky, slightly rounded rock: hull of a squashed jittered sphere (fewer points = blockier)."""
    return nugget(bm, rng, centre, r, h / r, rng.choice((12, 13, 14)))


def copper(seed):
    """Returns (full, half, empty) bmeshes of one copper node: a dome of stones on a copper core
    (the core shows as veins in the cracks), big nuggets on top, small ones on the sides."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)  # the same stones in every stage
        bm = bmesh.new()
        rock, fresh, metal, core = [], [], [], []
        crack_pts = []
        rot = rng.uniform(0, math.tau)
        low = [(rot + i * math.tau / 7 + rng.uniform(-0.12, 0.12), rng.uniform(0.42, 0.47), rng.uniform(0.29, 0.33),
                rng.uniform(0.22, 0.26)) for i in range(7)]
        up = [(rot + 0.4 + i * math.tau / 4 + rng.uniform(-0.15, 0.15), rng.uniform(0.18, 0.22), rng.uniform(0.26, 0.29),
               rng.uniform(0.18, 0.21)) for i in range(4)]
        cap = (rng.uniform(0.24, 0.27), rng.uniform(0.14, 0.16))
        if stage == "empty":
            rock_, fresh_ = crater_ring(bm, rng, 0.47, 0.26, 0.75)
            rock += rock_
            fresh += fresh_
            floor = []
            for i in range(10):
                a = i * math.tau / 10
                floor.append(gt.polar(a, 0.42, 0.0))
                floor.append(gt.polar(a, 0.32, 0.06 + rng.uniform(-0.015, 0.015)))
            fresh += go.hull(bm, floor)
            big = random.Random(seed * 7 + 1)
            for _ in range(5):
                metal += nugget(bm, big, gt.polar(big.uniform(0, math.tau), big.uniform(0.05, 0.28), 0.075),
                                big.uniform(0.025, 0.04), 0.6, 8)
        else:
            # Copper core: seen between the stones as veins.
            core = nugget(bm, rng, V((0, 0, 0.2)), 0.48, 0.64, 16)
            for a, r, sr, sh in low:
                rock += stone(bm, rng, gt.polar(a, r, sh * 0.75), sr, sh)
            for a, r, sr, sh in up:
                c = gt.polar(a, r, 0.45 if stage == "full" else 0.4)
                fs = stone(bm, rng, c, sr, sh if stage == "full" else sh * 0.8)
                (rock if stage == "full" else fresh).extend(fs)
            if stage == "half":  # broken top: a flat lid of fresh stone over the core
                fresh += stone(bm, random.Random(seed * 7 + 5), V((0, 0, 0.45)), 0.3, 0.12)
            big = random.Random(seed * 7 + 1)
            if stage == "full":
                rock += stone(bm, rng, V((0, 0, 0.62)), cap[0], cap[1])
                n_big = 4 + (big.random() < 0.6)
                for i in range(n_big):
                    a = rot + i * math.tau / n_big + big.uniform(-0.4, 0.4)
                    rr = 0.04 if i == 0 else big.uniform(0.2, 0.26)
                    size = big.uniform(0.2, 0.23) if i == 0 else big.uniform(0.15, 0.18)
                    z = 0.82 if i == 0 else 0.7 + big.uniform(-0.03, 0.03)
                    metal += nugget(bm, big, gt.polar(a, rr, z), size, 0.92)
            else:
                for _ in range(3):  # small bits left in the broken top
                    metal += nugget(bm, big, gt.polar(big.uniform(0, math.tau), big.uniform(0.0, 0.22), 0.58),
                                    big.uniform(0.04, 0.06), 0.7, 10)
            # Copper cracks branching over the outer stones.
            crack = random.Random(seed * 7 + 6)
            centres = []
            for a, r, sr, sh in low:
                if crack.random() < 0.7:
                    d = (gt.polar(a, 1.0, 0.0) + V((0, 0, 0.35))).normalized()
                    centres.append((gt.polar(a, r, sh * 0.75), d, sr * 0.75))
            if stage == "full":
                for a, r, sr, sh in up[:2]:
                    d = (gt.polar(a, 1.0, 0.0) + V((0, 0, 0.9))).normalized()
                    centres.append((gt.polar(a, r, 0.45), d, sr * 0.6))
            got, crack_pts = seams(bm, crack, centres)
            metal += got
            side = random.Random(seed * 7 + 2)
            n_side = 4 + side.randrange(2)
            for i in range(n_side):
                a, r, sr, sh = low[(i * 2 + 1) % len(low)]
                c = gt.polar(a + side.uniform(-0.25, 0.25), r + sr * 0.55, sh * side.uniform(1.0, 1.45))
                faces = nugget(bm, side, c, side.uniform(0.07, 0.1))
                if stage == "half" and i % 2 == 0:
                    bmesh.ops.delete(bm, geom=faces, context="FACES")  # mined
                    continue
                metal += faces
        pebbles = random.Random(seed * 7 + 3)
        for _ in range(6):
            s = pebbles.uniform(0.035, 0.06)
            rock += stone(bm, pebbles, gt.polar(pebbles.uniform(0, math.tau), pebbles.uniform(0.7, 0.85), s * 0.5), s, s * 0.8)
        rng = random.Random(seed * 7 + 4)
        for f in rock:
            if not f.is_valid:
                continue
            col = shade(CU_ROCK, f.normal, 0.18, rng)
            c = f.calc_center_median()
            near = min(((c - p).length for p in crack_pts), default=9.0)
            if near < 0.07 and rng.random() < 0.25:  # a hint of patina along the cracks
                col = col.lerp(CU_PATINA, rng.uniform(0.2, 0.32))
            elif rng.random() < 0.05:
                col = col.lerp(CU_PATINA, rng.uniform(0.15, 0.25))
            if f.calc_center_median().z < 0.05:
                col = col * 0.85
            gt.paint(bm, f, col)
        for f in fresh:
            gt.paint(bm, f, shade(CU_FRESH, f.normal, 0.12, rng))
        for f in metal:
            if not f.is_valid:
                continue
            col = shade(CU_METAL, f.normal, 0.15, rng, top=0.35)
            if f.normal.z < 0.1 and rng.random() < 0.18:  # patina on the shaded, older sides
                col = col.lerp(CU_PATINA, rng.uniform(0.5, 0.75))
            gt.paint(bm, f, col)
        for f in core:  # veins between the stones: darker copper, patina in the deep cracks
            if f.is_valid:
                col = shade(CU_METAL, f.normal, 0.1, rng, top=0.6) * 0.92
                gt.paint(bm, f, col.lerp(CU_PATINA, 0.3) if rng.random() < 0.15 else col)
        stages.append(bm)
    return stages


# --- T2 iron -----------------------------------------------------------------------------
FE_ROCK = (V((0.29, 0.31, 0.35)), V((0.46, 0.49, 0.54)), V((0.64, 0.67, 0.72)))
FE_FRESH = (V((0.52, 0.51, 0.50)), V((0.68, 0.67, 0.65)), V((0.82, 0.80, 0.77)))
FE_METAL = (V((0.13, 0.14, 0.16)), V((0.28, 0.29, 0.32)), V((0.74, 0.79, 0.86)))
FE_RUST = (V((0.42, 0.24, 0.15)), V((0.60, 0.36, 0.22)), V((0.74, 0.48, 0.30)))


def pillar(bm, rng, base, size, lean, yaw):
    """An angular slab standing on end: a box leaning by `lean` (xy at the top), chamfered top edges."""
    sx, sy, h = size
    c, s = math.cos(yaw), math.sin(yaw)
    pts = []
    for x in (-1, 1):
        for y in (-1, 1):
            for z, k in ((0.0, rng.uniform(0.95, 1.05)), (h * rng.uniform(0.72, 0.82), rng.uniform(0.9, 1.0)),
                         (h * rng.uniform(0.95, 1.05), rng.uniform(0.5, 0.7))):
                lx, ly = x * sx * k, y * sy * k
                p = V((lx * c - ly * s, lx * s + ly * c, z))
                pts.append(base + p + lean * (z / h))
    return go.hull(bm, pts)


def block(bm, rng, centre, size, tilt=0.5):
    """A chunky metal cube with bevelled corners, turned at random (magnetite-like)."""
    axis = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
    axis = axis.normalized() if axis.length > 1e-3 else V((0, 0, 1))
    from mathutils import Matrix
    rot = Matrix.Rotation(rng.uniform(-tilt, tilt), 3, axis) @ Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z")
    a, b = size, size * 0.72
    pts = []
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (-1, 1):
                for q in ((a, b, b), (b, a, b), (b, b, a)):
                    pts.append(centre + rot @ V((x * q[0], y * q[1], z * q[2] * rng.uniform(0.95, 1.1))))
    return go.hull(bm, pts)


def iron(seed):
    """Returns (full, half, empty) bmeshes of one iron node: a cone of leaning angular slabs on a
    dark metal core, rusty cracks, steel cubes crowning the top and poking from the sides."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        rock, fresh, metal, rust, core = [], [], [], [], []
        crack_pts = []
        rot = rng.uniform(0, math.tau)
        low = [(rot + i * math.tau / 7 + rng.uniform(-0.1, 0.1), rng.uniform(0.44, 0.5),
                (rng.uniform(0.17, 0.21), rng.uniform(0.13, 0.16), rng.uniform(0.5, 0.66))) for i in range(7)]
        mid = [(rot + 0.45 + i * math.tau / 4 + rng.uniform(-0.15, 0.15), rng.uniform(0.2, 0.25),
                (rng.uniform(0.15, 0.18), rng.uniform(0.12, 0.15), rng.uniform(0.75, 0.88))) for i in range(4)]
        top_h = rng.uniform(0.95, 1.05)
        if stage == "empty":
            rock_, fresh_ = crater_ring(bm, rng, 0.5, 0.3, 0.3)
            rock += rock_
            fresh += fresh_
            floor = []
            for i in range(10):
                a = i * math.tau / 10
                floor.append(gt.polar(a, 0.44, 0.0))
                floor.append(gt.polar(a, 0.32, 0.06 + rng.uniform(-0.015, 0.015)))
            fresh += go.hull(bm, floor)
            bits = random.Random(seed * 7 + 1)
            for _ in range(5):
                metal += block(bm, bits, gt.polar(bits.uniform(0, math.tau), bits.uniform(0.05, 0.28), 0.08),
                               bits.uniform(0.022, 0.032))
            stain = random.Random(seed * 7 + 6)
            crack_pts = [gt.polar(stain.uniform(0, math.tau), stain.uniform(0.1, 0.3), 0.07) for _ in range(3)]
        else:
            core = nugget(bm, rng, V((0, 0, 0.3)), 0.44, 1.0, 16)
            for a, r, (sx, sy, h) in low:
                rock += pillar(bm, rng, gt.polar(a, r, 0.0), (sx, sy, h), gt.polar(a, -0.14, 0.0), a + rng.uniform(-0.2, 0.2))
            for a, r, (sx, sy, h) in mid:
                hh = h if stage == "full" else h * 0.82
                fs = pillar(bm, rng, gt.polar(a, r, 0.0), (sx, sy, hh), gt.polar(a, -0.08, 0.0), a + rng.uniform(-0.3, 0.3))
                if stage == "full":
                    rock += fs
                else:  # broken off: the top faces are fresh rock
                    for f in fs:
                        (fresh if f.normal.z > 0.55 else rock).append(f)
            if stage == "half":
                fresh += pillar(bm, random.Random(seed * 7 + 5), V((0, 0, 0)), (0.2, 0.18, 0.72), V((0, 0, 0)), rot)
            crack = random.Random(seed * 7 + 6)
            centres = []
            for a, r, (sx, sy, h) in low:
                if crack.random() < 0.75:
                    d = (gt.polar(a, 1.0, 0.0) + V((0, 0, 0.3))).normalized()
                    centres.append((gt.polar(a, r - 0.07, h * 0.45), d, h * 0.38))
            got, crack_pts = seams(bm, crack, centres, width=0.03, rise=0.012)
            rust += got
            big = random.Random(seed * 7 + 1)
            if stage == "full":
                rock += pillar(bm, rng, V((0, 0, 0)), (0.18, 0.16, top_h), V((0, 0, 0)), rot)
                n_big = 3 + (big.random() < 0.6)
                for i in range(n_big):
                    a = rot + i * math.tau / n_big + big.uniform(-0.4, 0.4)
                    rr = 0.03 if i == 0 else big.uniform(0.16, 0.24)
                    size = big.uniform(0.13, 0.15) if i == 0 else big.uniform(0.09, 0.115)
                    z = top_h + 0.1 if i == 0 else top_h * big.uniform(0.82, 0.92)
                    metal += block(bm, big, gt.polar(a, rr, z), size)
            else:
                for _ in range(3):  # small bits left in the broken top
                    metal += block(bm, big, gt.polar(big.uniform(0, math.tau), big.uniform(0.0, 0.18), 0.74),
                                   big.uniform(0.03, 0.045))
            side = random.Random(seed * 7 + 2)
            n_side = 5 + side.randrange(2)
            for i in range(n_side):
                a, r, (sx, sy, h) = low[(i * 3 + 1) % len(low)]
                c = gt.polar(a + side.uniform(-0.3, 0.3), r + 0.05, h * side.uniform(0.55, 0.95))
                faces = block(bm, side, c, side.uniform(0.045, 0.065))
                if stage == "half" and i % 2 == 0:
                    bmesh.ops.delete(bm, geom=faces, context="FACES")  # mined
                    continue
                metal += faces
        pebbles = random.Random(seed * 7 + 3)
        for _ in range(6):
            s_ = pebbles.uniform(0.035, 0.06)
            rock += go.rock_block(bm, pebbles, gt.polar(pebbles.uniform(0, math.tau), pebbles.uniform(0.66, 0.8), 0.0),
                                  (s_, s_ * 0.8, s_ * 1.1), pebbles.uniform(0, 3))
        rng = random.Random(seed * 7 + 4)
        for group, pal in ((rock, FE_ROCK), (fresh, FE_FRESH)):
            for f in group:
                if not f.is_valid:
                    continue
                col = shade(pal, f.normal, 0.16, rng)
                c = f.calc_center_median()
                near = min(((c - p).length for p in crack_pts), default=9.0)
                if near < 0.06 and rng.random() < 0.2:  # rust stains along the cracks
                    col = col.lerp(FE_RUST[1], rng.uniform(0.18, 0.3))
                if c.z < 0.05:
                    col = col * 0.85
                gt.paint(bm, f, col)
        for f in metal:
            if f.is_valid:
                col = shade(FE_METAL, f.normal, 0.1, rng, top=0.75)
                if f.normal.z < 0.0 and rng.random() < 0.3:
                    col = col.lerp(FE_RUST[1], rng.uniform(0.4, 0.7))
                gt.paint(bm, f, col)
        for f in rust + core:
            if f.is_valid:
                gt.paint(bm, f, shade(FE_RUST, f.normal, 0.12, rng, top=0.6) * (0.85 if f in core else 1.0))
        stages.append(bm)
    return stages


# --- T3 cobalt ----------------------------------------------------------------------------
CO_ROCK = (V((0.27, 0.26, 0.26)), V((0.43, 0.41, 0.41)), V((0.60, 0.57, 0.56)))
CO_FRESH = (V((0.50, 0.45, 0.44)), V((0.64, 0.58, 0.56)), V((0.78, 0.72, 0.69)))
CO_METAL = (V((0.10, 0.14, 0.42)), V((0.22, 0.35, 0.80)), V((0.60, 0.74, 1.0)))
CO_BLOOM = V((0.62, 0.36, 0.60))


def layer(bm, rng, centre, radius, thick, sides=10):
    """A flat slab of layered rock with a chipped, irregular edge."""
    pts = []
    rot = rng.uniform(0, math.tau)
    for i in range(sides):
        a = rot + i * math.tau / sides + rng.uniform(-0.12, 0.12)
        r = radius * rng.uniform(0.86, 1.04)
        pts.append(centre + gt.polar(a, r * rng.uniform(0.94, 1.0), 0.0))
        pts.append(centre + gt.polar(a, r, thick * rng.uniform(0.6, 0.75)))
        pts.append(centre + gt.polar(a + 0.5 * math.tau / sides, r * rng.uniform(0.9, 0.96), thick * rng.uniform(0.92, 1.05)))
    return go.hull(bm, pts)


def prism(bm, rng, base, direction, r, length, tip=1.3):
    """A six-sided crystal prism from base along direction, with a pointed (tip>0) or flat (tip=0) end."""
    d = direction.normalized()
    u = d.cross(V((0, 0, 1)) if abs(d.z) < 0.95 else V((1, 0, 0))).normalized()
    v = d.cross(u)
    rot = rng.uniform(0, math.tau)
    pts = []
    for i in range(6):
        a = rot + i * math.tau / 6
        off = (u * math.cos(a) + v * math.sin(a)) * r
        pts.append(base - d * r * 0.5 + off)
        pts.append(base + d * length + off * rng.uniform(0.95, 1.05))
    pts.append(base + d * (length + r * tip) if tip > 0 else base + d * length)
    return go.hull(bm, pts)


def cobalt(seed):
    """Returns (full, half, empty) bmeshes of one cobalt node: a stack of flat rock layers with pink
    cobalt bloom in the seams, a fan of blue hexagonal crystals on top, small crystals in the seams."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        rock, fresh, metal, bloom = [], [], [], []
        crack_pts = []
        n_layers = 3 + (rng.random() < 0.6)
        radii = [0.7 - i * rng.uniform(0.1, 0.13) for i in range(n_layers)]
        thick = [rng.uniform(0.17, 0.2) for _ in range(n_layers)]
        shift = [gt.polar(rng.uniform(0, math.tau), rng.uniform(0.0, 0.05), 0.0) for _ in range(n_layers)]
        rot = rng.uniform(0, math.tau)
        if stage == "empty":
            rock_, fresh_ = crater_ring(bm, rng, 0.52, 0.24, 0.35, flat=0.55)
            rock += rock_
            fresh += fresh_
            floor = []
            for i in range(10):
                a = i * math.tau / 10
                floor.append(gt.polar(a, 0.48, 0.0))
                floor.append(gt.polar(a, 0.36, 0.06 + rng.uniform(-0.015, 0.015)))
            fresh += go.hull(bm, floor)
            bits = random.Random(seed * 7 + 1)
            for _ in range(5):
                c = gt.polar(bits.uniform(0, math.tau), bits.uniform(0.05, 0.3), 0.075)
                metal += nugget(bm, bits, c, bits.uniform(0.025, 0.035), 0.8, 8)
                crack_pts.append(c)
        else:
            z = 0.0
            tops = []
            for i in range(n_layers):
                fs = layer(bm, rng, shift[i] + V((0, 0, z)), radii[i], thick[i])
                top_z = z + thick[i]
                if stage == "half" and i == n_layers - 1:
                    for f in fs:
                        (fresh if f.normal.z > 0.8 and rng.random() < 0.6 else rock).append(f)
                else:
                    rock += fs
                if i + 1 < n_layers:  # pink cobalt bloom in the seam under the next layer
                    bloom += layer(bm, rng, shift[i + 1] + V((0, 0, top_z - 0.02)), radii[i + 1] * 1.035, 0.045, 12)
                tops.append(top_z)
                z = top_z - 0.015
            top = tops[-1]
            centre = shift[-1]
            big = random.Random(seed * 7 + 1)
            n_fan = 5 + big.randrange(2)
            for i in range(n_fan + 1):
                if i == 0:
                    base, d, r, length = centre + V((0, 0, top - 0.05)), V((0, 0, 1)), 0.1, 0.42
                else:
                    a = rot + i * math.tau / n_fan + big.uniform(-0.3, 0.3)
                    out = big.uniform(0.09, 0.2)
                    base = centre + gt.polar(a, out, top - 0.05)
                    d = gt.polar(a, big.uniform(0.35, 0.7), 1.0)
                    r, length = big.uniform(0.055, 0.08), big.uniform(0.2, 0.36)
                crack_pts.append(base)
                if stage == "full":
                    metal += prism(bm, big, base, d, r, length)
                elif i % 2 == 0:  # broken off: a stub
                    metal += prism(bm, big, base, d, r, big.uniform(0.04, 0.08), tip=0.0)
            beads = random.Random(seed * 7 + 5)
            for _ in range(4 if stage == "full" else 2):
                c = centre + gt.polar(beads.uniform(0, math.tau), beads.uniform(0.18, 0.28), top + 0.02)
                metal += nugget(bm, beads, c, beads.uniform(0.03, 0.045), 0.9, 10)
            side = random.Random(seed * 7 + 2)
            for i in range(6):
                k = side.randrange(n_layers - 1) if n_layers > 1 else 0
                a = side.uniform(0, math.tau)
                base = shift[k] + gt.polar(a, radii[k] * 0.82, tops[k] + 0.01)
                faces = prism(bm, side, base, gt.polar(a, 1.0, side.uniform(0.5, 1.0)), side.uniform(0.045, 0.06),
                              side.uniform(0.14, 0.22))
                crack_pts.append(base)
                if stage == "half" and i % 2 == 0:
                    bmesh.ops.delete(bm, geom=faces, context="FACES")  # mined
                    continue
                metal += faces
        pebbles = random.Random(seed * 7 + 3)
        for _ in range(6):
            s_ = pebbles.uniform(0.035, 0.06)
            rock += go.rock_block(bm, pebbles, gt.polar(pebbles.uniform(0, math.tau), pebbles.uniform(0.72, 0.86), 0.0),
                                  (s_, s_ * 0.9, s_ * 0.6), pebbles.uniform(0, 3))
        rng = random.Random(seed * 7 + 4)
        for group, pal in ((rock, CO_ROCK), (fresh, CO_FRESH)):
            for f in group:
                if not f.is_valid:
                    continue
                col = shade(pal, f.normal, 0.14, rng)
                c = f.calc_center_median()
                near = min(((c - p).length for p in crack_pts), default=9.0)
                if near < 0.08 and f.calc_area() < 0.015 and rng.random() < 0.3:  # bloom around the crystal bases
                    col = col.lerp(CO_BLOOM, rng.uniform(0.2, 0.35))
                if c.z < 0.05:
                    col = col * 0.85
                gt.paint(bm, f, col)
        for f in bloom:
            if f.is_valid:
                gt.paint(bm, f, CO_BLOOM * rng.uniform(0.8, 1.0))
        for f in metal:
            if f.is_valid:
                gt.paint(bm, f, shade(CO_METAL, f.normal, 0.12, rng, top=0.45))
        stages.append(bm)
    return stages


# --- T4 silverite -------------------------------------------------------------------------
AG_ROCK = (V((0.42, 0.47, 0.43)), V((0.59, 0.65, 0.59)), V((0.75, 0.80, 0.74)))
AG_FRESH = (V((0.62, 0.59, 0.52)), V((0.76, 0.73, 0.65)), V((0.88, 0.85, 0.78)))
AG_METAL = (V((0.60, 0.60, 0.70)), V((0.84, 0.84, 0.92)), V((1.0, 1.0, 1.0)))
AG_LAVENDER = V((0.76, 0.72, 0.92))


def split_piece(bm, rng, a0, a1, radius, height, rings=5, steps=4):
    """One piece of a round boulder cracked along the angles a0 and a1 (a1 - a0 <= pi): faceted dome surface
    between them, flat broken faces on the two cut planes."""
    pts = []
    for k in range(rings + 1):
        t = k / rings
        z = height * math.sin(t * math.pi / 2) * rng.uniform(0.97, 1.02)
        r = radius * math.cos(t * math.pi / 2) if k < rings else radius * 0.08
        stagger = 0.5 * (k % 2) / steps
        for i in range(steps + 1):
            f = min(1.0, i / steps + (stagger if 0 < i < steps else 0.0))
            pts.append(gt.polar(a0 + (a1 - a0) * f, r * rng.uniform(0.86, 1.08), z * rng.uniform(0.94, 1.04)))
        for a in (a0, a1):  # the broken faces: points on the cut planes
            pts.append(gt.polar(a, r * rng.uniform(0.35, 0.6), z * rng.uniform(0.9, 1.0)))
    pts.append(V((0, 0, 0)))
    pts.append(V((0, 0, height * 0.9)))
    return go.hull(bm, pts)


def silverite(seed):
    """Returns (full, half, empty) bmeshes of one silverite node: a round green-grey boulder cracked into
    2-3 pieces leaning apart, silver-white crystal prisms growing out of the cracks (tallest in the middle)."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        rock, fresh, metal, veins = [], [], [], []
        rot = rng.uniform(0, math.tau)
        n = 2 if rng.random() < 0.5 else 3
        cuts = [rot + i * math.tau / n + rng.uniform(-0.12, 0.12) for i in range(n)]
        radius, height = rng.uniform(0.66, 0.72), rng.uniform(0.8, 0.9)
        if stage == "empty":
            rock_, fresh_ = crater_ring(bm, rng, 0.5, 0.26, 0.75)
            rock += rock_
            fresh += fresh_
            floor = []
            for i in range(10):
                a = i * math.tau / 10
                floor.append(gt.polar(a, 0.46, 0.0))
                floor.append(gt.polar(a, 0.34, 0.06 + rng.uniform(-0.015, 0.015)))
            fresh += go.hull(bm, floor)
            bits = random.Random(seed * 7 + 1)
            for _ in range(5):
                c = gt.polar(bits.uniform(0, math.tau), bits.uniform(0.05, 0.28), 0.06)
                metal += prism(bm, bits, c, V((bits.uniform(-0.6, 0.6), bits.uniform(-0.6, 0.6), 1)),
                               bits.uniform(0.018, 0.026), bits.uniform(0.03, 0.05))
        else:
            gap = 0.07
            for i in range(n):
                a0 = cuts[i]
                a1 = cuts[(i + 1) % n] + (math.tau if i == n - 1 else 0.0)
                mid, span = (a0 + a1) / 2, a1 - a0
                out = gt.polar(mid, 1.0, 0.0)
                h = height * rng.uniform(0.92, 1.0)
                # Light vein rock under the cobbles: shows as pale silver seams between them.
                core = split_piece(bm, rng, a0, a1, radius * 0.89, h * 0.89)
                cobbles = []

                def at(a, t, k):
                    return gt.polar(a, radius * math.cos(t * math.pi / 2) * k, h * math.sin(t * math.pi / 2) * k)

                # Rounded tiles following the dome, row by row; the grooves between them show the vein rock.
                rows = [(0.0, 0.36, 0.8), (0.36, 0.7, 1.1), (0.7, 0.96, 2.2)]
                for row, (t0, t1, per) in enumerate(rows):
                    count = max(1, round(span / per))
                    edges = [a0 + span * k / count + (rng.uniform(-0.07, 0.07) if 0 < k < count else 0.0)
                             for k in range(count + 1)]
                    for k in range(count):
                        ring_r = radius * math.cos((t0 + t1) / 2 * math.pi / 2)
                        ma = 0.035 / max(ring_r, 0.15)  # groove: about 3.5 cm each side
                        lo, hi = edges[k] + ma, edges[k + 1] - ma
                        ta = t0 + (0.03 + rng.uniform(-0.035, 0.035) if row else 0.0)  # uneven rows
                        tb = t1 - 0.03 + rng.uniform(-0.035, 0.035)
                        am, tm = (lo + hi) / 2, (ta + tb) / 2
                        # A pillow: low corners and edges curving down into the grooves, a high middle.
                        pts = [at(a, t, rng.uniform(0.9, 0.925)) for a in (lo, hi) for t in (ta, tb)]
                        pts += [at(a, t, rng.uniform(0.95, 0.97)) for a, t in ((am, ta), (am, tb), (lo, tm), (hi, tm))]
                        pts += [at(am + (a - am) * 0.55, tm + (t - tm) * 0.55, rng.uniform(1.03, 1.05))
                                for a in (lo, hi) for t in (ta, tb)]
                        pts.append(at(am + rng.uniform(-0.04, 0.04), tm, rng.uniform(1.07, 1.1)))
                        pts += [at(a, t, 0.82) for a in (lo, hi) for t in (ta, tb)]
                        cobbles += go.hull(bm, pts)
                verts = list({v for f in core + cobbles for v in f.verts})
                for v in verts:  # pieces lean apart: pushed out, more at the top
                    v.co += out * (gap + v.co.z * 0.21)
                bm.normal_update()
                for f in core:
                    broken = f.normal.dot(out) < -0.2 and f.normal.z < 0.8
                    (fresh if broken else veins).append(f)
                rock += cobbles
            # Crystals growing out of the cracks, tallest in the middle, shorter towards the rim.
            grow = random.Random(seed * 7 + 1)
            spots = [(V((0, 0, height * 0.72)), 1.0)]
            for c in cuts:
                for t in (0.22, 0.42, 0.62, 0.8, 0.96):  # the whole crack, down to the rim
                    t += grow.uniform(-0.05, 0.05)
                    spots.append((gt.polar(c, radius * t, height * math.cos(t * math.pi / 2) * 0.8), 1.0 - t * 0.75))
            for k, (base, size) in enumerate(spots):
                count = 6 + grow.randrange(2) if k == 0 else 1 + grow.randrange(2)
                for _ in range(count):
                    d = V((grow.uniform(-0.45, 0.45), grow.uniform(-0.45, 0.45), 1.0))
                    if k > 0:
                        d += V((base.x, base.y, 0)).normalized() * 0.5
                    r = grow.uniform(0.06, 0.09) * (0.6 + 0.4 * size)
                    length = grow.uniform(0.4, 0.68) * size if k == 0 else grow.uniform(0.18, 0.32) * (0.5 + size)
                    b = base + V((grow.uniform(-0.05, 0.05), grow.uniform(-0.05, 0.05), -0.05))
                    if stage == "full":
                        metal += prism(bm, grow, b, d, r, length, tip=1.6)
                    elif grow.random() < 0.6:  # broken off: a stub
                        metal += prism(bm, grow, b, d, r, length * 0.25, tip=0.0)
        pebbles = random.Random(seed * 7 + 3)
        for _ in range(6):
            s_ = pebbles.uniform(0.035, 0.06)
            rock += go.rock_block(bm, pebbles, gt.polar(pebbles.uniform(0, math.tau), pebbles.uniform(0.78, 0.9), 0.0),
                                  (s_, s_ * 0.9, s_ * 0.7), pebbles.uniform(0, 3))
        rng = random.Random(seed * 7 + 4)
        for group, pal in ((rock, AG_ROCK), (fresh, AG_FRESH)):
            for f in group:
                if f.is_valid:
                    col = shade(pal, f.normal, 0.14, rng)
                    if f.calc_center_median().z < 0.05:
                        col = col * 0.88
                    gt.paint(bm, f, col)
        for f in metal:
            if f.is_valid:
                col = shade(AG_METAL, f.normal, 0.1, rng, top=0.4)
                if rng.random() < 0.2:
                    col = col.lerp(AG_LAVENDER, 0.45)
                gt.paint(bm, f, col)
        for f in veins:
            if f.is_valid:
                gt.paint(bm, f, shade(AG_METAL, f.normal, 0.06, rng, top=0.5) * 0.93)
        stages.append(bm)
    return stages


# --- T5 star-iron -------------------------------------------------------------------------
ST_ROCK = (V((0.27, 0.27, 0.32)), V((0.42, 0.42, 0.48)), V((0.61, 0.61, 0.68)))
ST_RING = (V((0.34, 0.32, 0.31)), V((0.49, 0.46, 0.45)), V((0.66, 0.62, 0.60)))
ST_FRESH = (V((0.50, 0.48, 0.48)), V((0.65, 0.63, 0.62)), V((0.80, 0.78, 0.76)))
ST_METAL = (V((0.24, 0.14, 0.52)), V((0.49, 0.35, 0.88)), V((0.82, 0.72, 1.0)))


def meteorite(bm, rng, centre, size, axis, dents=(), chip=None):
    """A lumpy egg of rock: an icosphere stretched along `axis`, with bowl-shaped dents
    (local direction, angular radius, depth) pressed into it.
    chip: height along the axis above which the top is broken off (squashed to a low rough cap). Returns (faces, chipped faces)."""
    made = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    verts = made["verts"]
    lumps = [(V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized(), rng.uniform(-0.07, 0.07)) for _ in range(7)]
    rot = V((0, 0, 1)).rotation_difference(axis.normalized()).to_matrix()
    chipped = set()
    for v in verts:
        d = v.co.normalized()
        k = 1.0 + sum(a * max(0.0, d.dot(l)) ** 2 for l, a in lumps) + rng.uniform(-0.015, 0.015)
        for p, rad, depth in dents:
            ang = d.angle(p)
            if ang < rad:
                k -= depth * (1.0 - (ang / rad) ** 2)
        q = V((d.x * size[0], d.y * size[0], d.z * size[1])) * k
        if chip is not None and q.z > chip:
            q.z = chip + (q.z - chip) * 0.3 + rng.uniform(-0.025, 0.025)
            chipped.add(v)
        v.co = centre + rot @ q
    faces = list({f for v in verts for f in v.link_faces})
    broken = {f for f in faces if all(v in chipped for v in f.verts)}
    return faces, broken


def pock(bm, tree, rng, point, normal, r):
    """Lines an impact dent: a raised rim around the darker bowl, all dropped onto the surface.
    Returns (rim faces, pit faces)."""
    n = normal.normalized()
    u = n.cross(V((0, 0, 1)) if abs(n.z) < 0.9 else V((1, 0, 0))).normalized()
    v = n.cross(u)
    sides = 7
    start = rng.uniform(0, math.tau)

    def drop(p, lift):
        hit = tree.ray_cast(p + n * 0.3, -n, 0.6)
        return bm.verts.new((hit[0] if hit[0] is not None else p) + n * lift)

    outer, crest, floor = [], [], []
    for i in range(sides):
        a = start + i * math.tau / sides
        d = u * math.cos(a) + v * math.sin(a)
        k = rng.uniform(0.9, 1.1)
        outer.append(drop(point + d * r * k * 1.25, -0.012))
        crest.append(drop(point + d * r * k * 0.95, r * 0.22))
        floor.append(drop(point + d * r * k * 0.5, 0.006))
    rim, pit = [], []
    for i in range(sides):
        j = (i + 1) % sides
        rim.append(bm.faces.new((outer[i], outer[j], crest[j], crest[i])))
        pit.append(bm.faces.new((crest[i], crest[j], floor[j], floor[i])))
    pit.append(bm.faces.new(floor))
    return rim, pit


def burst(bm, rng, base, direction, count, r, length, spread=0.75, stub=False):
    """A starburst of crystal prisms around `direction`."""
    d0 = direction.normalized()
    u = d0.cross(V((0, 0, 1)) if abs(d0.z) < 0.95 else V((1, 0, 0))).normalized()
    v = d0.cross(u)
    faces = []
    for i in range(count):
        if i == 0:
            d, k = d0, 1.0
        else:
            a = i * math.tau / max(1, count - 1) + rng.uniform(-0.3, 0.3)
            d = (d0 + (u * math.cos(a) + v * math.sin(a)) * math.tan(spread) * rng.uniform(0.7, 1.0)).normalized()
            k = rng.uniform(0.6, 0.85)
        if stub:
            faces += prism(bm, rng, base, d, r * k, length * 0.22, tip=0.0)
        else:
            faces += prism(bm, rng, base, d, r * k, length * k, tip=1.7)
    return faces


def stariron(seed):
    """Returns (full, half, empty) bmeshes of one star-iron node: a pitted, slanted meteorite in a ring
    of scorched stones, violet veins in its cracks and starbursts of violet crystal prisms."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        rock, pits, ring, fresh, metal, veins = [], [], [], [], [], []
        ring_rng = random.Random(seed * 7 + 8)
        rock_, fresh_ = crater_ring(bm, ring_rng, 0.47, 0.38, 0.65)
        if stage == "empty":
            ring += rock_
            fresh += fresh_
            floor = []
            for i in range(10):
                a = i * math.tau / 10
                floor.append(gt.polar(a, 0.5, 0.0))
                floor.append(gt.polar(a, 0.38, 0.06 + rng.uniform(-0.015, 0.015)))
            fresh += go.hull(bm, floor)
            bits = random.Random(seed * 7 + 1)
            for _ in range(5):
                c = gt.polar(bits.uniform(0, math.tau), bits.uniform(0.05, 0.3), 0.06)
                metal += prism(bm, bits, c, V((bits.uniform(-0.6, 0.6), bits.uniform(-0.6, 0.6), 1)),
                               bits.uniform(0.018, 0.026), bits.uniform(0.03, 0.05))
        else:
            ring += rock_ + fresh_
            lean = rng.uniform(0, math.tau)
            axis = gt.polar(lean, rng.uniform(0.35, 0.5), 1.0)
            centre = V((0, 0, 0.47)) + gt.polar(lean, 0.06, 0.0)
            size = (rng.uniform(0.42, 0.46), rng.uniform(0.56, 0.62))
            chip = size[1] * 0.45 if stage == "half" else None
            # Impact pits all over the meteorite (same spots in both stages; the chipped top has none).
            dent = random.Random(seed * 7 + 5)
            spots = []
            for _ in range(300):
                if len(spots) >= 13:
                    break
                d = V((dent.gauss(0, 1), dent.gauss(0, 1), dent.gauss(0, 1))).normalized()
                if d.z < -0.35 or any(d.angle(o) < 0.6 for o, _ in spots):
                    continue
                spots.append((d, dent.uniform(0.09, 0.14)))
            faces, broken = meteorite(bm, rng, centre, size, axis, [(d, r / 0.36, r * 1.1) for d, r in spots], chip)
            for f in faces:
                (fresh if f in broken else rock).append(f)
            bm.normal_update()
            tree = BVHTree.FromBMesh(bm)

            def surface(d):
                hit = tree.ray_cast(centre + d * 1.5, -d, 2.0)
                return hit[0] if hit[0] is not None else centre + d * 0.5

            rot = V((0, 0, 1)).rotation_difference(axis.normalized()).to_matrix()
            for d, r in spots:
                hit = tree.ray_cast(centre + (rot @ d) * 1.5, -(rot @ d), 2.0)
                if hit[0] is None or hit[0].z < 0.3:
                    continue
                if chip is not None and (rot.inverted() @ (hit[0] - centre)).z > chip - r:
                    continue
                rim_, pit_ = pock(bm, tree, dent, hit[0], rot @ d, r)
                rock += rim_
                pits += pit_
            bm.normal_update()
            grow = random.Random(seed * 7 + 1)
            top_dir = (axis.normalized() + gt.polar(lean + grow.uniform(1.5, 2.5), 0.6, 0.2)).normalized()
            # Long cracks running down the meteorite from its tip, filled with violet metal.
            vein = random.Random(seed * 7 + 6)
            cracks = 4
            for c in range(cracks):
                phi = c * math.tau / cracks + vein.uniform(-0.4, 0.4)
                line = []
                for step in range(7):
                    theta = 0.25 + step * 0.3
                    phi += vein.uniform(-0.3, 0.3)
                    d = rot @ V((math.sin(theta) * math.cos(phi), math.sin(theta) * math.sin(phi), math.cos(theta)))
                    hit = tree.ray_cast(centre + d * 1.5, -d, 2.0)
                    if hit[0] is None or hit[0].z < 0.12:
                        break
                    line.append((hit[0], hit[1]))
                for (a0, n0), (a1, n1) in zip(line, line[1:]):
                    run = a1 - a0
                    w0 = run.cross(n0).normalized() * 0.022
                    w1 = run.cross(n1).normalized() * 0.022
                    veins += go.hull(bm, [a0 - w0 - n0 * 0.03, a0 + w0 - n0 * 0.03, a1 - w1 - n1 * 0.03, a1 + w1 - n1 * 0.03,
                                          a0 - w0 + n0 * 0.012, a0 + w0 + n0 * 0.012, a1 - w1 + n1 * 0.012, a1 + w1 + n1 * 0.012])
            metal += burst(bm, grow, surface(top_dir) - top_dir * 0.05, top_dir, 6 + grow.randrange(2), 0.085,
                           0.64, stub=stage == "half")
            side = random.Random(seed * 7 + 2)
            for i in range(5):
                a = lean + i * math.tau / 5 + side.uniform(-0.4, 0.4)
                d = gt.polar(a, 1.0, side.uniform(-0.1, 0.7)).normalized()
                faces = burst(bm, side, surface(d) - d * 0.04, d, 4, 0.055, side.uniform(0.26, 0.38), 0.6)
                if stage == "half" and i % 2 == 0:
                    bmesh.ops.delete(bm, geom=faces, context="FACES")
                    continue
                metal += faces
        # A second, uneven row of stones resting on the ring.
        upper = random.Random(seed * 7 + 9)
        count = 6
        for i in range(count):
            a = i * math.tau / count + upper.uniform(-0.3, 0.3)
            r_ = upper.uniform(0.1, 0.15)
            ring += stone(bm, upper, gt.polar(a, upper.uniform(0.47, 0.56), upper.uniform(0.14, 0.24)), r_, r_ * upper.uniform(1.3, 1.9))
        pebbles = random.Random(seed * 7 + 3)
        for _ in range(6):
            s_ = pebbles.uniform(0.035, 0.06)
            ring += go.rock_block(bm, pebbles, gt.polar(pebbles.uniform(0, math.tau), pebbles.uniform(0.8, 0.94), 0.0),
                                  (s_, s_ * 0.9, s_ * 0.8), pebbles.uniform(0, 3))
        rng = random.Random(seed * 7 + 4)
        bm.normal_update()

        def clamp(c):
            return V((min(1.0, c.x), min(1.0, c.y), min(1.0, c.z)))

        for group, pal, k in ((rock, ST_ROCK, 1.0), (pits, ST_ROCK, 0.42), (ring, ST_RING, 1.0), (fresh, ST_FRESH, 1.0)):
            for f in group:
                if f.is_valid:
                    z = f.calc_center_median().z
                    col = shade(pal, f.normal, 0.12, rng) * k
                    if group is rock:  # darker toward the ground, lighter on top
                        col = col * (0.8 + 0.34 * min(1.0, z / 0.9))
                    elif group is ring:
                        col = col * (0.95 + 0.3 * min(1.0, z / 0.5))
                    if z < 0.05:
                        col = col * 0.88
                    gt.paint(bm, f, clamp(col))
        for f in metal:  # crystals: deep violet at the root, pale at the tip
            if f.is_valid:
                far = (f.calc_center_median() - V((0, 0, 0.47))).length
                glow = 0.72 + 0.6 * max(0.0, min(1.0, (far - 0.45) / 0.5))
                gt.paint(bm, f, clamp(shade(ST_METAL, f.normal, 0.12, rng, top=0.4) * glow))
        for f in veins:
            if f.is_valid:
                gt.paint(bm, f, clamp(shade(ST_METAL, f.normal, 0.08, rng, top=0.3) * 1.2))
        stages.append(bm)
    return stages


# --- T6 mythril ---------------------------------------------------------------------------
MY_ROCK = (V((0.53, 0.51, 0.47)), V((0.71, 0.69, 0.64)), V((0.89, 0.87, 0.82)))
MY_FRESH = (V((0.66, 0.64, 0.60)), V((0.80, 0.78, 0.74)), V((0.93, 0.92, 0.88)))
MY_METAL = (V((0.30, 0.50, 0.78)), V((0.52, 0.72, 0.93)), V((0.86, 0.95, 1.0)))


def fang(bm, rng, angle, base_r, height, thick, cut=1.0, vein=False, wide=1.3, steps=6):
    """A curved stone fang standing on the circle: bows outward, then bends in to a point.
    cut < 1 breaks it off at that part of its height. Returns (stone faces, broken top faces, vein faces)."""
    out = gt.polar(angle, 1.0, 0.0)
    side = V((-out.y, out.x, 0.0))
    bow = rng.uniform(0.08, 0.13) * min(1.0, height)
    twist = rng.uniform(-0.12, 0.12)
    spine, rings = [], []
    for i in range(steps + 1):
        t = i / steps
        if t > cut + 1e-6:
            t = cut
        r = base_r + bow * math.sin(math.pi * t) - 0.17 * min(1.0, height) * t ** 3
        c = out * r + side * twist * t + V((0, 0, height * t - 0.04))
        # leaf profile: narrower at the root, widest at 40 %, then a point
        k = thick * ((0.62 + 0.38 * t / 0.4) if t <= 0.4 else max(0.05, (1.0 - ((t - 0.4) / 0.6) ** 1.6) ** 0.9))
        # diamond section: a ridge outside, a flatter back inside
        ring = [c + out * k * 0.7, c + side * k * wide, c - out * k * 0.45, c - side * k * wide]
        if t >= cut - 1e-6 and cut < 1.0:
            ring = [q + V((0, 0, rng.uniform(-0.03, 0.03))) for q in ring]
        spine.append((c + out * k * 0.7, t))
        rings.append(ring)
        if t >= cut - 1e-6 and cut < 1.0:
            break
    stone_, top, strip = [], [], []
    for a, b in zip(rings, rings[1:]):
        stone_ += go.hull(bm, a + b)
    if cut < 1.0:
        bm.normal_update()
        zc = rings[-1][0].z - 0.06
        top = [f for f in stone_ if f.is_valid and f.normal.z > 0.6 and f.calc_center_median().z > zc]
    if vein:  # an inlaid ribbon of metal up the ridge
        pts = [q for q, t in spine if 0.15 <= t <= min(0.82, cut - 0.05)]
        for a, b in zip(pts, pts[1:]):
            w = side * thick * 0.2
            strip += go.hull(bm, [a - w - out * 0.02, a + w - out * 0.02, b - w - out * 0.02, b + w - out * 0.02,
                                  a - w + out * 0.028, a + w + out * 0.028, b - w + out * 0.028, b + w + out * 0.028])
    return stone_, top, strip


def gem(bm, rng, base, r, h, rough=0.0):
    """A big faceted gem standing on its tip: staggered rings of points, widest above the middle."""
    pts = [base]
    for z, k, n in ((0.28, 0.72, 6), (0.62, 1.0, 6), (0.88, 0.6, 5)):
        rot = rng.uniform(0, math.tau)
        for i in range(n):
            a = rot + i * math.tau / n
            q = gt.polar(a, r * k * rng.uniform(0.9 - rough, 1.06), h * z + rng.uniform(-0.03, 0.03) * (1 + rough * 6))
            pts.append(base + q)
    pts.append(base + V((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), h)))
    return go.hull(bm, pts)


def mythril(seed):
    """Returns (full, half, empty) bmeshes of one mythril node: a crown of curved ivory fangs around
    a big pale blue gem, on a ring of pale stones; ribbons and studs of metal on the fangs."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        rock, fangs, fresh, metal = [], [], [], []
        ring_rng = random.Random(seed * 7 + 8)
        rock_, fresh_ = crater_ring(bm, ring_rng, 0.54, 0.25, 0.75)
        if stage == "empty":
            rock += rock_
            fresh += fresh_
            floor = []
            for i in range(10):
                a = i * math.tau / 10
                floor.append(gt.polar(a, 0.54, 0.0))
                floor.append(gt.polar(a, 0.4, 0.06 + rng.uniform(-0.015, 0.015)))
            fresh += go.hull(bm, floor)
            bits = random.Random(seed * 7 + 1)
            for _ in range(5):
                c = gt.polar(bits.uniform(0, math.tau), bits.uniform(0.05, 0.3), 0.06)
                metal += nugget(bm, bits, c, bits.uniform(0.04, 0.06), 0.8, 8)
        else:
            rock += rock_ + fresh_
            n = 5
            rot = rng.uniform(0, math.tau)
            grow = random.Random(seed * 7 + 1)
            for i in range(n):  # inner row: tall slim fangs
                a = rot + i * math.tau / n + rng.uniform(-0.1, 0.1)
                height = rng.uniform(0.98, 1.22)
                cut = grow.uniform(0.5, 0.68) if stage == "half" else 1.0
                stone_, top, strip = fang(bm, rng, a, 0.4, height, rng.uniform(0.105, 0.125), cut, wide=1.15)
                fangs += [f for f in stone_ if f not in top]
                fresh += top
            m = n + 1
            for i in range(m):  # outer row: short broad petals with ribbons and studs of metal
                a = rot + (i + 0.5) * math.tau / m + rng.uniform(-0.1, 0.1)
                height = rng.uniform(0.56, 0.7)
                broken = stage == "half" and grow.random() < 0.35
                cut = grow.uniform(0.62, 0.85) if broken else 1.0
                vein = i % 2 == 0
                stone_, top, strip = fang(bm, rng, a, 0.5, height, rng.uniform(0.095, 0.115), cut, vein=vein,
                                          wide=1.45, steps=5)
                fangs += [f for f in stone_ if f not in top]
                fresh += top
                metal += strip
                if not vein and not (stage == "half" and i % 4 == 1):  # a stud on the outside
                    out = gt.polar(a, 1.0, 0.0)
                    metal += nugget(bm, grow, out * 0.665 + V((0, 0, height * 0.45)), 0.045, 0.9, 8)
            core = random.Random(seed * 7 + 2)
            if stage == "full":
                metal += gem(bm, core, V((0, 0, 0.12)), 0.34, 0.8)
            else:
                metal += gem(bm, core, V((0, 0, 0.14)), 0.3, 0.62, rough=0.12)
        pebbles = random.Random(seed * 7 + 3)
        for _ in range(6):
            s_ = pebbles.uniform(0.035, 0.06)
            rock += go.rock_block(bm, pebbles, gt.polar(pebbles.uniform(0, math.tau), pebbles.uniform(0.8, 0.94), 0.0),
                                  (s_, s_ * 0.9, s_ * 0.8), pebbles.uniform(0, 3))
        rng = random.Random(seed * 7 + 4)
        bm.normal_update()

        def clamp(c):
            return V((min(1.0, c.x), min(1.0, c.y), min(1.0, c.z)))

        for group, pal in ((rock, MY_ROCK), (fangs, MY_ROCK), (fresh, MY_FRESH)):
            for f in group:
                if f.is_valid:
                    z = f.calc_center_median().z
                    col = shade(pal, f.normal, 0.1, rng)
                    if group is fangs:  # shaded at the root, bright at the tip
                        col = col * (0.86 + 0.2 * min(1.0, z / 1.0))
                    elif group is rock:
                        col = col * 0.9
                    if z < 0.05:
                        col = col * 0.9
                    gt.paint(bm, f, clamp(col))
        for f in metal:
            if f.is_valid:
                z = f.calc_center_median().z
                f.material_index = 1  # "Glow": lit from inside in the game
                gt.paint(bm, f, clamp(shade(MY_METAL, f.normal, 0.1, rng, top=0.45) * (0.85 + 0.25 * min(1.0, z / 0.9))))
        stages.append(bm)
    return stages


SPECIES = [("Copper", copper, 3, 101), ("Iron", iron, 3, 111), ("Cobalt", cobalt, 3, 121),
           ("Silverite", silverite, 3, 131), ("StarIron", stariron, 3, 141), ("Mythril", mythril, 3, 151)]
PARTS = ("", "_Half", "_Empty")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Ore")
    glow = bpy.data.materials.new("Glow")  # faces with material index 1 (mythril metal)
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    for name, build, count, seed in SPECIES:
        if ONLY and ONLY.lower() != name.lower():
            continue
        for k in range(count):
            for part, bm in zip(PARTS, build(seed + k)):
                mesh = bpy.data.meshes.new("%s%s_%d" % (name, part, k + 1))
                bm.to_mesh(mesh)
                bm.free()
                for p in mesh.polygons:
                    p.use_smooth = False
                mesh.color_attributes.active_color = mesh.color_attributes["Col"]
                mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
                mesh.materials.append(mat)
                if any(p.material_index == 1 for p in mesh.polygons):
                    mesh.materials.append(glow)
                obj = bpy.data.objects.new(mesh.name, mesh)
                bpy.context.collection.objects.link(obj)
                tris = sum(len(p.vertices) - 2 for p in mesh.polygons)
                print("%-16s tris: %d" % (obj.name, tris))
                bpy.ops.object.select_all(action="DESELECT")
                obj.select_set(True)
                bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, obj.name + ".glb"), export_format="GLB",
                                          use_selection=True, export_yup=True, export_colors=True,
                                          export_normals=True, export_texcoords=False, export_apply=True)
                bpy.data.objects.remove(obj)


if __name__ == "__main__":
    main()
