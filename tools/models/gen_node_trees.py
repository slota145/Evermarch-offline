"""Tree species of the wood tiers (T1 birch ... T6): the standing tree and the stump left after felling.

blender -b -P tools/models/gen_node_trees.py -- game/assets/nature/trees [species]

Writes <Species>_1..3.glb and <Species>_Stump_1..3.glb; stump k has the same roots and trunk base
as tree k, so the swap on felling stays in place (visuals.json decor_models "stumps", same index;
node_models picks the kind per node id, e.g. tree_t1 -> birch). Same recipe and helpers as
the decor oak (gen_trees.py, D-260): faceted limbs, crown of dark clumps covered in flat leaves,
sRGB vertex colours in "Col", no UVs or textures. Z up, trunk base at the origin on z = 0.
References: concept-art/referencje/ref_drzewo_t<N>_*.jpg. Preview: tools/models/preview_glb.py.
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_trees as gt  # noqa: E402  (shared helpers: limb, clump, leaves, bezier, polar, paint)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "game/assets/nature/trees"
ONLY = ARGS[1] if len(ARGS) > 1 else ""

V = Vector
STUMP_H = 0.5 # height of the cut


# --- T1 birch (ref_drzewo_t1_brzoza.jpg) -------------------------------------------------------
# Deeper than the picked colours: light greens from the picture look pale in the game.
BIRCH_LEAF = {"light": V((0.66, 0.76, 0.30)), "mid": V((0.46, 0.60, 0.24)), "dark": V((0.24, 0.37, 0.15))}
BIRCH_BARK = {"light": V((0.90, 0.89, 0.85)), "mid": V((0.78, 0.76, 0.72)), "dark": V((0.56, 0.54, 0.51))}
BIRCH_BASE = {"light": V((0.45, 0.44, 0.42)), "mid": V((0.34, 0.33, 0.32)), "dark": V((0.22, 0.21, 0.21))}
BIRCH_MARK = V((0.15, 0.14, 0.13))
BIRCH_CUT = (V((0.90, 0.82, 0.68)), V((0.80, 0.69, 0.53))) # sapwood, heartwood


def trunk_at(pts, radii, z):
    """Point and radius where the trunk polyline crosses height z."""
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        if a.z <= z <= b.z:
            t = (z - a.z) / max(b.z - a.z, 1e-6)
            return a.lerp(b, t), radii[i] + (radii[i + 1] - radii[i]) * t
    return pts[-1], radii[-1]


def marks(bm, rng, pts, radii, z0, z1, count, color, height=0.08):
    """Birch marks: thin dark dashes standing just off the bark (2 triangles each)."""
    for _ in range(count):
        z = rng.uniform(z0, z1)
        c, r = trunk_at(pts, radii, z)
        a = rng.uniform(0.0, math.tau)
        span = rng.uniform(0.7, 1.5) # radians around the trunk
        h = height * rng.uniform(0.8, 1.3)
        ring = []
        for k in range(3):
            aa = a + span * (k / 2.0 - 0.5)
            d = gt.polar(aa, r * 1.06 + 0.012, 0.0)
            ring.append((c + d + V((0.0, 0.0, -h * 0.5)), c + d + V((0.0, 0.0, h * 0.5 * rng.uniform(0.6, 1.0)))))
        for k in range(2):
            (a0, a1), (b0, b1) = ring[k], ring[k + 1]
            f1 = bm.faces.new((bm.verts.new(a0), bm.verts.new(b0), bm.verts.new(b1)))
            f2 = bm.faces.new((bm.verts.new(a0), bm.verts.new(b1), bm.verts.new(a1)))
            gt.paint(bm, f1, color)
            gt.paint(bm, f2, color * 1.15)


def round_leaves(bm, rng, centre, radius, count, flat, pal):
    """Leaves lying close on a round clump (birch): small scallops instead of the oak's shingle skirt."""
    for _ in range(count):
        d = V((rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0), rng.gauss(0.25, 0.9))).normalized()
        squash = flat if d.z > 0.0 else flat * 0.75
        p = centre + V((d.x * radius, d.y * radius, d.z * radius * squash)) * rng.uniform(0.98, 1.05)
        n = V((d.x, d.y, d.z / squash)).normalized()
        g = V((rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0), rng.gauss(-0.6, 0.5)))
        g = (g - n * g.dot(n)).normalized() # along the surface, mostly downwards
        side = n.cross(g)
        size = radius * rng.uniform(0.3, 0.42)
        width = size * rng.uniform(0.6, 0.8)
        base = bm.verts.new(p - g * size * 0.5 - n * 0.02)
        left = bm.verts.new(p - side * width * 0.5 + n * size * 0.08)
        tip = bm.verts.new(p + g * size * 0.55 + n * size * rng.uniform(0.06, 0.14))
        right = bm.verts.new(p + side * width * 0.5 + n * size * 0.08)
        k = 0.45 * n.dot(gt.SUN) + 0.3 * n.z + 0.4 * (p.z - centre.z) / radius + 0.12 + rng.uniform(-0.3, 0.3)
        k = max(-1.0, min(1.0, k))
        c = pal["mid"].lerp(pal["light"], k) if k > 0.0 else pal["mid"].lerp(pal["dark"], -k)
        gt.paint(bm, bm.faces.new((base, left, tip)), c)
        gt.paint(bm, bm.faces.new((base, tip, right)), c * 0.93)


