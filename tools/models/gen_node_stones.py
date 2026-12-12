"""Stone nodes per tier (T1 limestone ...), each with its three quarrying stages.

Run headless:  blender -b -P tools/models/gen_node_stones.py -- [out_dir] [species]

Per species and variant k (1..3), one glb each (vertex colours "Col", sRGB, flat shaded, no textures):
  <Species>_k.glb        full node
  <Species>_Half_k.glb   half quarried: the upper part is gone, fresh pale faces, loose blocks
  <Species>_Empty_k.glb  quarried out: a low base with rubble
Z up, base at z=0. game/data/visuals.json "node_models" maps rock_t<N> to these (models / half / stumps).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_ore_node as go  # noqa: E402  (hull)
import gen_trees as gt  # noqa: E402  (paint, polar, SUN)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "game/assets/nature/stones"
ONLY = ARGS[1] if len(ARGS) > 1 else ""

V = Vector
PARTS = ("", "_Half", "_Empty")


def shade(pal, normal, jitter, rng, top=0.5):
    """Painted light like the trees: towards sun / sky -> light, undersides -> dark."""
    k = top * normal.z + (1.0 - top) * normal.dot(gt.SUN) + rng.uniform(-jitter, jitter)
    k = max(-1.0, min(1.0, k))
    return pal[1].lerp(pal[2], k) if k > 0.0 else pal[1].lerp(pal[0], -k)


def clip(poly, point, normal):
    """Convex 2D polygon (list of (x, y)) cut by a line: keeps the side the normal points to."""
    out = []
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        da = (a[0] - point[0]) * normal[0] + (a[1] - point[1]) * normal[1]
        db = (b[0] - point[0]) * normal[0] + (b[1] - point[1]) * normal[1]
        if da >= 0.0:
            out.append(a)
        if (da >= 0.0) != (db >= 0.0):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def centroid(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def inside(poly, p, margin=0.0):
    """True when p lies inside the convex counter-clockwise polygon, at least margin from its edges."""
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        ex, ey = b[0] - a[0], b[1] - a[1]
        d = (ex * (p[1] - a[1]) - ey * (p[0] - a[0])) / max(1e-6, math.hypot(ex, ey))
        if d < margin:
            return False
    return True


def slab(bm, rng, poly, z0, thick, bevel=0.035, gap=0.01):
    """A thick stone slab over a convex footprint: flat top, bevelled top and bottom edges."""
    cx, cy = centroid(poly)

    def ring(inset, z, wobble=0.0):
        pts = []
        for x, y in poly:
            d = math.hypot(cx - x, cy - y)
            k = min(0.45, (inset + gap) / max(d, 1e-4))
            pts.append(V((x + (cx - x) * k, y + (cy - y) * k, z + rng.uniform(-wobble, wobble))))
        return pts

    pts = ring(bevel * 0.9, z0) + ring(0.0, z0 + thick * 0.28, thick * 0.07)
    pts += ring(0.0, z0 + thick * 0.66, thick * 0.07) + ring(bevel, z0 + thick)
    return go.hull(bm, pts)


def spiral(bm, centre, r, turn, color):
    """An ammonite drawn on a flat top: a spiral ribbon with short ribs on the outer whorl."""
    steps, turns, w = 30, 2.2, r * 0.12
    prev = None
    for i in range(steps + 1):
        t = i / steps
        a = turn + t * turns * math.tau
        rr = r * (0.12 + 0.88 * t)
        ww = w * (0.6 + 0.6 * t)
        cur = (centre + gt.polar(a, rr - ww, 0.0), centre + gt.polar(a, rr + ww, 0.0))
        if prev:
            gt.paint(bm, bm.faces.new([bm.verts.new(p) for p in (prev[0], prev[1], cur[1], cur[0])]), color)
        prev = cur
        if t > 0.6 and i % 3 == 0:  # ribs across the outer whorl
            gap = r * 0.88 / turns
            p0, p1 = centre + gt.polar(a, rr - gap * 0.8, 0.0), centre + gt.polar(a, rr, 0.0)
            side = gt.polar(a + math.pi / 2, ww * 0.55, 0.0)
            gt.paint(bm, bm.faces.new([bm.verts.new(p) for p in (p0 - side, p0 + side, p1 + side, p1 - side)]), color)


def chip(bm, rng, centre, size):
    """A loose block of rubble."""
    return go.rock_block(bm, rng, centre, (size * rng.uniform(0.8, 1.2), size * rng.uniform(0.7, 1.0),
                                           size * rng.uniform(0.9, 1.4)), rng.uniform(0, math.tau))


# --- T1 limestone ----------------------------------------------------------------------
LS_ROCK = (V((0.46, 0.41, 0.33)), V((0.74, 0.69, 0.60)), V((0.85, 0.81, 0.72)))
LS_FRESH = (V((0.56, 0.51, 0.42)), V((0.80, 0.76, 0.66)), V((0.89, 0.86, 0.77)))
LS_FOSSIL = V((0.52, 0.42, 0.28))


def limestone(seed):
    """A broad stepped stack of thick cream slabs, each cut into angular blocks; ammonites on the treads."""
    rng = random.Random(seed)
    back = rng.uniform(0, math.tau)  # the stack steps up towards one back corner
    cb, sb = math.cos(back), math.sin(back)

    def world(x, y):  # local: x along the stack, +y the back
        return (x * cb - y * sb, x * sb + y * cb)

    half_x = (0.66, 0.60, 0.46, 0.40, 0.27)
    half_y = (0.52, 0.47, 0.35, 0.30, 0.20)
    side = rng.choice((-1.0, 1.0))  # which side the tall corner is on
    layers, z = [], 0.0
    for i, (hx, hy) in enumerate(zip(half_x, half_y)):
        ox = side * (half_x[0] - hx) * rng.uniform(0.7, 0.95)
        oy = (half_y[0] - hy) * rng.uniform(0.75, 0.95)
        poly = []
        for qx, qy in ((1, -1), (1, 1), (-1, 1), (-1, -1)):  # a rectangle with chamfered corners, CCW
            ch = rng.uniform(0.18, 0.4)
            a = (qx * hx * rng.uniform(0.94, 1.05), qy * hy * (1.0 - ch) * rng.uniform(0.9, 1.05))
            b = (qx * hx * (1.0 - ch * 0.8) * rng.uniform(0.9, 1.05), qy * hy * rng.uniform(0.94, 1.05))
            poly += [b, a] if qx * qy < 0 else [a, b]
        poly = [world(ox + x, oy + y) for x, y in poly]
        thick = rng.uniform(0.17, 0.2) * (1.15 if i == 0 else 1.0)
        # cut the layer across into blocks lying side by side
        cuts = (2 if i <= 1 else 1 if i <= 3 else 0)
        pieces = [poly]
        for c in range(cuts):
            at = hx * (rng.uniform(-0.2, 0.2) if cuts == 1 else (-0.36, 0.36)[c] + rng.uniform(-0.1, 0.1))
            lean = rng.uniform(-0.3, 0.3)
            n = (math.cos(lean), math.sin(lean))
            p, n = world(ox + at, oy), world(*n)
            pieces = [q for piece in pieces for q in (clip(piece, p, n), clip(piece, p, (-n[0], -n[1]))) if len(q) >= 3]
        if i == 0:  # the base: the middle block is split front / back too
            mid = min(pieces, key=lambda q: (V(centroid(q)) - V(world(ox, oy))).length)
            pieces.remove(mid)
            p, n = world(ox, oy + hy * rng.uniform(-0.15, 0.25)), world(0.0, 1.0)
            pieces += [clip(mid, p, n), clip(mid, p, (-n[0], -n[1]))]
        pieces = [(q, thick * rng.uniform(0.86, 1.08)) for q in pieces]
        layers.append({"poly": poly, "z": z, "thick": thick, "pieces": pieces, "c": world(ox, oy), "h": (hx, hy),
                       "o": (ox, oy)})
        z += thick * 0.88
    # ammonites on the treads: on a layer's top, outside the layer above
    fossils = []
    for i in (1, 3, 1, 2, 0, 0):
        if len(fossils) >= 2:
            break
        lay, up = layers[i], layers[i + 1]
        for _ in range(400):
            p = world(lay["o"][0] + rng.uniform(-1, 1) * lay["h"][0], lay["o"][1] + rng.uniform(-1, 1) * lay["h"][1])
            r = rng.uniform(0.085, 0.1)
            piece = next((q for q in lay["pieces"] if inside(q[0], p)), None)
            if piece and inside(lay["poly"], p, r + 0.03) and not inside(up["poly"], p, -r - 0.01) and all(
                    (V(p) - V(f[1])).length > 0.3 for f in fossils):
                fossils.append((i, p, r, lay["z"] + piece[1] + 0.004, rng.uniform(0, math.tau)))
                break
    rubble = []
    for _ in range(9):
        a = rng.uniform(0, math.tau)
        d = world(math.cos(a) * half_x[0] * rng.uniform(1.08, 1.25), math.sin(a) * half_y[0] * rng.uniform(1.1, 1.3))
        rubble.append((V((d[0], d[1], 0.0)), rng.uniform(0.04, 0.09)))

    out = []
    for stage in range(3):
        bm = bmesh.new()
        r2 = random.Random(seed * 7 + stage)
        keep = (5, 3, 1)[stage]
        for i, lay in enumerate(layers[:keep]):
            pieces = lay["pieces"]
            gone = None
            if stage == 1 and i == keep - 1:  # the top layer left is already broken: one block is gone
                gone, pieces = pieces[-1], pieces[:-1]
            if stage == 2:  # the base is cracked into uneven chunks
                r3 = random.Random(seed * 7 + 5)
                broken = []
                for poly, thick in pieces:
                    c = centroid(poly)
                    lean = r3.uniform(0, math.pi)
                    n = (math.cos(lean), math.sin(lean))
                    for q in (clip(poly, c, n), clip(poly, c, (-n[0], -n[1]))):
                        if len(q) >= 3:
                            broken.append((q, thick * r3.uniform(0.62, 1.0)))
                pieces = broken
            for poly, thick in pieces:
                top_z = lay["z"] + thick
                tint = r2.uniform(0.93, 1.04)  # each block a touch different, so the joints read
                for f in slab(bm, r2, poly, lay["z"], thick):
                    c = f.calc_center_median()
                    covered = stage > 0 and f.normal.z > 0.6 and c.z > top_z - 0.02 and (
                        i == keep - 1 or inside(layers[i + 1]["poly"], (c.x, c.y), -0.02))
                    cut_side = gone is not None and f.normal.z < 0.5 and inside(gone[0], (c.x, c.y), -0.05)
                    pal = LS_FRESH if covered or cut_side else LS_ROCK
                    gt.paint(bm, f, shade(pal, f.normal, 0.07, r2, 0.62) * tint)
        for i, p, r, zz, turn in fossils:
            if i < keep - (1 if stage else 0):
                spiral(bm, V((p[0], p[1], zz)), r, turn, LS_FOSSIL)
        for centre, size in rubble[:(3, 6, 9)[stage]]:
            size *= (1.0, 1.3, 1.4)[stage]
            for f in chip(bm, r2, centre, size):
                gt.paint(bm, f, shade(LS_FRESH if stage else LS_ROCK, f.normal, 0.07, r2, 0.62))
        out.append(bm)
    return out


# --- T2 sandstone ----------------------------------------------------------------------
SS_ROCK = (V((0.45, 0.33, 0.24)), V((0.70, 0.57, 0.43)), V((0.82, 0.71, 0.56)))
SS_BAND = (V((0.34, 0.21, 0.16)), V((0.54, 0.36, 0.27)), V((0.64, 0.45, 0.34)))
SS_FRESH = (V((0.58, 0.50, 0.38)), V((0.79, 0.72, 0.59)), V((0.87, 0.82, 0.70)))
SS_CRACK = V((0.55, 0.41, 0.27))
SS_SAND = (V((0.56, 0.46, 0.32)), V((0.70, 0.59, 0.42)), V((0.77, 0.67, 0.49)))


def disc(bm, rng, centre, z0, radius, thick, sides=9, stretch=1.0):
    """A rounded layer of weathered rock: bulging sides, flat top; returns (faces, top z)."""
    rot = rng.uniform(0, math.tau)
    turn = rng.uniform(0, math.tau)
    rim = []
    for i in range(sides):
        a = rot + i * math.tau / sides + rng.uniform(-0.12, 0.12)
        rim.append((a, radius * rng.uniform(0.9, 1.06)))

    def ring(k, z, wobble=0.0):
        pts = []
        for a, r in rim:
            x, y = math.cos(a) * r * k * stretch, math.sin(a) * r * k / stretch
            pts.append(V((centre[0] + x * math.cos(turn) - y * math.sin(turn),
                          centre[1] + x * math.sin(turn) + y * math.cos(turn), z + rng.uniform(-wobble, wobble))))
        return pts

    pts = ring(0.8, z0) + ring(1.0, z0 + thick * 0.33, thick * 0.06) + ring(0.97, z0 + thick * 0.7, thick * 0.06)
    pts += ring(0.74, z0 + thick)
    return go.hull(bm, pts), z0 + thick


def sandstone(seed):
    """A mushroom rock of banded layers: broad base, thin neck, wide cap; a small stack beside it, sand below."""
    rng = random.Random(seed)
    lean = rng.uniform(0, math.tau)
    # (radius, thickness) from the ground up: base, shoulder, neck, cap, top plate
    profile = ((0.50, 0.21), (0.43, 0.17), (0.35, 0.14), (0.25, 0.12), (0.23, 0.12), (0.32, 0.11),
               (0.58, 0.20), (0.54, 0.16), (0.36, 0.07))
    main, z = [], 0.0
    for i, (r, t) in enumerate(profile):
        d = rng.uniform(0.0, 0.035) + (0.03 if i >= 6 else 0.0)
        a = lean + rng.uniform(-1.0, 1.0)
        main.append(((math.cos(a) * d, math.sin(a) * d), z, r * rng.uniform(0.95, 1.05), t * rng.uniform(0.92, 1.08),
                     rng.uniform(1.0, 1.12)))
        z += main[-1][3] * 0.86
    sa = rng.uniform(0, math.tau)
    sc = (math.cos(sa) * 0.56, math.sin(sa) * 0.56)
    small, z = [], 0.0
    for r, t in ((0.25, 0.19), (0.21, 0.16), (0.18, 0.15)):
        small.append(((sc[0] + rng.uniform(-0.02, 0.02), sc[1] + rng.uniform(-0.02, 0.02)), z, r, t, 1.05))
        z += t * 0.84
    pebbles = [(rng.uniform(0, math.tau), rng.uniform(0.56, 0.72), rng.uniform(0.04, 0.065)) for _ in range(6)]
    blocks = [(sa + math.pi + rng.uniform(-1.6, 1.6), rng.uniform(0.58, 0.72), rng.uniform(0.08, 0.13)) for _ in range(5)]

    out = []
    for stage in range(3):
        bm = bmesh.new()
        r2 = random.Random(seed * 7 + stage)
        # sand patch
        pts = [V((0, 0, 0.06))]
        r3 = random.Random(seed * 7 + 9)
        for i in range(11):
            a = i * math.tau / 11
            rr = r3.uniform(0.6, 0.74)
            pts += [gt.polar(a, rr, 0.0), gt.polar(a + 0.2, rr * 0.7, 0.035)]
        for f in go.hull(bm, pts):
            gt.paint(bm, f, shade(SS_SAND, f.normal, 0.05, r2, 0.7))

        def stack(discs, fresh_top):
            for i, (c, z0, r, t, st) in enumerate(discs):
                faces, top = disc(bm, r2, c, z0, r, t, 9 if r > 0.3 else 8, st)
                tint = r2.uniform(0.94, 1.05)
                for f in faces:
                    if fresh_top and i == len(discs) - 1 and f.normal.z > 0.7:
                        gt.paint(bm, f, shade(SS_FRESH, f.normal, 0.05, r2, 0.6))
                        continue
                    band = f.normal.z < -0.15 or (i % 2 == 1 and abs(f.normal.z) < 0.6 and f.calc_center_median().z < z0 + t * 0.55)
                    gt.paint(bm, f, shade(SS_BAND if band else SS_ROCK, f.normal, 0.07, r2, 0.55) * tint)
            if fresh_top and discs:  # cracks across the freshly broken top
                c, z0, r, t, st = discs[-1]
                zz = z0 + t + 0.004
                o = V((c[0], c[1], zz))
                for k in range(4):
                    a = r2.uniform(0, math.tau) if k == 0 else a + math.tau / 4 + r2.uniform(-0.4, 0.4)
                    tip = o + gt.polar(a, r * 0.66, 0.0)
                    side = gt.polar(a + math.pi / 2, 0.012, 0.0)
                    gt.paint(bm, bm.faces.new([bm.verts.new(q) for q in (o - side, o + side, tip)]), SS_CRACK)

        stack(main[:(9, 3, 1)[stage]], stage > 0)
        stack(small[:(3, 3, 0)[stage]], False)
        for a, d, size in pebbles:
            for f in nug(bm, r2, gt.polar(a, d, size * 0.5), size):
                gt.paint(bm, f, shade(SS_ROCK, f.normal, 0.07, r2, 0.55))
        for a, d, size in blocks[:(0, 3, 5)[stage]]:
            for f in chip(bm, r2, gt.polar(a, d, 0.0), size):
                c = f.calc_center_median()
                gt.paint(bm, f, shade(SS_BAND if 0.35 * size < c.z < 0.75 * size and abs(f.normal.z) < 0.5 else
                                      SS_FRESH if f.normal.z > 0.6 else SS_ROCK, f.normal, 0.07, r2, 0.55))
        out.append(bm)
    return out


def nug(bm, rng, centre, r):
    """A small rounded pebble."""
    pts = []
    for i in range(10):
        zz = 1.0 - 2.0 * (i + 0.5) / 10
        a = i * 2.39996
        k = math.sqrt(max(0.0, 1.0 - zz * zz)) * r * rng.uniform(0.85, 1.1)
        pts.append(centre + V((math.cos(a) * k, math.sin(a) * k, zz * r * 0.7)))
    return go.hull(bm, pts)


# --- T3 granite ------------------------------------------------------------------------
GR_ROCK = (V((0.47, 0.38, 0.37)), V((0.71, 0.60, 0.58)), V((0.81, 0.72, 0.69)))
GR_FRESH = (V((0.53, 0.47, 0.46)), V((0.74, 0.67, 0.65)), V((0.82, 0.77, 0.74)))
GR_DARK = V((0.56, 0.50, 0.51))
GR_CRACK = V((0.60, 0.52, 0.51))
GR_PALE = V((0.90, 0.85, 0.81))


def cham(bm, rng, centre, half, yaw, cut):
    """A block with every edge and corner cut off: eight-sided faces, between a box and a boulder."""
    hx, hy, hz = half
    c, s_ = math.cos(yaw), math.sin(yaw)
    pts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                c1, c2, c3 = (cut * rng.uniform(0.78, 1.2) for _ in range(3))
                for x, y, z in ((hx - c1, hy - c1, hz), (hx - c2, hy, hz - c2), (hx, hy - c3, hz - c3)):
                    x, y = sx * x, sy * y
                    pts.append(centre + V((x * c - y * s_, x * s_ + y * c, sz * z)))
    return go.hull(bm, pts)


def speckle(bm, rng, faces, dark, pale, density=1.0):
    """Mineral grains: small dark and pale flecks lying on the big faces."""
    for f in list(faces):
        area = f.calc_area()
        if area < 0.02:
            continue
        o, n = f.calc_center_median(), f.normal.copy()
        u = n.orthogonal().normalized()
        v = n.cross(u)
        reach = math.sqrt(area) * 0.32
        for _ in range(max(1, int(area * 17 * density + rng.random()))):
            q = o + u * rng.uniform(-reach, reach) + v * rng.uniform(-reach, reach) + n * 0.003
            r = rng.uniform(0.028, 0.05)
            turn = rng.uniform(0, math.tau)
            k = rng.choice((4, 5))
            ring = [q + (u * math.cos(turn + i * math.tau / k) + v * math.sin(turn + i * math.tau / k)) * r * rng.uniform(0.7, 1.2)
                    for i in range(k)]
            gt.paint(bm, bm.faces.new([bm.verts.new(x) for x in ring]), dark if rng.random() < 0.6 else pale)


def strip(bm, line, n, width, color):
    """A thin painted line through the points, lying on a surface whose normal is n."""
    for a, b in zip(line, line[1:]):
        side = n.cross(b - a).normalized() * width
        lift = n * 0.004
        f = bm.faces.new([bm.verts.new(q + lift) for q in (a - side, a + side, b + side * 0.6, b - side * 0.6)])
        f.normal_update()
        if f.normal.dot(n) < 0.0:
            f.normal_flip()
        gt.paint(bm, f, color)


def crack(bm, rng, face, color, width=0.009):
    """A thin broken line across a face, from one edge through the middle to the opposite edge."""
    o, n = face.calc_center_median(), face.normal.copy()
    edges = list(face.edges)
    i = rng.randrange(len(edges))
    j = (i + len(edges) // 2) % len(edges)
    ends = []
    for e in (edges[i], edges[j]):
        t = rng.uniform(0.2, 0.8)
        ends.append(e.verts[0].co.lerp(e.verts[1].co, t))
    u = n.orthogonal().normalized()
    mid = o + (u * rng.uniform(-1, 1) + n.cross(u) * rng.uniform(-1, 1)) * math.sqrt(face.calc_area()) * 0.1
    strip(bm, [o + (ends[0] - o) * 0.92, mid, o + (ends[1] - o) * 0.92], n, width, color)


def shard(bm, rng, centre, size):
    """A small angular splinter of rock."""
    from mathutils import Euler
    rot = Euler((rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0, math.tau))).to_matrix()
    pts = [centre + rot @ V((x * size * rng.uniform(0.6, 1.2), y * size * rng.uniform(0.5, 1.0), z * size * rng.uniform(0.45, 0.9)))
           for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    return go.hull(bm, pts)


def granite(seed):
    """A cube of eight big blocks with cut-off edges, pink-grey with dark and pale grains."""
    rng = random.Random(seed)
    spin = rng.uniform(0, math.tau)
    cs, sn = math.cos(spin), math.sin(spin)
    blocks = []  # (centre local, half sizes, yaw, layer)
    for layer in (0, 1):
        px, py = rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06)
        z0 = 0.0 if layer == 0 else 0.55
        for qx in (-1, 1):
            for qy in (-1, 1):
                ex = rng.uniform(0.54, 0.6) - (0.03 if layer else 0.0)  # outer extent
                ey = rng.uniform(0.54, 0.6) - (0.03 if layer else 0.0)
                hx, hy = (ex - qx * px) / 2, (ey - qy * py) / 2
                hz = rng.uniform(0.28, 0.305) if layer == 0 else rng.uniform(0.26, 0.29)
                x, y = px + qx * hx, py + qy * hy
                blocks.append(((x * cs - y * sn, x * sn + y * cs, z0 + hz), (hx + 0.012, hy + 0.012, hz),
                               spin + rng.uniform(-0.07, 0.07), layer, rng.random()))
    chips = []  # many small splinters hugging the foot of the cube
    for i in range(38):
        t = (i + rng.uniform(0.0, 1.0)) / 38 * 4.0
        edge, along = int(t), (t % 1.0) * 2.0 - 1.0
        size = rng.uniform(0.026, 0.066)
        out_ = 0.57 + size * rng.uniform(0.0, 2.2)
        x, y = ((out_, along * 0.6), (-along * 0.6, out_), (-out_, -along * 0.6), (along * 0.6, -out_))[edge]
        chips.append((V((x * cs - y * sn, x * sn + y * cs, size * 0.45)), size))
        if rng.random() < 0.3:  # one resting on another
            chips.append((V((x * cs - y * sn, x * sn + y * cs, size * 1.3)) + V((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), 0)),
                          size * 0.7))
    keep_top = rng.randrange(4)  # the upper block still standing when half quarried
    rubble = [(rng.uniform(0, math.tau), rng.uniform(0.72, 0.9), rng.uniform(0.06, 0.11), rng.uniform(0, math.tau))
              for _ in range(8)]

    out = []
    for stage in range(3):
        bm = bmesh.new()
        r2 = random.Random(seed * 7 + stage)
        r3 = random.Random(seed * 7 + 5)
        for idx, (c, half, yaw, layer, _) in enumerate(blocks):
            fresh_all = False
            if layer == 1:
                if stage == 2 or (stage == 1 and idx - 4 != keep_top):
                    continue
                if stage == 1:  # what is left of the top: a smaller, freshly split block
                    half = (half[0] * 0.8, half[1] * 0.8, half[2] * 0.85)
                    c = (c[0] * 0.9, c[1] * 0.9, 0.55 + half[2])
                    fresh_all = True
            elif stage == 2:  # the base split down to low stumps
                k = r3.uniform(0.6, 0.95)
                half = (half[0] * r3.uniform(0.9, 1.0), half[1] * r3.uniform(0.9, 1.0), half[2] * k)
                c = (c[0], c[1], half[2])
                yaw += r3.uniform(-0.12, 0.12)
            cut = min(half) * 0.52 if stage == 2 and layer == 0 else min(half[0], half[1], half[2]) * 0.44
            faces = cham(bm, r2, V(c), half, yaw, cut)
            tint = r2.uniform(0.95, 1.05)
            top_z = c[2] + half[2]
            for f in faces:
                fresh = fresh_all or (stage > 0 and layer == 0 and f.normal.z > 0.3 and f.calc_center_median().z > top_z - half[2] * 0.7)
                gt.paint(bm, f, shade(GR_FRESH if fresh else GR_ROCK, f.normal, 0.05, r2, 0.55) * tint)
                if fresh and f.calc_area() > 0.05 and r2.random() < 0.8:
                    crack(bm, r2, f, GR_CRACK)
            speckle(bm, r2, faces, GR_DARK, GR_PALE)
        for a, d, size, yaw in rubble[:(2, 5, 8)[stage]]:
            size *= (1.0, 1.15, 1.2)[stage]
            faces = cham(bm, r2, gt.polar(a, d, size * 0.8), (size, size * 0.85, size * 0.8), yaw, size * 0.4)
            for f in faces:
                gt.paint(bm, f, shade(GR_FRESH if stage else GR_ROCK, f.normal, 0.05, r2, 0.55))
        for centre, size in chips:
            tint = r2.uniform(0.9, 1.06)
            for f in shard(bm, r2, centre, size):
                gt.paint(bm, f, shade(GR_FRESH if r2.random() < 0.3 else GR_ROCK, f.normal, 0.06, r2, 0.55) * tint)
        out.append(bm)
    return out


# --- T4 basalt -------------------------------------------------------------------------
BA_ROCK = (V((0.21, 0.23, 0.27)), V((0.39, 0.42, 0.48)), V((0.53, 0.57, 0.63)))
BA_FRESH = (V((0.33, 0.36, 0.41)), V((0.52, 0.56, 0.62)), V((0.64, 0.68, 0.73)))
BA_CRACK = V((0.30, 0.33, 0.38))


def hex_prism(bm, rng, base, axis, radius, length, turn, bevel=0.03, foot=False):
    """A six-sided column from base along axis, its end edges bevelled (foot: the base end is left square)."""
    axis = axis.normalized()
    u = axis.orthogonal().normalized() if abs(axis.z) < 0.99 else V((1, 0, 0))
    v = axis.cross(u)
    rim = [radius * rng.uniform(0.95, 1.03) for _ in range(6)]

    def ring(t, k):
        return [base + axis * t + (u * math.cos(turn + i * math.tau / 6) + v * math.sin(turn + i * math.tau / 6)) * rim[i] * k
                for i in range(6)]

    b = min(bevel, length * 0.3)
    pts = ring(0.0, 1.0 if foot else 0.8) + ring(b, 1.0) + ring(length - b, 1.0) + ring(length, 0.78)
    return go.hull(bm, pts)


def basalt(seed):
    """A bundle of six-sided columns, tallest in the middle; quarried down to a hexagon pavement."""
    rng = random.Random(seed)
    spin = rng.uniform(0, math.tau)
    cs, sn = math.cos(spin), math.sin(spin)
    R = 0.15
    back = rng.uniform(0, math.tau)
    cells = []
    for q in range(-2, 3):
        for r in range(-2, 3):
            ring_ = max(abs(q), abs(r), abs(q + r))
            if ring_ > 2 or (ring_ == 2 and rng.random() < 0.22):
                continue
            x, y = math.sqrt(3) * R * (q + r / 2), 1.5 * R * r
            lean = (x * math.cos(back) + y * math.sin(back)) / 0.6  # taller towards the back
            h = (1.26, 0.98, 0.68)[ring_] + lean * 0.16 + rng.uniform(-0.1, 0.1)
            cells.append({"p": (x * cs - y * sn, x * sn + y * cs), "ring": ring_, "h": max(0.3, h),
                          "joint": rng.uniform(0.38, 0.55) if rng.random() < 0.7 else 0.0,
                          "low": rng.uniform(0.3, 0.5), "flat": rng.uniform(0.035, 0.07) + (rng.uniform(0.04, 0.1) if ring_ == 2 and rng.random() < 0.45 else 0.0)})
    turn = spin + math.pi / 6
    logs = [(rng.uniform(0, math.tau), rng.uniform(0.8, 0.9), rng.uniform(0, math.tau), rng.uniform(0.17, 0.24)) for _ in range(4)]
    chips = [(rng.uniform(0, math.tau), rng.uniform(0.66, 0.95), rng.uniform(0.025, 0.05)) for _ in range(14)]

    out = []
    for stage in range(3):
        bm = bmesh.new()
        r2 = random.Random(seed * 7 + stage)
        for cell in cells:
            h = (cell["h"], min(cell["h"], cell["low"]), cell["flat"])[stage]
            base = V((cell["p"][0], cell["p"][1], 0.0))
            tint = r2.uniform(0.92, 1.06)
            parts = []
            joint = cell["joint"] * cell["h"] if stage == 0 and cell["joint"] and cell["h"] > 0.5 else 0.0
            if joint:
                parts.append(hex_prism(bm, r2, base, V((0, 0, 1)), R * 0.985, joint, turn, 0.02, True))
                parts.append(hex_prism(bm, r2, base + V((0, 0, joint)), V((0, 0, 1)), R * 0.985, h - joint, turn, 0.028))
            else:
                parts.append(hex_prism(bm, r2, base, V((0, 0, 1)), R * 0.985, h, turn, 0.028 if stage < 2 else 0.012, True))
            for faces in parts:
                for f in faces:
                    fresh = stage > 0 and f.normal.z > 0.3
                    gt.paint(bm, f, shade(BA_FRESH if fresh else BA_ROCK, f.normal, 0.05, r2, 0.6) * tint)
                    if fresh and f.normal.z > 0.9 and r2.random() < 0.45:
                        crack(bm, r2, f, BA_CRACK, 0.007)
        for a, d, yaw, length in logs[:(2, 3, 4)[stage]]:  # broken pieces of column lying on their side
            axis = V((math.cos(yaw), math.sin(yaw), 0.0))
            base = gt.polar(a, d, R * 0.8) - axis * length * 0.5
            for f in hex_prism(bm, r2, base, axis, R * 0.85, length, r2.uniform(0, 1), 0.03):
                gt.paint(bm, f, shade(BA_ROCK, f.normal, 0.05, r2, 0.6))
        for a, d, size in chips[:(3, 9, 14)[stage]]:
            for f in shard(bm, r2, gt.polar(a, d, size * 0.45), size):
                gt.paint(bm, f, shade(BA_FRESH if r2.random() < 0.4 else BA_ROCK, f.normal, 0.06, r2, 0.6))
        out.append(bm)
    return out


# --- T5 marble -------------------------------------------------------------------------
MA_ROCK = (V((0.50, 0.53, 0.60)), V((0.74, 0.76, 0.80)), V((0.86, 0.87, 0.90)))
MA_BASE = (V((0.30, 0.31, 0.33)), V((0.48, 0.49, 0.51)), V((0.60, 0.61, 0.63)))
MA_VEIN = V((0.65, 0.68, 0.74))
MA_GOLD = V((0.86, 0.70, 0.32))


def monolith(bm, rng, base, w, d, h, yaw, lean=0.0, slant=0.0):
    """A cut slab standing on base: half width w, half depth d, leaning across its width, slanted bevelled top."""
    c, s_ = math.cos(yaw), math.sin(yaw)
    b = min(0.05, h * 0.15)
    pts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            top = h + slant * sx * w + rng.uniform(-0.02, 0.02)
            for x, y, z in ((sx * w * 1.04, sy * d * 1.04, 0.0), (sx * w, sy * d, top - b),
                            (sx * w * rng.uniform(0.78, 0.9), sy * d * rng.uniform(0.7, 0.85), top)):
                x += lean * z
                pts.append(base + V((x * c - y * s_, x * s_ + y * c, z)))
    return go.hull(bm, pts)


def vein_path(bm, rng, a, b, n, width, color, wander=0.1, steps=6, shift=0.0, span=(0.0, 1.0), mat=0):
    """A wandering vein from a to b on a surface with normal n: a ribbon thickest in the middle, fading to
    nothing at both ends. shift moves it sideways (a second vein running along the first); returns its points."""
    along = b - a
    side = n.cross(along).normalized()
    length = along.length
    p1, p2 = rng.uniform(0, math.tau), rng.uniform(0, math.tau)
    k1, k2 = rng.uniform(0.6, 1.0), rng.uniform(0.3, 0.6)
    pts, prev = [], None
    for i in range(steps + 1):
        t = span[0] + (span[1] - span[0]) * i / steps
        env = math.sin(math.pi * t)  # no wander at the face's edges
        off = (math.sin(t * 5.0 + p1) * k1 + math.sin(t * 11.0 + p2) * k2) * wander * length * env + shift
        c = a + along * t + side * off + n * 0.004
        w = width * (0.15 + 0.85 * math.sin(math.pi * i / steps)) * rng.uniform(0.8, 1.15)
        cur = (c - side * w, c + side * w)
        if prev:
            f = bm.faces.new([bm.verts.new(q) for q in (prev[0], prev[1], cur[1], cur[0])])
            f.normal_update()
            if f.normal.dot(n) < 0.0:
                f.normal_flip()
            f.material_index = mat
            gt.paint(bm, f, color)
        prev = cur
        pts.append(c)
    return pts


def edge_point(rng, face, index):
    e = face.edges[index % len(face.edges)]
    return e.verts[0].co.lerp(e.verts[1].co, rng.uniform(0.2, 0.8))


def veins(bm, rng, faces, grey, gold, least=0.05):
    """Marble veining: on each big face a soft grey vein with a branch, and a fine gold thread beside it."""
    for f in list(faces):
        area = f.calc_area()
        if area < least or f.normal.z < -0.3:
            continue
        n, o = f.normal.copy(), f.calc_center_median()
        count = len(f.edges)
        i = rng.randrange(count)
        a, b = edge_point(rng, f, i), edge_point(rng, f, i + count // 2)
        a, b = o + (a - o) * 0.94, o + (b - o) * 0.94
        size = math.sqrt(area)
        w = min(0.02, size * 0.045)
        pts = vein_path(bm, rng, a, b, n, w, grey, 0.07)
        if area > 0.08:  # a branch leaving the main vein towards another edge
            start = pts[rng.choice((2, 3, 4))]
            end = edge_point(rng, f, i + rng.choice((1, count - 1)))
            vein_path(bm, rng, start, start.lerp(o + (end - o) * 0.9, 0.85), n, w * 0.7, grey, 0.08, 4)
        if rng.random() < 0.75:
            lo = rng.uniform(0.05, 0.3)
            vein_path(bm, rng, a, b, n, w * 0.42, gold, 0.07, 5, shift=rng.choice((-1, 1)) * w * 1.6, span=(lo, lo + rng.uniform(0.45, 0.65)))


def marble(seed):
    """White slabs leaning together on a grey rock base, veined grey and gold; quarried down to a white floor."""
    rng = random.Random(seed)
    spin = rng.uniform(0, math.tau)
    top = 0.1
    slabs = [  # (angle, distance, half width, half depth, height, yaw offset, lean, slant, kept when half)
        (0.0, 0.0, rng.uniform(0.29, 0.33), 0.17, rng.uniform(1.05, 1.2), 0.0, rng.uniform(0.16, 0.26), rng.uniform(0.5, 0.8), 0.42),
        (2.6, 0.26, 0.2, 0.15, rng.uniform(0.75, 0.9), rng.uniform(-0.3, 0.3), rng.uniform(0.08, 0.18), rng.uniform(0.3, 0.6), 0.0),
    ]
    n = 5
    for i in range(n):
        a = 0.5 + i * math.tau / n + rng.uniform(-0.25, 0.25)
        slabs.append((a, rng.uniform(0.29, 0.35), rng.uniform(0.17, 0.21), rng.uniform(0.15, 0.18), rng.uniform(0.4, 0.72),
                      rng.uniform(-0.5, 0.5), rng.uniform(-0.08, 0.1), rng.uniform(-0.5, 0.5),
                      rng.uniform(0.28, 0.42) if i % 2 == 0 else 0.0))
    rubble = [(rng.uniform(0, math.tau), rng.uniform(0.84, 0.95), rng.uniform(0.05, 0.085), rng.uniform(0, math.tau)) for _ in range(8)]
    lying = (rng.uniform(0, math.tau), rng.uniform(0.2, 0.3), rng.uniform(0, math.tau))

    out = []
    for stage in range(3):
        bm = bmesh.new()
        r2 = random.Random(seed * 7 + stage)
        faces, _ = disc(bm, random.Random(seed * 7 + 9), (0.0, 0.0), 0.0, 0.68, top + 0.04, 9)
        for f in faces:
            gt.paint(bm, f, shade(MA_BASE, f.normal, 0.08, r2, 0.6))
        r4 = random.Random(seed * 7 + 6)  # ragged rocks around the rim, no two alike
        for k in range(9):
            a = k * math.tau / 9 + r4.uniform(-0.2, 0.2)
            size = r4.uniform(0.14, 0.2)
            tint = r4.uniform(0.9, 1.07)
            for f in boulder(bm, r4, gt.polar(a, r4.uniform(0.56, 0.66), 0.0), (size, size * r4.uniform(0.6, 0.85), size * r4.uniform(0.85, 1.3)),
                             a + math.pi / 2 + r4.uniform(-0.5, 0.5)):
                gt.paint(bm, f, shade(MA_BASE, f.normal, 0.09, r4, 0.55) * tint)
        if stage == 2:  # the white floor left in the base
            faces, _ = disc(bm, random.Random(seed * 7 + 8), (0.0, 0.0), top - 0.02, 0.58, 0.1, 10)
            for f in faces:
                gt.paint(bm, f, shade(MA_ROCK, f.normal, 0.04, r2, 0.6))
            up = V((0, 0, 1))
            run = r2.uniform(0, math.tau)
            for k, off in enumerate((-0.24, 0.0, 0.25)):  # veins across the floor, side by side, each with a gold thread
                d = run + r2.uniform(-0.25, 0.25)
                mid = gt.polar(run + math.pi / 2, off + r2.uniform(-0.04, 0.04), top + 0.08)
                reach = 0.42 if k == 1 else 0.3
                p0, p1 = mid - gt.polar(d, reach, 0.0), mid + gt.polar(d, reach, 0.0)
                pts = vein_path(bm, r2, p0, p1, up, 0.02, MA_VEIN, 0.06, 8)
                if k != 1:  # a short branch towards the outside
                    tip = pts[3] + gt.polar(run + math.pi / 2, math.copysign(0.13, off), 0.0) + gt.polar(d, 0.1, 0.0)
                    vein_path(bm, r2, pts[3], tip, up, 0.012, MA_VEIN, 0.08, 4)
                lo = r2.uniform(0.1, 0.35)
                vein_path(bm, r2, p0, p1, up, 0.008, MA_GOLD, 0.06, 6, shift=r2.choice((-1, 1)) * 0.04, span=(lo, lo + 0.5))
        else:
            for a, dist, w, d, h, yaw, lean, slant, kept in slabs:
                if stage == 1:
                    if not kept:
                        continue
                    h, lean, slant = kept, lean * 0.2, 0.0  # cut square and low
                base = gt.polar(spin + a, dist, top - 0.02)
                faces = monolith(bm, r2, base, w, d, h, spin + a + math.pi / 2 + yaw, lean, slant)
                tint = r2.uniform(0.96, 1.03)
                for f in faces:
                    gt.paint(bm, f, shade(MA_ROCK, f.normal, 0.04, r2, 0.5) * tint)
                veins(bm, r2, faces, MA_VEIN, MA_GOLD)
            if stage == 1:  # a cut block lying across the middle
                a, dist, yaw = lying
                faces = monolith(bm, r2, gt.polar(spin + a, dist, top - 0.02), 0.26, 0.11, 0.2, yaw)
                for f in faces:
                    gt.paint(bm, f, shade(MA_ROCK, f.normal, 0.04, r2, 0.5))
                veins(bm, r2, faces, MA_VEIN, MA_GOLD)
        for a, d, size, yaw in rubble[:(3, 5, 8)[stage]]:
            size *= (1.0, 1.25, 1.1)[stage]
            faces = cham(bm, r2, gt.polar(a, d, size * 0.85), (size, size * 0.9, size * 0.85), yaw, size * 0.22)
            for f in faces:
                gt.paint(bm, f, shade(MA_ROCK, f.normal, 0.04, r2, 0.5))
            veins(bm, r2, faces, MA_VEIN, MA_GOLD, 0.03)
        out.append(bm)
    return out


# --- T6 obsidian -----------------------------------------------------------------------
OB_GLASS = (V((0.06, 0.06, 0.07)), V((0.15, 0.145, 0.175)), V((0.40, 0.38, 0.46)))
OB_BREAK = (V((0.14, 0.14, 0.16)), V((0.28, 0.27, 0.31)), V((0.42, 0.41, 0.46)))
OB_BASE = (V((0.20, 0.18, 0.18)), V((0.35, 0.32, 0.31)), V((0.46, 0.43, 0.41)))
OB_EMBER = V((1.0, 0.58, 0.16))


def boulder(bm, rng, centre, size, yaw):
    """An irregular many-faced rock sitting on the ground: a jittered lump with a flat cut on top and
    a second smaller lump grown into its side."""
    lx, ly, h = size
    c, s_ = math.cos(yaw), math.sin(yaw)
    faces = []
    for part in range(2):
        k = 1.0 if part == 0 else rng.uniform(0.5, 0.68)
        ox, oy = (0.0, 0.0) if part == 0 else (lx * rng.choice((-0.6, 0.6)), ly * rng.uniform(-0.5, 0.5))
        cap = h * k * rng.uniform(0.72, 0.9)
        rot = rng.uniform(0, math.tau)
        pts = []
        count = rng.choice((10, 11, 12))
        for i in range(count):
            z = 1.0 - (i + 0.5) / count * 1.25  # mostly the upper half, a little below the middle
            a = rot + i * 2.39996
            q = math.sqrt(max(0.0, 1.0 - z * z)) * rng.uniform(0.75, 1.15)
            x, y = ox + math.cos(a) * q * lx * k, oy + math.sin(a) * q * ly * k
            zz = min(cap, max(0.0, z * h * k * rng.uniform(0.85, 1.15)))
            pts.append(centre + V((x * c - y * s_, x * s_ + y * c, zz)))
        for i in range(5):  # a broad foot so it sits on the ground
            a = rot + i * math.tau / 5
            x, y = ox + math.cos(a) * lx * k * rng.uniform(0.8, 1.0), oy + math.sin(a) * ly * k * rng.uniform(0.8, 1.0)
            pts.append(centre + V((x * c - y * s_, x * s_ + y * c, -0.01)))
        faces += go.hull(bm, pts)
    return faces


def crystal(bm, rng, base, axis, r, length, tip=0.3, sides=6):
    """A faceted crystal from base along axis: a narrow foot, a belly, then (tip = share of the length) a
    shoulder and an off-centre chisel edge, so the point is made of many unequal facets. With tip 0 it is
    snapped off with a rough slanted end. Returns (faces, end faces)."""
    axis = axis.normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    turn = rng.uniform(0, math.tau)
    stretch = rng.uniform(1.0, 1.3)  # the cross-section is a little flattened
    rim = [r * rng.uniform(0.8, 1.12) for _ in range(sides)]

    def at(t, x, y):
        return base + axis * t + u * (x * math.cos(turn) - y * math.sin(turn)) + v * (x * math.sin(turn) + y * math.cos(turn))

    def ring(t, k, rough=0.0, off=(0.0, 0.0)):
        return [at(t + rng.uniform(-rough, rough), off[0] + math.cos(i * math.tau / sides) * rim[i] * k * stretch,
                   off[1] + math.sin(i * math.tau / sides) * rim[i] * k / stretch) for i in range(sides)]

    pts = ring(-0.03, 0.62) + ring(length * rng.uniform(0.25, 0.4), 1.0, length * 0.03)
    if tip > 0.0:
        off = (rng.uniform(-0.3, 0.3) * r, rng.uniform(-0.3, 0.3) * r)
        pts += ring(length * (1.0 - tip), 0.9, length * 0.04)
        pts += ring(length * (1.0 - tip * 0.42), 0.48, length * 0.03, off)  # the shoulder, pushed to one side
        ridge = r * rng.uniform(0.1, 0.3)  # the point is a short edge, not a needle
        pts += [at(length, off[0] * 1.3 - ridge, off[1] * 1.3), at(length * rng.uniform(0.95, 0.99), off[0] * 1.3 + ridge, off[1] * 1.3)]
        return go.hull(bm, pts), []
    slant = u * rng.uniform(-1, 1) + v * rng.uniform(-1, 1)
    end = []
    for q in ring(length, 0.9, r * 0.12):
        end.append(q + axis * (q - base).dot(slant) * 0.5)
    faces = go.hull(bm, pts + end)
    top = base + axis * length
    return faces, [f for f in faces if f.normal.dot(axis) > 0.5 and (f.calc_center_median() - top).dot(axis) > -r * 0.5]


def obsidian(seed):
    """A fan of black glass crystals on a rock plinth split by glowing ember cracks."""
    rng = random.Random(seed)
    spin = rng.uniform(0, math.tau)
    top = 0.14
    # (angle, distance, lean from vertical, radius, length, stump when half, stump when empty)
    spikes = [(0.0, 0.0, rng.uniform(0.0, 0.08), rng.uniform(0.19, 0.215), rng.uniform(1.15, 1.3), rng.uniform(0.25, 0.4), 0.0)]
    n = rng.choice((7, 8))
    for i in range(n):
        a = i * math.tau / n + rng.uniform(-0.2, 0.2)
        spikes.append((a, rng.uniform(0.22, 0.29), rng.uniform(0.38, 0.72), rng.uniform(0.105, 0.135), rng.uniform(0.6, 0.95),
                       rng.uniform(0.18, 0.42) if rng.random() < 0.7 else 0.0, rng.uniform(0.1, 0.17) if rng.random() < 0.55 else 0.0))
    for i in range(3):  # tall companions hugging the middle one
        a = i * math.tau / 3 + rng.uniform(-0.4, 0.4)
        spikes.append((a, rng.uniform(0.13, 0.17), rng.uniform(0.14, 0.3), rng.uniform(0.1, 0.13), rng.uniform(0.7, 0.95),
                       rng.uniform(0.2, 0.36) if i else 0.0, 0.0))
    for a, dist, lean, r, length, half, low in list(spikes[1:n + 1]):  # young crystals budding beside the big ones
        if rng.random() < 0.7:
            spikes.append((a + rng.choice((-1, 1)) * rng.uniform(0.25, 0.4), dist + rng.uniform(0.04, 0.1), lean + rng.uniform(0.1, 0.3),
                           r * 0.55, length * rng.uniform(0.38, 0.55), 0.0, 0.0))
    for i in range(4):  # small ones low in front
        a = rng.uniform(0, math.tau)
        spikes.append((a, rng.uniform(0.34, 0.42), rng.uniform(0.5, 0.8), rng.uniform(0.06, 0.08), rng.uniform(0.25, 0.4),
                       rng.uniform(0.1, 0.2) if rng.random() < 0.5 else 0.0, rng.uniform(0.07, 0.12) if rng.random() < 0.4 else 0.0))
    cracks = [(i * math.tau / 7 + rng.uniform(-0.25, 0.25), rng.uniform(0.44, 0.5)) for i in range(7)]
    fallen = [(rng.uniform(0, math.tau), rng.uniform(0.78, 0.92), rng.uniform(0, math.tau), rng.uniform(0.07, 0.1), rng.uniform(0.2, 0.3))
              for _ in range(5)]
    chips = [(rng.uniform(0, math.tau), rng.uniform(0.75, 1.0), rng.uniform(0.025, 0.045)) for _ in range(12)]

    out = []
    for stage in range(3):
        bm = bmesh.new()
        r2 = random.Random(seed * 7 + stage)
        faces, _ = disc(bm, random.Random(seed * 7 + 9), (0.0, 0.0), 0.0, 0.68, top, 9)
        for f in faces:
            gt.paint(bm, f, shade(OB_BASE, f.normal, 0.08, r2, 0.6))
        r4 = random.Random(seed * 7 + 6)
        for k in range(9):  # ragged rocks around the rim, no two alike
            a = k * math.tau / 9 + r4.uniform(-0.2, 0.2)
            size = r4.uniform(0.14, 0.21)
            tint = r4.uniform(0.88, 1.08)
            for f in boulder(bm, r4, gt.polar(a, r4.uniform(0.56, 0.66), 0.0), (size, size * r4.uniform(0.6, 0.85), size * r4.uniform(1.0, 1.5)),
                             a + math.pi / 2 + r4.uniform(-0.5, 0.5)):
                gt.paint(bm, f, shade(OB_BASE, f.normal, 0.1, r4, 0.55) * tint)
        # ember cracks: from the heart out to the rim, joined by a ring; the heart shows once the crystals go
        up = V((0, 0, 1))
        r5 = random.Random(seed * 7 + 4)
        zz = top + 0.002
        inner = (0.2, 0.07, 0.03)[stage]
        ends = []
        for a, reach in cracks:
            p0, p1 = gt.polar(spin + a, inner, zz), gt.polar(spin + a + r5.uniform(-0.15, 0.15), reach, zz)
            vein_path(bm, r5, p0, p1, up, 0.02, OB_EMBER, 0.09, 6, mat=1)
            ends.append(gt.polar(spin + a, r5.uniform(0.24, 0.32), zz))
        if stage > 0:
            for p0, p1 in zip(ends, ends[1:] + ends[:1]):
                if r5.random() < 0.75:
                    vein_path(bm, r5, p0, p1, up, 0.014, OB_EMBER, 0.12, 4, mat=1)
        for a, dist, lean, r, length, half, low in spikes:
            keep = (length, half, low)[stage]
            if keep <= 0.0:
                continue
            out_dir = gt.polar(spin + a, 1.0, 0.0)
            axis = V((0, 0, 1)) * math.cos(lean) + out_dir * math.sin(lean)
            base = gt.polar(spin + a, dist, top - 0.02)
            if stage and r > 0.14:
                r *= 0.85
            faces, end = crystal(bm, r2, base, axis, r, keep, 0.0 if stage else r2.uniform(0.26, 0.38), r2.choice((5, 6, 6, 7)))
            for f in faces:
                gt.paint(bm, f, shade(OB_BREAK if f in end else OB_GLASS, f.normal, 0.22, r2, 0.35))
        for a, d, yaw, r, length in fallen[:(1, 3, 5)[stage]]:  # snapped pieces lying around
            axis = V((math.cos(yaw), math.sin(yaw), 0.12))
            faces, end = crystal(bm, r2, gt.polar(a, d, r * 0.8) - axis * length * 0.5, axis, r, length, 0.4)
            for f in faces:
                gt.paint(bm, f, shade(OB_GLASS, f.normal, 0.22, r2, 0.35))
        for a, d, size in chips[:(4, 8, 12)[stage]]:
            for f in shard(bm, r2, gt.polar(a, d, size * 0.45), size):
                gt.paint(bm, f, shade(OB_GLASS, f.normal, 0.2, r2, 0.35))
        out.append(bm)
    return out


SPECIES = (
    ("Limestone", limestone, 3, 401),
    ("Sandstone", sandstone, 3, 411),
    ("Granite", granite, 3, 421),
    ("Basalt", basalt, 3, 431),
    ("Marble", marble, 3, 441),
    ("Obsidian", obsidian, 3, 451),
)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Stone")
    glow = bpy.data.materials.new("Glow")  # faces with material index 1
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