def cut_top(bm, rng, centre, radius, sides, colors):
    """Flat cut on a stump: light sapwood ring around a darker heart."""
    outer = [bm.verts.new(centre + gt.polar(math.tau * k / sides, radius * 1.02, 0.0)) for k in range(sides)]
    inner = [bm.verts.new(centre + gt.polar(math.tau * k / sides + 0.3, radius * 0.55, 0.01)) for k in range(sides)]
    mid = bm.verts.new(centre + V((0.0, 0.0, 0.015)))
    for k in range(sides):
        n = (k + 1) % sides
        for f in (bm.faces.new((outer[k], outer[n], inner[n])), bm.faces.new((outer[k], inner[n], inner[k]))):
            gt.paint(bm, f, colors[0] * rng.uniform(0.95, 1.03))
        gt.paint(bm, bm.faces.new((inner[k], inner[n], mid)), colors[1] * rng.uniform(0.95, 1.05))


def birch(seed):
    """Slender white birch, ~6 m: wavy trunk with black dashes, dark rough foot, 5-6 round clumps
    on short rising branches, alternating sides, the biggest on top."""
    lay = random.Random(seed) # layout only, so tree and stump agree
    height = lay.uniform(5.8, 6.3)
    lean = gt.polar(lay.uniform(0.0, math.tau), lay.uniform(0.15, 0.3), 0.0)
    side = V((-lean.y, lean.x, 0.0)).normalized() * lay.uniform(0.12, 0.2) # the S-wave
    top = lean + V((0.0, 0.0, height - 1.0))
    trunk = [V((0.0, 0.0, -0.05))]
    for t in [0.25 / top.z, STUMP_H / top.z] + [k / 8.0 for k in range(1, 9)]: # extra rings at the stump
        wave = math.sin(t * math.pi * 1.6) * (1.0 - t * 0.4)
        trunk.append(V((0.0, 0.0, 0.0)).lerp(top, t) + side * wave * min(1.0, t * 6.0))
    trunk_r = [0.27, 0.22, 0.2, 0.19, 0.17, 0.155, 0.14, 0.125, 0.11, 0.09, 0.07]
    flat = (V((1.0, 0.0, 0.0)), V((0.0, 1.0, 0.0)))
    roots = []
    n_roots = lay.choice((4, 5))
    start = lay.uniform(0.0, math.tau)
    for k in range(n_roots):
        a = start + math.tau * k / n_roots + lay.uniform(-0.3, 0.3)
        reach = lay.uniform(0.5, 0.7)
        end = gt.polar(a + lay.uniform(-0.25, 0.25), reach, 0.0)
        pts = gt.bezier(gt.polar(a, 0.12, 0.24), gt.polar(a, 0.32, 0.04), end + V((0.0, 0.0, 0.05)), 3)
        roots.append((pts + [end + gt.polar(a, 0.16, -0.04)], [0.15, 0.12, 0.09, 0.05, 0.0]))

    # Crown: the top clump on the leader, the rest on branches turning around the trunk.
    clumps = [(top + V((0.0, 0.0, 0.55)), lay.uniform(0.95, 1.05), None)]
    n = lay.choice((5, 6, 6))
    a = lay.uniform(0.0, math.tau)
    for k in range(n - 1):
        f = k / (n - 2) # 0 = highest side clump, 1 = lowest
        a += math.pi * lay.uniform(0.62, 0.85) # alternate sides, a slow spiral
        z = height * (0.73 - 0.27 * f) + lay.uniform(-0.15, 0.15)
        reach = lay.uniform(0.85, 1.05) + 0.35 * f
        r = lay.uniform(0.6, 0.72) + 0.05 * (1.0 - f)
        base_z = z - lay.uniform(0.7, 1.0)
        c, _ = trunk_at(trunk, trunk_r, base_z)
        centre = V((c.x, c.y, 0.0)) + gt.polar(a, reach, z)
        clumps.append((centre, r, c))

    def build_roots(bm):
        rr = random.Random(seed + 1000)
        for pts, radii in roots:
            gt.limb(bm, rr, pts, radii, 6, rough=0.1, pal=BIRCH_BASE)

    tree = bmesh.new()
    rng = random.Random(seed + 2000)
    gt.limb(tree, rng, trunk + [top + V((0.0, 0.0, 0.8))], trunk_r + [0.0], 7, twist=0.25, rough=0.08,
            squash=flat, pal=BIRCH_BARK, base=(0.45, BIRCH_BASE))
    build_roots(tree)
    marks(tree, rng, trunk, trunk_r, 0.6, height - 1.2, 30, BIRCH_MARK, height=0.1)
    for centre, r, at in clumps[1:]:
        tip = centre + (at - centre).normalized() * r * 0.3
        mid = at.lerp(tip, 0.5) + V((0.0, 0.0, 0.25))
        gt.limb(tree, rng, gt.bezier(at, mid, tip, 3) + [centre], [0.085, 0.07, 0.055, 0.045, 0.0], 5,
                rough=0.06, pal=BIRCH_BARK)
    for centre, r, _ in clumps:
        gt.clump(tree, rng, centre, r * 0.9, flat=0.9, pal=BIRCH_LEAF)
        round_leaves(tree, rng, centre, r * 0.93, int(95 * r), 0.9, BIRCH_LEAF)

    stump = bmesh.new()
    rng = random.Random(seed + 3000)
    c, r = trunk_at(trunk, trunk_r, STUMP_H)
    pts = [p for p in trunk if p.z < STUMP_H - 0.02] + [c]
    radii = trunk_r[:len(pts) - 1] + [r]
    gt.limb(stump, rng, pts + [c + V((0.0, 0.0, 0.001))], radii + [r], 7, twist=0.25, rough=0.08,
            squash=flat, pal=BIRCH_BARK, base=(0.2, BIRCH_BASE))
    build_roots(stump)
    marks(stump, rng, trunk, trunk_r, 0.3, STUMP_H - 0.1, 2, BIRCH_MARK, height=0.06)
    cut_top(stump, rng, c, r, 7, BIRCH_CUT)
    return tree, stump


# --- T2 pine (ref_drzewo_t2_sosna.jpg) --------------------------------------------------------
PINE_NEEDLE = {"light": V((0.48, 0.61, 0.34)), "mid": V((0.29, 0.42, 0.25)), "dark": V((0.15, 0.25, 0.16))}
PINE_BARK = {"light": V((0.70, 0.42, 0.25)), "mid": V((0.52, 0.30, 0.19)), "dark": V((0.34, 0.20, 0.14))}
PINE_BASE = {"light": V((0.44, 0.36, 0.30)), "mid": V((0.33, 0.27, 0.23)), "dark": V((0.22, 0.19, 0.17))}
PINE_CONE = V((0.42, 0.28, 0.18))
PINE_CUT = (V((0.90, 0.80, 0.63)), V((0.66, 0.45, 0.27))) # sapwood, resin heart


def _face(bm, verts, outward, color):
    """A triangle turned to face `outward`, painted."""
    f = bm.faces.new(verts)
    f.normal_update()
    if f.normal.dot(outward) < 0.0:
        f.normal_flip()
    gt.paint(bm, f, color)
    return f


def skirt(bm, rng, axis, top, radius, height, teeth, pal, shade=1.0):
    """One tier of a conifer: a drooping faceted skirt with a saw-tooth hem and a dark underside."""
    spin = rng.uniform(0.0, math.tau)
    step = math.tau / teeth
    apex = bm.verts.new(axis + V((0.0, 0.0, top)))
    mids, tips, notches = [], [], []
    for k in range(teeth):
        a = spin + step * k + rng.uniform(-0.12, 0.12)
        mids.append(bm.verts.new(axis + gt.polar(a, radius * rng.uniform(0.5, 0.56), top - height * rng.uniform(0.4, 0.46))))
        tips.append(bm.verts.new(axis + gt.polar(a, radius * rng.uniform(0.97, 1.05), top - height * rng.uniform(0.97, 1.04))))
        notches.append(bm.verts.new(axis + gt.polar(a + step * 0.5, radius * rng.uniform(0.84, 0.88), top - height * rng.uniform(0.84, 0.88))))
    under = bm.verts.new(axis + V((0.0, 0.0, top - height * 0.62)))

    def col(p, n, lift):
        k = 0.45 * n.dot(gt.SUN) + 0.35 * n.z + lift + rng.uniform(-0.15, 0.15)
        k = max(-1.0, min(1.0, k))
        c = pal["mid"].lerp(pal["light"], k) if k > 0.0 else pal["mid"].lerp(pal["dark"], -k)
        return c * shade

    for k in range(teeth):
        n = (k + 1) % teeth
        m0, m1, t0, t1, nt = mids[k], mids[n], tips[k], tips[n], notches[k]
        for vs, lift in (((apex, m0, m1), -0.85), ((m0, t0, nt), 0.25), ((m0, nt, m1), 0.15), ((m1, nt, t1), 0.25)):
            c = sum((v.co for v in vs), V()) / 3.0
            out = (c - axis - V((0.0, 0.0, top - height))).normalized()
            f = _face(bm, vs, out, V())
            gt.paint(bm, f, col(c, f.normal, lift))
        for vs in ((t0, nt, under), (nt, t1, under)):
            _face(bm, vs, V((0.0, 0.0, -1.0)), pal["dark"] * rng.uniform(0.85, 1.05) * shade)


def pine_cone(bm, rng, at):
    made = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    for v in made["verts"]:
        v.co = at + V((v.co.x * 0.07, v.co.y * 0.07, v.co.z * 0.11 - 0.08))
    for f in {f for v in made["verts"] for f in v.link_faces}:
        f.normal_update()
        gt.paint(bm, f, PINE_CONE * (0.75 + 0.35 * max(0.0, f.normal.dot(gt.SUN))))


def pine(seed):
    """Sturdy orange-brown pine, ~7.5 m: bare trunk with a dark foot, crown of 7 stacked saw-tooth skirts
    narrowing to a spike, a few cones on the hems."""
    lay = random.Random(seed)
    height = lay.uniform(7.3, 7.8)
    lean = gt.polar(lay.uniform(0.0, math.tau), lay.uniform(0.05, 0.15), 0.0)
    crown_base = height * lay.uniform(0.26, 0.3)
    zs = [-0.05, 0.25, STUMP_H, 1.2, crown_base, height * 0.55, height * 0.8, height - 0.4]
    trunk = [lean * (z / height) + V((0.0, 0.0, z)) for z in zs]
    trunk_r = [0.46, 0.38, 0.35, 0.32, 0.28, 0.19, 0.11, 0.05]
    flat = (V((1.0, 0.0, 0.0)), V((0.0, 1.0, 0.0)))
    roots = []
    n_roots = lay.choice((4, 5))
    start = lay.uniform(0.0, math.tau)
    for k in range(n_roots):
        a = start + math.tau * k / n_roots + lay.uniform(-0.3, 0.3)
        reach = lay.uniform(0.75, 0.95)
        end = gt.polar(a + lay.uniform(-0.25, 0.25), reach, 0.0)
        pts = gt.bezier(gt.polar(a, 0.16, 0.3), gt.polar(a, 0.46, 0.05), end + V((0.0, 0.0, 0.06)), 3)
        roots.append((pts + [end + gt.polar(a, 0.18, -0.04)], [0.22, 0.17, 0.12, 0.07, 0.0]))

    def build_roots(bm):
        rr = random.Random(seed + 1000)
        for pts, radii in roots:
            gt.limb(bm, rr, pts, radii, 6, rough=0.1, pal=PINE_BASE)

    tree = bmesh.new()
    rng = random.Random(seed + 2000)
    gt.limb(tree, rng, trunk + [lean + V((0.0, 0.0, height - 0.2))], trunk_r + [0.0], 7, twist=0.2, rough=0.1,
            squash=flat, pal=PINE_BARK, base=(0.5, PINE_BASE))
    build_roots(tree)
    # Branch stubs under the lowest tier (the bare-trunk view shows them).
    for k in range(4):
        a = rng.uniform(0.0, math.tau)
        z = crown_base + rng.uniform(-0.1, 0.35)
        c, r = trunk_at(trunk, trunk_r, z)
        tip = c + gt.polar(a, rng.uniform(0.7, 0.95), rng.uniform(-0.05, 0.2))
        gt.limb(tree, rng, [c, c.lerp(tip, 0.5), tip], [0.08, 0.05, 0.0], 4, rough=0.05, pal=PINE_BARK)
    tiers = 7
    hems = []
    for k in range(tiers):
        f = k / (tiers - 1) # 0 = lowest
        top = crown_base + 0.75 + (height - 0.9 - crown_base - 0.75) * (k + 1) / tiers
        radius = 1.85 * (1.0 - 0.8 * f) + 0.2 * f ** 3 + rng.uniform(-0.06, 0.06) # the top tier a little wider
        h = 1.0 + 0.3 * (1.0 - f)
        c, _ = trunk_at(trunk, trunk_r, top)
        axis = V((c.x, c.y, 0.0))
        shade = 0.92 + 0.12 * f # the top catches more light
        skirt(tree, rng, axis, top, radius, h, 14 if f < 0.5 else 10, PINE_NEEDLE, shade)
        hems.append((axis, top - h * 0.8, radius * 0.85))
    c, _ = trunk_at(trunk, trunk_r, height - 0.6)
    skirt(tree, rng, V((c.x, c.y, 0.0)), height, 0.3, 1.15, 6, PINE_NEEDLE, 1.08) # the spike: narrower than the tier below
    for axis, z, r in rng.sample(hems[:-2], 4):
        a = rng.uniform(0.0, math.tau)
        pine_cone(tree, rng, axis + gt.polar(a, r, z))

    stump = bmesh.new()
    rng = random.Random(seed + 3000)
    c, r = trunk_at(trunk, trunk_r, STUMP_H)
    pts = [p for p in trunk if p.z < STUMP_H - 0.02] + [c]
    radii = trunk_r[:len(pts) - 1] + [r]
    gt.limb(stump, rng, pts + [c + V((0.0, 0.0, 0.001))], radii + [r], 7, twist=0.2, rough=0.1,
            squash=flat, pal=PINE_BARK, base=(0.22, PINE_BASE))
    build_roots(stump)
    cut_top(stump, rng, c, r, 7, PINE_CUT)
    return tree, stump


# --- T4 yew (ref_drzewo_t4_cis.jpg) -----------------------------------------------------------
YEW_LEAF = {"light": V((0.50, 0.62, 0.38)), "mid": V((0.31, 0.43, 0.28)), "dark": V((0.14, 0.22, 0.16))}
YEW_BARK = {"light": V((0.64, 0.40, 0.33)), "mid": V((0.46, 0.27, 0.23)), "dark": V((0.29, 0.17, 0.16))}
YEW_BERRY = V((0.66, 0.10, 0.09))
YEW_CUT = (V((0.80, 0.68, 0.50)), V((0.62, 0.30, 0.18))) # pale sapwood, orange-red heart (darker: flat tops catch full sun)
YEW_STUMP_H = 0.7


def berries(bm, rng, at, count=3):
    """A cluster of small red berries: tetrahedra, 4 triangles each."""
    for _ in range(count):
        c = at + V((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(-0.06, 0.03)))
        r = rng.uniform(0.05, 0.065)
        pts = [bm.verts.new(c + V(d) * r) for d in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))]
        for tri in ((0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)):
            f = bm.faces.new([pts[i] for i in tri])
            f.normal_update()
            gt.paint(bm, f, YEW_BERRY * (0.75 + 0.35 * max(0.0, f.normal.dot(gt.SUN))))


def yew(seed):
    """Ancient yew, ~7.6 m and as wide: a short fluted trunk of 3 fused twisting stems that turn into
    sideways limbs, a dome of 8-9 flat dark cushions in three rows, red berries on the hems."""
    lay = random.Random(seed)
    height = lay.uniform(7.3, 7.8)
    fork = height * lay.uniform(0.4, 0.46)
    start = lay.uniform(0.0, math.tau)
    flat = (V((1.0, 0.0, 0.0)), V((0.0, 1.0, 0.0)))

    # Pads: (centre, radius) in three rows, the top one biggest.
    pads = [(V((lay.uniform(-0.2, 0.2), lay.uniform(-0.2, 0.2), height - 0.6)), lay.uniform(1.75, 1.95))]
    rows = ((height * 0.74, 4, 1.35, 1.3), (height * 0.55, 5, 2.5, 1.3))
    for row, (z, n, reach, r) in enumerate(rows):
        a0 = start + row * 0.6 + lay.uniform(-0.3, 0.3)
        for k in range(n):
            a = a0 + math.tau * k / n + lay.uniform(-0.3, 0.3)
            pads.append((gt.polar(a, reach * lay.uniform(0.9, 1.1), z + lay.uniform(-0.3, 0.3)), r * lay.uniform(0.9, 1.12)))
    a = start + lay.uniform(0.0, math.tau) # one low pad hanging below the forks
    pads.append((gt.polar(a, 2.7, height * 0.42), lay.uniform(1.0, 1.15)))

    # Three stems: base points around the axis, twisting up to the fork.
    stems = []
    for k in range(3):
        a = start + math.tau * k / 3
        pts, radii = [], []
        for i, z in enumerate((-0.05, 0.3, YEW_STUMP_H, 1.2, 2.0, fork)):
            t = z / fork
            off = 0.36 - 0.16 * t # stems lean together, then apart again at the fork
            pts.append(gt.polar(a + 0.9 * t, off + 0.25 * t * t, z))
            radii.append(0.5 - 0.18 * t + 0.12 * max(0.0, 1.0 - z / 0.6))
        stems.append((a, pts, radii))
    roots = []
    n_roots = lay.choice((5, 6))
    for k in range(n_roots):
        a = start + math.tau * k / n_roots + lay.uniform(-0.25, 0.25)
        reach = lay.uniform(1.35, 1.7)
        end = gt.polar(a + lay.uniform(-0.3, 0.3), reach, 0.0)
        pts = gt.bezier(gt.polar(a, 0.4, 0.32), gt.polar(a, 0.95, 0.06), end + V((0.0, 0.0, 0.07)), 3)
        roots.append((pts + [end + gt.polar(a, 0.25, -0.04)], [0.3, 0.24, 0.16, 0.09, 0.0]))

    def build_roots(bm):
        rr = random.Random(seed + 1000)
        for pts, radii in roots:
            gt.limb(bm, rr, pts, radii, 6, rough=0.14, pal=YEW_BARK)

    tree = bmesh.new()
    rng = random.Random(seed + 2000)
    build_roots(tree)
    # Each pad is fed by the stem whose top is nearest; the top pad by all of them.
    tops = [pts[-1] for _, pts, _ in stems]
    for (a, pts, radii) in stems:
        gt.limb(tree, rng, pts + [pts[-1] + V((0.0, 0.0, 0.3))], radii + [0.0], 6, twist=0.35, rough=0.1, squash=None,
                pal=YEW_BARK)
    for i, (centre, r) in enumerate(pads):
        if i == 0:
            src = tops[rng.randrange(3)]
            rad = 0.26
        else:
            src = min(tops, key=lambda t: (V((t.x, t.y, 0.0)) - V((centre.x, centre.y, 0.0))).length)
            rad = 0.22 if centre.z > fork else 0.17
        end = centre + V((0.0, 0.0, -r * 0.15))
        bend = src.lerp(end, 0.5) + V((0.0, 0.0, 0.5 if end.z > src.z else -0.2))
        gt.limb(tree, rng, gt.bezier(src + V((0.0, 0.0, -0.3)), bend, end, 3) + [end + V((0.0, 0.0, 0.2))],
                [rad, rad * 0.8, rad * 0.6, rad * 0.4, 0.0], 5, twist=0.3, rough=0.08, pal=YEW_BARK)
    for i, (centre, r) in enumerate(pads):
        gt.clump(tree, rng, centre, r * 0.9, flat=0.55, pal=YEW_LEAF)
        round_leaves(tree, rng, centre, r * 0.93, int(40 * r), 0.55, YEW_LEAF)
        if i > 0: # berries on the hem, towards the outside
            for _ in range(2):
                d = (V((centre.x, centre.y, 0.0)).normalized() + gt.polar(rng.uniform(0, math.tau), 0.8, 0.0)).normalized()
                berries(tree, rng, centre + d * r * 0.88 + V((0.0, 0.0, -r * 0.3)))

    stump = bmesh.new()
    rng = random.Random(seed + 3000)
    build_roots(stump)
    for (a, pts, radii) in stems:
        c, r = trunk_at(pts, radii, YEW_STUMP_H)
        low = [p for p in pts if p.z < YEW_STUMP_H - 0.15]
        # the last ring stands level (vertical tangent), so the cut stays flat
        gt.limb(stump, rng, low + [c - V((0.0, 0.0, 0.12)), c, c + V((0.0, 0.0, 0.001))],
                radii[:len(low)] + [r, r, r], 6, twist=0.35, rough=0.06, pal=YEW_BARK)
    tops = [trunk_at(pts, radii, YEW_STUMP_H) for _, pts, radii in stems]
    c = sum((t[0] for t in tops), V()) / 3.0
    reach = max((V((t[0].x - c.x, t[0].y - c.y, 0.0))).length + t[1] for t in tops)
    cut_top(stump, rng, c + V((0.0, 0.0, 0.01)), reach * 0.9, 9, YEW_CUT)
    return tree, stump


# --- T5 ironwood (ref_drzewo_t5_zelazodrzew.jpg) ------------------------------------------------
IRON_POD = {"light": V((0.74, 0.50, 0.33)), "mid": V((0.39, 0.44, 0.27)), "dark": V((0.21, 0.24, 0.16))}
IRON_BARK = {"light": V((0.44, 0.47, 0.53)), "mid": V((0.30, 0.33, 0.38)), "dark": V((0.18, 0.20, 0.24))}
IRON_RUST = V((0.50, 0.29, 0.17))
IRON_CUT = (V((0.70, 0.47, 0.32)), V((0.50, 0.30, 0.20))) # copper sapwood, darker heart
IRON_STUMP_H = 0.6


def pod(bm, rng, centre, radius, pal, tilt):
    """A faceted leaf pod shaped like a drop: round below, pointed on top, coppery where the light falls."""
    made = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    spin = rng.uniform(0.0, math.tau)
    cs, sn = math.cos(spin), math.sin(spin)
    for v in made["verts"]:
        d = v.co.normalized()
        bump = 1.0 + rng.uniform(-0.07, 0.07)
        if d.z > 0.0:
            w, z = 1.0 - 0.7 * d.z ** 1.3, d.z * radius * 2.0 # tapering to a point
        else:
            w, z = 1.0, d.z * radius * 1.1
        x, y = d.x * radius * w * bump, d.y * radius * w * bump
        v.co = centre + V((x * cs - y * sn, x * sn + y * cs, z * bump)) + tilt * max(0.0, z)
    bm.normal_update()
    shade = rng.uniform(0.92, 1.06)
    for f in {f for v in made["verts"] for f in v.link_faces}:
        n = f.normal if f.normal.dot(f.calc_center_median() - centre) >= 0.0 else -f.normal
        k = 0.6 * n.dot(gt.SUN) + 0.3 * n.z + 0.25 * (f.calc_center_median().z - centre.z) / radius - 0.55 # the core is the shade between the leaves
        k = max(-1.0, min(1.0, k + rng.uniform(-0.12, 0.12)))
        c = pal["mid"].lerp(pal["light"], k) if k > 0.0 else pal["mid"].lerp(pal["dark"], -k)
        gt.paint(bm, f, c * shade)


def pod_surface(d, radius):
    """Point and outward normal of the drop shape (pod) in direction d, relative to its centre."""
    if d.z > 0.0:
        w, zs = 1.0 - 0.7 * d.z ** 1.3, radius * 2.0
    else:
        w, zs = 1.0, radius * 1.1
    a = radius * max(w, 0.08)
    p = V((d.x * a, d.y * a, d.z * zs))
    n = V((p.x / (a * a), p.y / (a * a), p.z / (zs * zs))).normalized()
    return p, n


def pod_leaves(bm, rng, centre, radius, count, tilt, pal):
    """Flat leaves laid on a pod like on the other crowns (tips out and down), coppery in the light."""
    for _ in range(count):
        d = V((rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0), rng.gauss(0.2, 0.8))).normalized()
        q, n = pod_surface(d, radius)
        p = centre + q * rng.uniform(1.0, 1.05) + tilt * max(0.0, q.z)
        g = V((rng.gauss(0.0, 0.6), rng.gauss(0.0, 0.6), -1.0))
        g = (g - n * g.dot(n)).normalized()
        side = n.cross(g)
        size = radius * rng.uniform(0.32, 0.44) * (0.75 if d.z > 0.6 else 1.0)
        width = size * rng.uniform(0.55, 0.75)
        base = bm.verts.new(p - g * size * 0.5 - n * 0.02)
        left = bm.verts.new(p - side * width * 0.5 + n * size * 0.08)
        tip = bm.verts.new(p + g * size * 0.55 + n * size * rng.uniform(0.08, 0.18))
        right = bm.verts.new(p + side * width * 0.5 + n * size * 0.08)
        k = 0.6 * n.dot(gt.SUN) + 0.3 * n.z + 0.3 * q.z / radius - 0.02 + rng.uniform(-0.25, 0.25)
        k = max(-1.0, min(1.0, k))
        c = pal["mid"].lerp(pal["light"], k) if k > 0.0 else pal["mid"].lerp(pal["dark"], -k)
        gt.paint(bm, bm.faces.new((base, left, tip)), c)
        gt.paint(bm, bm.faces.new((base, tip, right)), c * 0.93)


def cracks(bm, rng, pts, radii, z0, z1, count, color, top=1e9):
    """Thin rusty cracks between the bark plates: tall zigzag strips just off the bark."""
    for _ in range(count):
        z = rng.uniform(z0, z1)
        a = rng.uniform(0.0, math.tau)
        h = min(rng.uniform(0.35, 0.7), top - z)
        prev = None
        for i in range(3):
            zz = z + h * i / 2.0
            c, r = trunk_at(pts, radii, zz)
            aa = a + rng.uniform(-0.12, 0.12)
            d = gt.polar(aa, r * 1.05 + 0.01, 0.0)
            side = gt.polar(aa + math.pi / 2, 0.025, 0.0)
            pair = (bm.verts.new(c + d - side), bm.verts.new(c + d + side))
            if prev:
                for tri in ((prev[0], prev[1], pair[1]), (prev[0], pair[1], pair[0])):
                    gt.paint(bm, bm.faces.new(tri), color * rng.uniform(0.85, 1.05))
            prev = pair


def ironwood(seed):
    """Stern ironwood, ~9 m, narrow: a massive slate-blue trunk of angular plates with rusty cracks, wedge
    roots, stiff limbs rising in a V to 7 faceted drop-shaped pods (olive, copper on top)."""
    lay = random.Random(seed)
    height = lay.uniform(8.6, 9.2)
    fork = height * lay.uniform(0.44, 0.5)
    lean = gt.polar(lay.uniform(0.0, math.tau), lay.uniform(0.05, 0.15), 0.0)
    flat = (V((1.0, 0.0, 0.0)), V((0.0, 1.0, 0.0)))
    zs = [-0.05, 0.3, IRON_STUMP_H, 1.3, 2.6, fork, height * 0.72]
    trunk = [lean * (z / height) + V((0.0, 0.0, z)) for z in zs]
    trunk_r = [0.85, 0.6, 0.52, 0.45, 0.39, 0.32, 0.17]

    start = lay.uniform(0.0, math.tau)
    pr = lay.uniform(0.82, 0.9)
    pods = [(trunk[-1] + V((0.0, 0.0, height - 2.0 * pr - trunk[-1].z)), pr)] # the top pod, biggest
    for row, (z, n, reach) in enumerate(((height * 0.69, 3, 1.1), (height * 0.54, 3, 1.7))):
        a0 = start + row * math.pi / 3 + lay.uniform(-0.2, 0.2)
        for k in range(n):
            a = a0 + math.tau * k / n + lay.uniform(-0.25, 0.25)
            pods.append((gt.polar(a, reach * lay.uniform(0.92, 1.08), z + lay.uniform(-0.25, 0.25)),
                         lay.uniform(0.7, 0.78)))
    roots = []
    for k in range(lay.choice((4, 5))):
        a = start + math.tau * k / 4.5 + lay.uniform(-0.25, 0.25)
        reach = lay.uniform(1.3, 1.6)
        end = gt.polar(a, reach, 0.0)
        roots.append(([gt.polar(a, 0.45, 0.24), gt.polar(a, 0.9, 0.08), end + V((0.0, 0.0, 0.05)), end + gt.polar(a, 0.18, -0.04)],
                      [0.3, 0.2, 0.09, 0.0]))

    def build_roots(bm):
        rr = random.Random(seed + 1000)
        for pts, radii in roots:
            gt.limb(bm, rr, pts, radii, 4, rough=0.04, pal=IRON_BARK) # square wedges

    tree = bmesh.new()
    rng = random.Random(seed + 2000)
    gt.limb(tree, rng, trunk + [pods[0][0]], trunk_r + [0.0], 7, twist=0.1, rough=0.06, squash=flat, pal=IRON_BARK)
    build_roots(tree)
    cracks(tree, rng, trunk, trunk_r, 0.25, fork - 0.6, 16, IRON_RUST)
    for centre, r in pods[1:]:
        c, _ = trunk_at(trunk, trunk_r, min(fork, centre.z - 1.6))
        end = centre + V((0.0, 0.0, -r * 0.6))
        knee = c.lerp(end, 0.55) + V((0.0, 0.0, -0.15)) # stiff: almost straight
        gt.limb(tree, rng, [c, knee, end, centre], [0.2, 0.14, 0.08, 0.0], 5, rough=0.05, pal=IRON_BARK)
    for centre, r in pods:
        tilt = V((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0.0)) # pods lean a little
        pod(tree, rng, centre, r * 0.94, IRON_POD, tilt)
        pod_leaves(tree, rng, centre, r * 0.97, int(75 * r), tilt, IRON_POD)

    stump = bmesh.new()
    rng = random.Random(seed + 3000)
    c, r = trunk_at(trunk, trunk_r, IRON_STUMP_H)
    low = [p for p in trunk if p.z < IRON_STUMP_H - 0.15]
    gt.limb(stump, rng, low + [c - V((0.0, 0.0, 0.12)), c, c + V((0.0, 0.0, 0.001))],
            trunk_r[:len(low)] + [r, r, r], 7, twist=0.1, rough=0.04, squash=flat, pal=IRON_BARK)
    build_roots(stump)
    cut_top(stump, rng, c + V((0.0, 0.0, 0.005)), r * 0.98, 7, IRON_CUT)
    return tree, stump


# --- T6 silver ash (ref_drzewo_t6_srebrny_jesion.jpg) -------------------------------------------
ASH_LEAF = {"light": V((0.76, 0.84, 0.68)), "mid": V((0.52, 0.64, 0.52)), "dark": V((0.28, 0.40, 0.34))}
ASH_BARK = {"light": V((0.86, 0.86, 0.87)), "mid": V((0.70, 0.71, 0.74)), "dark": V((0.48, 0.50, 0.54))}
ASH_GOLD = V((0.78, 0.62, 0.30))
ASH_CUT = (V((0.82, 0.75, 0.60)), V((0.70, 0.62, 0.48))) # creamy sapwood, slightly darker heart
ASH_STUMP_H = 0.6


def seed_keys(bm, rng, at, count=6):
    """A hanging bunch of ash seed keys: thin gold diamonds, 2 triangles each."""
    for _ in range(count):
        a = rng.uniform(0.0, math.tau)
        top = at + gt.polar(a, rng.uniform(0.0, 0.1), 0.0)
        down = V((math.cos(a) * 0.05, math.sin(a) * 0.05, -1.0)).normalized()
        length = rng.uniform(0.28, 0.36)
        side = gt.polar(a + math.pi / 2, 0.065, 0.0)
        mid = top + down * length * 0.45
        tip = bm.verts.new(top + down * length)
        t, l, r = bm.verts.new(top), bm.verts.new(mid - side), bm.verts.new(mid + side)
        shade = rng.uniform(0.85, 1.08)
        gt.paint(bm, bm.faces.new((t, l, tip)), ASH_GOLD * shade)
        gt.paint(bm, bm.faces.new((t, tip, r)), ASH_GOLD * shade * 0.88)


def silver_ash(seed):
    """Noble silver ash, ~9 m: a thick pale silver trunk with grooves and a wide flare of angular roots,
    limbs rising from the fork, ~10 domed clumps with a fringe of hanging leaves (the oak's recipe),
    gold seed keys under a few of them."""
    lay = random.Random(seed)
    height = lay.uniform(8.8, 9.3)
    fork = height * lay.uniform(0.44, 0.48)
    lean = gt.polar(lay.uniform(0.0, math.tau), lay.uniform(0.05, 0.15), 0.0)
    flat = (V((1.0, 0.0, 0.0)), V((0.0, 1.0, 0.0)))
    zs = [-0.05, 0.3, ASH_STUMP_H, 1.5, 3.0, fork, height * 0.68, height - 1.0]
    trunk = [lean * (z / height) + V((0.0, 0.0, z)) for z in zs]
    trunk_r = [0.82, 0.6, 0.54, 0.5, 0.45, 0.37, 0.22, 0.1]

    start = lay.uniform(0.0, math.tau)
    clumps = [(trunk[-1] + V((0.0, 0.0, 0.5)), lay.uniform(1.15, 1.25))]
    # (height share, count, reach, radius): three loose rings under the top
    for row, (f, n, reach, r) in enumerate(((0.82, 3, 1.2, 0.98), (0.67, 4, 1.6, 1.0), (0.53, 3, 1.5, 0.95))):
        a0 = start + row * 0.9 + lay.uniform(-0.3, 0.3)
        for k in range(n):
            a = a0 + math.tau * k / n + lay.uniform(-0.3, 0.3)
            clumps.append((gt.polar(a, reach * lay.uniform(0.9, 1.1), height * f + lay.uniform(-0.25, 0.25)),
                           r * lay.uniform(0.9, 1.1)))
    roots = []
    n_roots = lay.choice((5, 6))
    for k in range(n_roots):
        a = start + math.tau * k / n_roots + lay.uniform(-0.25, 0.25)
        reach = lay.uniform(1.3, 1.6)
        end = gt.polar(a + lay.uniform(-0.15, 0.15), reach, 0.0)
        roots.append(([gt.polar(a, 0.45, 0.28), gt.polar(a, 0.9, 0.1), end + V((0.0, 0.0, 0.05)), end + gt.polar(a, 0.18, -0.04)],
                      [0.26, 0.18, 0.08, 0.0]))

    def build_roots(bm):
        rr = random.Random(seed + 1000)
        for pts, radii in roots:
            gt.limb(bm, rr, pts, radii, 5, rough=0.05, pal=ASH_BARK)

    tree = bmesh.new()
    rng = random.Random(seed + 2000)
    gt.limb(tree, rng, trunk + [clumps[0][0]], trunk_r + [0.0], 7, twist=0.15, rough=0.08, squash=flat, pal=ASH_BARK)
    build_roots(tree)
    for centre, r in clumps[1:]:
        c, _ = trunk_at(trunk, trunk_r, max(fork - 0.6, min(centre.z - 1.5, height * 0.72)))
        end = centre + V((0.0, 0.0, -r * 0.35))
        knee = c.lerp(end, 0.5) + V((0.0, 0.0, 0.35))
        gt.limb(tree, rng, gt.bezier(c, knee, end, 3) + [centre], [0.2, 0.16, 0.12, 0.08, 0.0], 5, twist=0.2,
                rough=0.06, pal=ASH_BARK)
    keyed = rng.sample(range(1, len(clumps)), 4)
    for i, (centre, r) in enumerate(clumps):
        gt.clump(tree, rng, centre, r * 0.86, pal=ASH_LEAF)
        gt.leaves(tree, rng, centre, r * 0.9, int(84 * r), pal=ASH_LEAF)
        if i in keyed:
            d = V((centre.x, centre.y, 0.0)).normalized()
            seed_keys(tree, rng, centre + d * r * 0.7 + V((0.0, 0.0, -r * 0.42)))

    stump = bmesh.new()
    rng = random.Random(seed + 3000)
    c, r = trunk_at(trunk, trunk_r, ASH_STUMP_H)
    low = [p for p in trunk if p.z < ASH_STUMP_H - 0.15]
    gt.limb(stump, rng, low + [c - V((0.0, 0.0, 0.12)), c, c + V((0.0, 0.0, 0.001))],
            trunk_r[:len(low)] + [r, r, r], 7, twist=0.15, rough=0.06, squash=flat, pal=ASH_BARK)
    build_roots(stump)
    cut_top(stump, rng, c + V((0.0, 0.0, 0.005)), r * 0.98, 7, ASH_CUT)
    return tree, stump


SPECIES = [("Birch", birch, 3, 31), ("Pine", pine, 3, 41), ("Yew", yew, 3, 61), ("Ironwood", ironwood, 3, 71),
           ("SilverAsh", silver_ash, 3, 81)]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Tree")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    for name, build, count, seed in SPECIES:
        if ONLY and ONLY.lower() != name.lower():
            continue
        for k in range(count):
            for part, bm in zip((name, name + "_Stump"), build(seed + k)):
                mesh = bpy.data.meshes.new("%s_%d" % (part, k + 1))
                bm.to_mesh(mesh)
                bm.free()
                for p in mesh.polygons:
                    p.use_smooth = False
                mesh.color_attributes.active_color = mesh.color_attributes["Col"]
                mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
                mesh.materials.append(mat)
                obj = bpy.data.objects.new(mesh.name, mesh)
                bpy.context.collection.objects.link(obj)
                print("%-14s tris: %d" % (obj.name, len(mesh.polygons)))
                bpy.ops.object.select_all(action="DESELECT")
                obj.select_set(True)
                bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, obj.name + ".glb"), export_format="GLB",
                                          use_selection=True, export_yup=True, export_colors=True,
                                          export_normals=True, export_texcoords=False, export_apply=True)
                bpy.data.objects.remove(obj)


if __name__ == "__main__":
    main()
