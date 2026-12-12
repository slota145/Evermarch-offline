"""Trees found only in one biome, the T1 wood node's look there (D-352): desert date palm, swamp weeping
willow, highland windswept pine, snowy-mountain sparse spruce. Each gives the standing tree and the stump left
after felling, like the wood tiers (gen_node_trees.py, same helpers and recipe).

blender -b -P tools/models/gen_biome_trees.py -- game/assets/nature/trees [species]

Writes <Species>_1..3.glb and <Species>_Stump_1..3.glb (stump k = the foot of tree k). References:
concept-art/referencje/ref_drzewo_{palma,wierzba,sosna_wichrowa,swierk}.jpg. sRGB vertex colours in "Col",
flat shading, no UVs or textures; Z up, trunk base at the origin on z = 0. Preview: tools/models/preview_glb.py.
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_trees as gt  # noqa: E402
import gen_node_trees as nt  # noqa: E402  (trunk_at, cut_top, skirt, round_leaves, marks)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "game/assets/nature/trees"
ONLY = ARGS[1] if len(ARGS) > 1 else ""

V = Vector
FLAT = (V((1.0, 0.0, 0.0)), V((0.0, 1.0, 0.0)))


def pal_color(pal, k):
    k = max(-1.0, min(1.0, k))
    return pal["mid"].lerp(pal["light"], k) if k > 0.0 else pal["mid"].lerp(pal["dark"], -k)


def tri(bm, a, b, c, color, outward=None):
    f = bm.faces.new((bm.verts.new(a), bm.verts.new(b), bm.verts.new(c)))
    f.normal_update()
    if outward is not None and f.normal.dot(outward) < 0.0:
        f.normal_flip()
    gt.paint(bm, f, color)
    return f


# --- desert: date palm (ref_drzewo_palma.jpg) -----------------------------------------------------
PALM_FROND = {"light": V((0.66, 0.74, 0.34)), "mid": V((0.42, 0.56, 0.24)), "dark": V((0.20, 0.30, 0.13))}
PALM_DRY = {"light": V((0.84, 0.72, 0.44)), "mid": V((0.70, 0.56, 0.32)), "dark": V((0.46, 0.35, 0.20))}
PALM_BARK = {"light": V((0.80, 0.62, 0.42)), "mid": V((0.64, 0.48, 0.32)), "dark": V((0.42, 0.30, 0.20))}
PALM_BULB = {"light": V((0.64, 0.57, 0.50)), "mid": V((0.50, 0.44, 0.38)), "dark": V((0.32, 0.28, 0.24))}
PALM_ROOT = {"light": V((0.52, 0.44, 0.38)), "mid": V((0.40, 0.33, 0.28)), "dark": V((0.26, 0.21, 0.18))}
PALM_DATE = V((0.78, 0.42, 0.18))
PALM_CUT = (V((0.76, 0.68, 0.54)), V((0.66, 0.57, 0.44))) # fibrous core, no rings
PALM_STUMP_H = 0.55


def scaly_trunk(bm, rng, pts, radii, sides, pal_at, lip=0.07, cap=0.4):
    """Trunk of stacked leaf-base scales: every ring is turned half a step and bulges a little, so the
    triangles between rings make diamonds; the up-pointing ones are the light scale faces."""
    rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        ref = V((0.0, 1.0, 0.0)) if abs(t.y) < 0.9 else V((1.0, 0.0, 0.0))
        u = t.cross(ref).normalized() if i else FLAT[0]
        v = t.cross(u) if i else FLAT[1]
        r = radii[i] * (1.0 + (lip if i % 2 else -lip * 0.5))
        off = math.pi / sides * (i % 2)
        rings.append([bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * r * (1.0 + rng.uniform(-0.04, 0.04)))
                      for a in (off + math.tau * k / sides for k in range(sides))])
    bm.normal_update()
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        pal = pal_at(pts[i].z)
        for k in range(sides):
            n = (k + 1) % sides
            # ring i+1 is turned half a step: b[k] sits between a[k] and a[k+1] (or the other way round)
            if i % 2 == 0:
                up, down = (a[k], a[n], b[k]), (b[k], a[n], b[n])
            else:
                up, down = (a[k], a[n], b[n]), (a[k], b[n], b[k])
            for vs, lift in ((up, 0.35), (down, -0.45)):
                f = bm.faces.new(vs)
                f.normal_update()
                c = f.calc_center_median()
                axis = pts[i].lerp(pts[i + 1], 0.5)
                if f.normal.dot(c - axis) < 0.0:
                    f.normal_flip()
                k2 = 0.55 * f.normal.dot(gt.SUN) + lift + rng.uniform(-0.15, 0.15)
                gt.paint(bm, f, pal_color(pal, k2))
    top = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * radii[-1] * cap)
    for k in range(sides):
        f = bm.faces.new((rings[-1][k], rings[-1][(k + 1) % sides], top))
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - pts[-1]) < 0.0:
            f.normal_flip()
        gt.paint(bm, f, pal_color(pal_at(pts[-1].z), 0.2))


def frond(bm, rng, base, a, rise, length, pal, droop=0.0):
    """A feather frond: a rib arching out and down with a row of wide saw-tooth leaflets on both sides,
    folded into a shallow V."""
    d = gt.polar(a, 1.0, 0.0)
    side = V((-d.y, d.x, 0.0))
    mid = base + d * length * 0.45 + V((0.0, 0.0, length * (0.3 * rise + 0.3) - droop * 0.4))
    end = base + d * length + V((0.0, 0.0, length * (0.45 * rise - 0.45) - droop))
    rib = gt.bezier(base, mid, end, 16)
    gt.limb(bm, rng, rib[:9:2] + [rib[-1]], [0.07, 0.06, 0.05, 0.04, 0.03, 0.0], 4, rough=0.05, pal=pal)
    n = len(rib) - 1
    for i in range(2, n):
        t = i / n
        p0, p1 = rib[i], rib[i + 1]
        g = (p1 - p0).normalized()
        w = length * 0.27 * math.sin(math.pi * min(1.0, 0.1 + t * 0.95)) + 0.06
        for s in (1.0, -1.0):
            out = (side * s - g * g.dot(side * s)).normalized()
            tip = p0 + out * w + g * w * 0.55 + V((0.0, 0.0, -w * 0.45))
            k = 0.35 + 0.3 * (1.0 - t) + rng.uniform(-0.25, 0.25) - 0.25 * droop
            tri(bm, p0, p1, tip, pal_color(pal, k), outward=V((0.0, 0.0, 1.0)))


def date_cluster(bm, rng, at, toward):
    stalk = at + toward * 0.25 + V((0.0, 0.0, -0.25))
    gt.limb(bm, rng, [at, at.lerp(stalk, 0.5) + V((0.0, 0.0, 0.05)), stalk], [0.04, 0.03, 0.0], 4, pal=PALM_DRY)
    for i in range(14):
        f = i / 13
        spread = 0.2 * (1.0 - f * 0.6)
        c = stalk + V((rng.uniform(-spread, spread), rng.uniform(-spread, spread), -0.65 * f))
        made = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        for v in made["verts"]:
            v.co = c + V((v.co.x * 0.1, v.co.y * 0.1, v.co.z * 0.13))
        for f in {f for v in made["verts"] for f in v.link_faces}:
            f.normal_update()
            gt.paint(bm, f, PALM_DATE * (0.7 + 0.45 * max(0.0, f.normal.dot(gt.SUN))))


def palm(seed):
    """Date palm, ~8 m: a scaly trunk curving to one side from a grey swollen foot with thin spreading
    roots, a star of 10 arching fronds (the lowest two dry and hanging), two clusters of dates."""
    lay = random.Random(seed)
    height = lay.uniform(6.6, 7.2)
    a_lean = lay.uniform(0.0, math.tau)
    lean = gt.polar(a_lean, lay.uniform(1.0, 1.4), 0.0)
    zs = [0.0, 0.25, PALM_STUMP_H, 0.85]
    zs += [0.85 + (height - 0.85) * k / 15 for k in range(1, 16)]
    curve = lambda z: lean * (z / height) ** 1.8 + V((0.0, 0.0, z))  # noqa: E731  straight foot, curved top
    trunk = [curve(z) for z in zs]
    radii = [0.6, 0.62, 0.52, 0.4] + [0.34 - 0.06 * k / 15 for k in range(1, 15)] + [0.33]
    bulb_top = 0.95

    def pal_at(z):
        return PALM_BULB if z < bulb_top * lay_jit else PALM_BARK
    lay_jit = lay.uniform(0.9, 1.1)
    roots = []
    n_roots = lay.choice((6, 7))
    start = lay.uniform(0.0, math.tau)
    for k in range(n_roots):
        a = start + math.tau * k / n_roots + lay.uniform(-0.25, 0.25)
        reach = lay.uniform(0.8, 1.15)
        end = gt.polar(a + lay.uniform(-0.3, 0.3), reach, 0.0)
        pts = gt.bezier(gt.polar(a, 0.3, 0.25), gt.polar(a, 0.6, 0.04), end + V((0.0, 0.0, 0.04)), 3)
        roots.append((pts + [end + gt.polar(a, 0.25, -0.04)], [0.12, 0.09, 0.065, 0.04, 0.0]))

    def build_roots(bm):
        rr = random.Random(seed + 1000)
        for pts, rad in roots:
            gt.limb(bm, rr, pts, rad, 5, rough=0.12, pal=PALM_ROOT)

    tree = bmesh.new()
    rng = random.Random(seed + 2000)
    scaly_trunk(tree, rng, trunk, radii, 8, pal_at)
    build_roots(tree)
    top = trunk[-1] + V((0.0, 0.0, 0.15))
    for k in range(7): # frond stubs around the crown shaft
        a = rng.uniform(0.0, math.tau)
        c = trunk[-2].lerp(trunk[-1], rng.uniform(0.2, 0.9))
        tip = c + gt.polar(a, 0.35, 0.3)
        gt.limb(tree, rng, [c, c.lerp(tip, 0.5), tip], [0.07, 0.05, 0.0], 4, pal=PALM_BARK)
    n = 13
    start = rng.uniform(0.0, math.tau)
    dry = set(rng.sample(range(n), 2))
    for k in range(n):
        a = start + math.tau * k / n + rng.uniform(-0.15, 0.15)
        if k in dry:
            frond(tree, rng, top + V((0.0, 0.0, -0.2)), a, -0.6, rng.uniform(2.3, 2.6), PALM_DRY, droop=1.5)
        else:
            rise = rng.uniform(0.0, 0.8)
            frond(tree, rng, top, a, rise, rng.uniform(2.9, 3.4), PALM_FROND)
    for k in range(4): # young fronds standing up in the middle
        a = start + math.tau * (k + 0.5) / 4 + rng.uniform(-0.3, 0.3)
        frond(tree, rng, top + V((0.0, 0.0, 0.1)), a, 2.4, rng.uniform(1.5, 1.8), PALM_FROND)
    for k in range(2):
        a = start + math.pi * k + rng.uniform(0.6, 1.2)
        d = gt.polar(a, 1.0, 0.0)
        date_cluster(tree, rng, top + d * 0.42 + V((0.0, 0.0, -0.4)), d)

    stump = bmesh.new()
    rng = random.Random(seed + 3000)
    c = curve(PALM_STUMP_H)
    k = zs.index(PALM_STUMP_H)
    scaly_trunk(stump, rng, trunk[:k + 1], radii[:k + 1], 8, pal_at, cap=-0.05)
    build_roots(stump)
    nt.cut_top(stump, rng, c + V((0.0, 0.0, 0.01)), radii[k] * 0.98, 8, PALM_CUT)
    return tree, stump


# --- swamp: weeping willow (ref_drzewo_wierzba.jpg) -------------------------------------------------
WILLOW_LEAF = {"light": V((0.70, 0.77, 0.34)), "mid": V((0.50, 0.60, 0.24)), "dark": V((0.25, 0.33, 0.15))}
WILLOW_STRAND = {"light": V((0.64, 0.72, 0.30)), "mid": V((0.46, 0.56, 0.22)), "dark": V((0.27, 0.35, 0.15))}
WILLOW_BARK = {"light": V((0.52, 0.45, 0.38)), "mid": V((0.38, 0.32, 0.27)), "dark": V((0.24, 0.20, 0.17))}
WILLOW_MOSS = V((0.47, 0.53, 0.37))
WILLOW_CUT = (V((0.84, 0.72, 0.54)), V((0.44, 0.33, 0.24))) # pale sapwood, soft rotten heart
WILLOW_STUMP_H = 0.9


def strand(bm, rng, top, out, length, width, pal):
    """A hanging curtain strand: a flat ribbon of leaves with a zig-zag edge, falling and tapering to a point."""
    side = V((-out.y, out.x, 0.0))
    steps = 8
    pts = []
    for i in range(steps + 1):
        t = i / steps
        pts.append(top + out * (0.25 * t - 0.1 * t * t) * length + V((0.0, 0.0, -length * t)))
    shade = rng.uniform(0.85, 1.08)
    for i in range(steps):
        t = i / steps
        w0 = width * (1.0 - t * 0.85) * (1.35 if i % 2 else 0.6)
        w1 = width * (1.0 - (i + 1) / steps * 0.85) * (0.6 if i % 2 else 1.35) if i + 1 < steps else 0.0
        a0, a1 = pts[i] - side * w0, pts[i] + side * w0
        b0, b1 = pts[i + 1] - side * w1, pts[i + 1] + side * w1
        k = 0.45 * out.dot(gt.SUN) + 0.45 - 0.7 * t + rng.uniform(-0.2, 0.2)
        c = pal_color(pal, k) * shade
        tri(bm, a0, a1, b1, c, outward=out)
        if w1 > 0.005:
            tri(bm, a0, b1, b0, c * 0.94, outward=out)


def moss(bm, rng, at, length):
    """A tuft of hanging moss: two crossed thin ragged ribbons."""
    for a in (0.0, math.pi / 2):
        d = gt.polar(a + rng.uniform(-0.3, 0.3), 1.0, 0.0)
        tri(bm, at - d * 0.08, at + d * 0.08, at + d * 0.02 + V((0.0, 0.0, -length)), WILLOW_MOSS * rng.uniform(0.85, 1.05))


def willow(seed):
    """Weeping willow, ~8 m: short gnarled leaning trunk on arching stilt roots, four crooked limbs carrying
    a dome of five leafy cushions, curtains of hanging strands from their rims, moss tufts."""
    lay = random.Random(seed)
    lean = gt.polar(lay.uniform(0.0, math.tau), lay.uniform(0.3, 0.55), 0.0)
    fork = lean + V((0.0, 0.0, lay.uniform(2.4, 2.7)))
    belly = V((-lean.x * 0.8, -lean.y * 0.8, 1.2))
    bez = gt.bezier(V((0.0, 0.0, -0.05)), belly, fork, 6)
    trunk = [bez[0], V((0.0, 0.0, 0.3)), V((0.0, 0.0, WILLOW_STUMP_H))] + [p for p in bez if p.z > WILLOW_STUMP_H + 0.25]
    trunk_r = [0.62 - 0.22 * max(0.0, p.z) / fork.z for p in trunk]
    roots = []
    n_roots = lay.choice((6, 7))
    start = lay.uniform(0.0, math.tau)
    for k in range(n_roots):
        a = start + math.tau * k / n_roots + lay.uniform(-0.25, 0.25)
        reach = lay.uniform(1.4, 1.8)
        end = gt.polar(a + lay.uniform(-0.25, 0.25), reach, 0.0)
        pts = gt.bezier(gt.polar(a, 0.3, 0.75), gt.polar(a, 0.95, 0.55), end + V((0.0, 0.0, 0.05)), 4)
        roots.append((pts + [end + gt.polar(a, 0.3, -0.06)], [0.26, 0.21, 0.17, 0.13, 0.09, 0.0]))

    def build_roots(bm):
        rr = random.Random(seed + 1000)
        for pts, radii in roots:
            gt.limb(bm, rr, pts, radii, 6, rough=0.14, pal=WILLOW_BARK)

    tree = bmesh.new()
    rng = random.Random(seed + 2000)
    gt.limb(tree, rng, trunk + [fork + V((0.0, 0.0, 0.35))], trunk_r + [0.0], 8, twist=0.5, rough=0.16,
            squash=FLAT, pal=WILLOW_BARK)
    build_roots(tree)
    axis = V((fork.x, fork.y, 0.0))
    clumps = [(axis + V((0.0, 0.0, 6.3 + rng.uniform(-0.2, 0.2))), rng.uniform(1.45, 1.6), fork + V((0.0, 0.0, 0.2)))]
    start = rng.uniform(0.0, math.tau)
    for k in range(4):
        a = start + math.tau * k / 4 + rng.uniform(-0.3, 0.3)
        centre = axis + gt.polar(a, rng.uniform(1.9, 2.3), rng.uniform(4.8, 5.4))
        base = fork + gt.polar(a, 0.25, -0.15)
        bend = base.lerp(centre, 0.5) + gt.polar(a + rng.uniform(-0.6, 0.6), 0.5, -0.2) # crooked
        gt.limb(tree, rng, [base, base.lerp(bend, 0.5), bend, bend.lerp(centre, 0.5), centre],
                [0.3, 0.25, 0.2, 0.14, 0.0], 6, twist=0.3, rough=0.14, pal=WILLOW_BARK)
        if rng.random() < 0.8:
            moss(tree, rng, bend + V((0.0, 0.0, -0.15)), rng.uniform(0.45, 0.7))
        clumps.append((centre + V((0.0, 0.0, 0.3)), rng.uniform(1.3, 1.5), bend))
    top_c, top_r, at = clumps[0]
    gt.limb(tree, rng, [fork, fork.lerp(top_c, 0.5) + V((0.2, -0.1, 0.0)), top_c], [0.3, 0.18, 0.0], 6, pal=WILLOW_BARK)
    for centre, r, _ in clumps:
        gt.clump(tree, rng, centre, r * 0.92, flat=0.7, pal=WILLOW_LEAF)
        nt.round_leaves(tree, rng, centre, r * 0.95, int(55 * r), 0.7, WILLOW_LEAF)
        n = int(16 * r)
        a0 = rng.uniform(0.0, math.tau)
        for k in range(n):
            a = a0 + math.tau * k / n + rng.uniform(-0.12, 0.12)
            out = gt.polar(a, 1.0, 0.0)
            if (centre - axis).length > 0.5 and out.dot((centre - axis).normalized()) < -0.55:
                continue # the side facing the trunk is hidden by the dome
            top = centre + gt.polar(a, r * rng.uniform(0.78, 0.9), -r * 0.02)
            length = min(top.z - 1.0, rng.uniform(2.6, 3.8))
            strand(tree, rng, top, out, length, rng.uniform(0.17, 0.24), WILLOW_STRAND)

    stump = bmesh.new()
    rng = random.Random(seed + 3000)
    c = trunk[2]
    gt.limb(stump, rng, trunk[:3] + [c + V((0.0, 0.0, 0.001))], trunk_r[:3] + [trunk_r[2]], 8, twist=0.5,
            rough=0.16, squash=FLAT, pal=WILLOW_BARK)
    build_roots(stump)
    nt.cut_top(stump, rng, c, trunk_r[2] * 0.92, 8, WILLOW_CUT)
    return tree, stump


# --- highlands: windswept pine (ref_drzewo_sosna_wichrowa.jpg) ---------------------------------------
WIND_NEEDLE = {"light": V((0.40, 0.58, 0.42)), "mid": V((0.24, 0.41, 0.31)), "dark": V((0.11, 0.21, 0.17))}
WIND_BARK = {"light": V((0.68, 0.66, 0.62)), "mid": V((0.52, 0.50, 0.47)), "dark": V((0.33, 0.31, 0.30))}
WIND_ROCK = {"light": V((0.66, 0.66, 0.66)), "mid": V((0.50, 0.50, 0.51)), "dark": V((0.32, 0.32, 0.34))}
WIND_CUT = (V((0.86, 0.71, 0.49)), V((0.66, 0.48, 0.31)))
WIND_ROCK_H = 0.38
WIND_STUMP_H = 0.95


def slab(bm, rng, rx, ry, h):
    """The flat rock the pine grows on: a faceted, flat-topped hull, a little sunk into the ground."""
    pts = []
    for k in range(9):
        a = math.tau * k / 9 + rng.uniform(-0.2, 0.2)
        r = rng.uniform(0.85, 1.05)
        pts.append(V((math.cos(a) * rx * r, math.sin(a) * ry * r, -0.1)))
        pts.append(V((math.cos(a + 0.3) * rx * r * 0.8, math.sin(a + 0.3) * ry * r * 0.8, h * rng.uniform(0.85, 1.05))))
    verts = [bm.verts.new(q) for q in pts]
    before = set(bm.faces)
    res = bmesh.ops.convex_hull(bm, input=verts)
    bmesh.ops.delete(bm, geom=[g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)],
                     context="VERTS")
    for f in [f for f in bm.faces if f not in before]:
        f.normal_update()
        gt.paint(bm, f, pal_color(WIND_ROCK, 0.5 * f.normal.dot(gt.SUN) + 0.4 * f.normal.z - 0.1 + rng.uniform(-0.15, 0.15)))


def pad(bm, rng, centre, radius, pal):
    """A flat, table-like needle cushion: a wide low saw-tooth skirt with a smaller one on top."""
    axis = V((centre.x, centre.y, 0.0))
    nt.skirt(bm, rng, axis, centre.z + 0.22, radius, 0.42, 14, pal, 0.95)
    nt.skirt(bm, rng, axis + gt.polar(rng.uniform(0.0, math.tau), radius * 0.12, 0.0), centre.z + 0.48,
             radius * 0.6, 0.36, 10, pal, 1.08)


def windswept_pine(seed):
    """Windswept pine, ~5 m tall and ~6 m wide: a thick twisted silver trunk bent with the wind on a flat
    rock gripped by its roots, long limbs all reaching downwind, flat stepped needle pads, dead stubs."""
    lay = random.Random(seed)
    a_wind = lay.uniform(0.0, math.tau)
    wind = gt.polar(a_wind, 1.0, 0.0)
    side = V((-wind.y, wind.x, 0.0))
    top = wind * lay.uniform(1.4, 1.8) + V((0.0, 0.0, lay.uniform(3.6, 3.9)))
    bez = gt.bezier(V((0.0, 0.0, WIND_ROCK_H)), wind * -0.6 + side * 0.3 + V((0.0, 0.0, 2.2)), top, 6)
    trunk = [V((0.0, 0.0, -0.05)), V((0.0, 0.0, WIND_ROCK_H)), V((0.0, 0.0, WIND_STUMP_H))]
    trunk += [p for p in bez if p.z > WIND_STUMP_H + 0.25]
    trunk_r = [0.5, 0.46, 0.42] + [0.42 - 0.2 * (p.z - WIND_STUMP_H) / (top.z - WIND_STUMP_H) for p in trunk[3:]]
    roots = []
    n_roots = lay.choice((5, 6))
    start = lay.uniform(0.0, math.tau)
    for k in range(n_roots):
        a = start + math.tau * k / n_roots + lay.uniform(-0.3, 0.3)
        edge = gt.polar(a, lay.uniform(0.9, 1.1) * (1.15 if abs(math.cos(a - a_wind)) > 0.5 else 0.95), WIND_ROCK_H + 0.05)
        end = gt.polar(a + lay.uniform(-0.2, 0.2), edge.length + lay.uniform(0.25, 0.5), 0.0)
        pts = [gt.polar(a, 0.25, 0.7), gt.polar(a, 0.55, WIND_ROCK_H + 0.12), edge, end + V((0.0, 0.0, 0.05)),
               end + gt.polar(a, 0.2, -0.05)]
        roots.append((pts, [0.2, 0.16, 0.12, 0.07, 0.0]))
    rock_rx, rock_ry = lay.uniform(1.1, 1.3), lay.uniform(0.9, 1.05)

    def build_base(bm):
        rr = random.Random(seed + 1000)
        slab(bm, rr, rock_rx, rock_ry, WIND_ROCK_H)
        for pts, radii in roots:
            gt.limb(bm, rr, pts, radii, 5, rough=0.14, pal=WIND_BARK)

    tree = bmesh.new()
    rng = random.Random(seed + 2000)
    gt.limb(tree, rng, trunk + [top + wind * 0.3 + V((0.0, 0.0, 0.1))], trunk_r + [0.0], 8, twist=0.55, rough=0.15,
            squash=FLAT, pal=WIND_BARK)
    build_base(tree)
    pads = [(top + wind * 0.2 + V((0.0, 0.0, 0.15)), rng.uniform(1.25, 1.4))]
    for k in range(4):
        f = 0.35 + 0.15 * k + rng.uniform(-0.05, 0.05)
        c, _ = nt.trunk_at(trunk, trunk_r, WIND_STUMP_H + (top.z - WIND_STUMP_H) * f)
        a = a_wind + rng.choice((-1, 1)) * rng.uniform(0.35, 1.1)
        reach = rng.uniform(2.1, 2.8) * (1.0 - 0.3 * f)
        end = c + gt.polar(a, reach, rng.uniform(0.1, 0.5))
        bend = c.lerp(end, 0.5) + V((0.0, 0.0, rng.uniform(0.25, 0.45)))
        gt.limb(tree, rng, [c, bend, end, end + gt.polar(a, 0.3, 0.05)], [0.16, 0.12, 0.07, 0.0], 5, twist=0.3,
                rough=0.12, pal=WIND_BARK)
        pads.append((end + V((0.0, 0.0, 0.05)), rng.uniform(1.05, 1.3) * (1.1 - 0.2 * f)))
    for k in range(3): # dead stubs on the windward side
        c, _ = nt.trunk_at(trunk, trunk_r, WIND_STUMP_H + rng.uniform(0.4, 1.8))
        a = a_wind + math.pi + rng.uniform(-0.8, 0.8)
        tip = c + gt.polar(a, rng.uniform(0.4, 0.7), rng.uniform(0.1, 0.4))
        gt.limb(tree, rng, [c, c.lerp(tip, 0.5), tip], [0.07, 0.045, 0.0], 4, pal=WIND_BARK)
    for centre, r in pads:
        pad(tree, rng, centre, r, WIND_NEEDLE)

    stump = bmesh.new()
    rng = random.Random(seed + 3000)
    c = trunk[2]
    gt.limb(stump, rng, trunk[:3] + [c + V((0.0, 0.0, 0.001))], trunk_r[:3] + [trunk_r[2]], 8, twist=0.55,
            rough=0.15, squash=FLAT, pal=WIND_BARK)
    build_base(stump)
    nt.cut_top(stump, rng, c, trunk_r[2] * 0.95, 8, WIND_CUT)
    return tree, stump


# --- snowy mountains: sparse half-bare spruce (ref_drzewo_swierk.jpg) -------------------------------
SPRUCE_NEEDLE = {"light": V((0.30, 0.46, 0.40)), "mid": V((0.18, 0.32, 0.28)), "dark": V((0.09, 0.17, 0.16))}
SPRUCE_SNOW = {"light": V((0.97, 0.98, 1.00)), "mid": V((0.86, 0.90, 0.96)), "dark": V((0.66, 0.74, 0.86))}
SPRUCE_BARK = {"light": V((0.62, 0.38, 0.27)), "mid": V((0.46, 0.27, 0.19)), "dark": V((0.29, 0.17, 0.12))}
SPRUCE_DEAD = {"light": V((0.60, 0.52, 0.46)), "mid": V((0.46, 0.39, 0.34)), "dark": V((0.30, 0.25, 0.22))}
SPRUCE_ICE = V((0.74, 0.86, 0.95))
SPRUCE_CUT = (V((0.90, 0.80, 0.63)), V((0.72, 0.55, 0.38)))
SPRUCE_STUMP_H = 0.5


def snow_cap(bm, rng, centre, rx, ry, along, h):
    """A soft lump of snow lying on a branch or a stump: a flat faceted hull, lit from above."""
    side = V((-along.y, along.x, 0.0))
    pts = []
    for k in range(7):
        a = math.tau * k / 7 + rng.uniform(-0.2, 0.2)
        q = centre + along * math.cos(a) * rx + side * math.sin(a) * ry
        pts += [q + V((0.0, 0.0, -h * 0.3)), centre.lerp(q, 0.6) + V((0.0, 0.0, h * rng.uniform(0.7, 1.0)))]
    verts = [bm.verts.new(q) for q in pts]
    before = set(bm.faces)
    res = bmesh.ops.convex_hull(bm, input=verts)
    bmesh.ops.delete(bm, geom=[g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)],
                     context="VERTS")
    for f in [f for f in bm.faces if f not in before]:
        f.normal_update()
        gt.paint(bm, f, pal_color(SPRUCE_SNOW, 0.4 * f.normal.dot(gt.SUN) + 0.6 * f.normal.z + rng.uniform(-0.1, 0.1)))


def needle_tuft(bm, rng, at, along, length):
    """A drooping clump of needles along the outer half of a branch (two overlapping skirts, the outer one
    lower), with snow lying on top."""
    r = length * 0.42
    for off, scale, drop in ((-0.25, 1.0, 0.0), (0.3, 0.8, -0.1)):
        c = at + along * length * off + V((0.0, 0.0, drop))
        nt.skirt(bm, rng, V((c.x, c.y, 0.0)), c.z + 0.18, r * scale, 0.42, 7, SPRUCE_NEEDLE, 1.0)
    snow_cap(bm, rng, at + V((0.0, 0.0, 0.14)), length * 0.42, r * 0.5, along, 0.1)


def spruce(seed):
    """Sparse spruce, ~9 m: straight red-brown trunk to a bare spike, short branches in loose whorls; the
    lower third dead and bare, above it small snowy needle tufts only on the outer half of some branches,
    a broken old second top, a few icicles."""
    lay = random.Random(seed)
    height = lay.uniform(8.6, 9.3)
    lean = gt.polar(lay.uniform(0.0, math.tau), lay.uniform(0.1, 0.25), 0.0)
    zs = [-0.05, 0.25, SPRUCE_STUMP_H, 1.2, 2.5, height * 0.45, height * 0.65, height * 0.85]
    crook = gt.polar(lay.uniform(0.0, math.tau), 0.12, 0.0)
    trunk = [lean * (z / height) + crook * math.sin(z / height * math.pi * 2.0) + V((0.0, 0.0, z)) for z in zs]
    trunk_r = [0.3, 0.25, 0.23, 0.21, 0.18, 0.13, 0.09, 0.05]
    roots = []
    n_roots = lay.choice((4, 5))
    start = lay.uniform(0.0, math.tau)
    for k in range(n_roots):
        a = start + math.tau * k / n_roots + lay.uniform(-0.3, 0.3)
        end = gt.polar(a + lay.uniform(-0.25, 0.25), lay.uniform(0.55, 0.75), 0.0)
        pts = gt.bezier(gt.polar(a, 0.12, 0.25), gt.polar(a, 0.34, 0.04), end + V((0.0, 0.0, 0.05)), 3)
        roots.append((pts + [end + gt.polar(a, 0.15, -0.04)], [0.14, 0.11, 0.08, 0.05, 0.0]))

    def build_roots(bm):
        rr = random.Random(seed + 1000)
        for pts, radii in roots:
            gt.limb(bm, rr, pts, radii, 5, rough=0.1, pal=SPRUCE_BARK)

    tree = bmesh.new()
    rng = random.Random(seed + 2000)
    gt.limb(tree, rng, trunk + [lean + V((0.0, 0.0, height))], trunk_r + [0.0], 7, twist=0.2, rough=0.1,
            squash=FLAT, pal=SPRUCE_BARK)
    build_roots(tree)
    z = 1.1
    spin = rng.uniform(0.0, math.tau)
    tufts = 0
    while z < height - 0.9:
        f = (z - 1.1) / (height - 2.0) # 0 = lowest whorl
        for k in range(rng.choice((2, 3, 3))):
            spin += math.tau * rng.uniform(0.3, 0.45)
            c, _ = nt.trunk_at(trunk, trunk_r, z)
            length = (1.75 * (1.0 - 0.75 * f) + 0.25) * rng.uniform(0.8, 1.1)
            out = gt.polar(spin, 1.0, 0.0)
            end = c + out * length + V((0.0, 0.0, -length * rng.uniform(0.25, 0.45)))
            mid = c.lerp(end, 0.5) + V((0.0, 0.0, length * 0.1))
            dead = z < height * 0.33 or rng.random() < 0.2
            gt.limb(tree, rng, [c, mid, end], [0.075 if dead else 0.085, 0.05, 0.0], 4, rough=0.08,
                    pal=SPRUCE_DEAD if dead else SPRUCE_BARK)
            if dead:
                twig = mid + out * length * 0.15 + gt.polar(spin + rng.choice((-0.9, 0.9)), length * 0.3, -0.1)
                gt.limb(tree, rng, [mid, mid.lerp(twig, 0.5), twig], [0.025, 0.018, 0.0], 3, pal=SPRUCE_DEAD)
                if rng.random() < 0.35:
                    snow_cap(tree, rng, mid.lerp(end, 0.3) + V((0.0, 0.0, 0.04)), length * 0.18, 0.05, out, 0.05)
            elif rng.random() < 0.92:
                at = mid.lerp(end, 0.45) + V((0.0, 0.0, 0.05))
                needle_tuft(tree, rng, at, (end - mid).normalized(), max(0.7, length * 0.8))
                tufts += 1
                if rng.random() < 0.3:
                    tip = at + out * length * 0.3 + V((0.0, 0.0, -0.1))
                    gt.limb(tree, rng, [tip, tip + V((0.0, 0.0, -0.28))], [0.03, 0.0], 3, pal={"light": SPRUCE_ICE,
                            "mid": SPRUCE_ICE * 0.9, "dark": SPRUCE_ICE * 0.75})
        z += rng.uniform(0.5, 0.7)
    top = lean + V((0.0, 0.0, height - 0.35))
    needle_tuft(tree, rng, top, gt.polar(spin, 1.0, 0.0), 0.6)
    c, _ = nt.trunk_at(trunk, trunk_r, height * 0.78) # broken old second top
    stub = c + gt.polar(spin + 2.0, 0.35, 0.9)
    gt.limb(tree, rng, [c, c.lerp(stub, 0.5), stub], [0.07, 0.055, 0.04], 5, pal=SPRUCE_DEAD)

    stump = bmesh.new()
    rng = random.Random(seed + 3000)
    c = trunk[2]
    gt.limb(stump, rng, trunk[:3] + [c + V((0.0, 0.0, 0.001))], trunk_r[:3] + [trunk_r[2]], 7, twist=0.2,
            rough=0.1, squash=FLAT, pal=SPRUCE_BARK)
    build_roots(stump)
    nt.cut_top(stump, rng, c, trunk_r[2] * 0.97, 7, SPRUCE_CUT)
    side = gt.polar(rng.uniform(0.0, math.tau), 1.0, 0.0)
    snow_cap(stump, rng, c + side * trunk_r[2] * 0.35 + V((0.0, 0.0, 0.0)), trunk_r[2] * 0.75, trunk_r[2] * 0.6,
             side, 0.035)
    return tree, stump


SPECIES = [("Palm", palm, 3, 101), ("Willow", willow, 3, 111), ("WindPine", windswept_pine, 3, 121),
           ("Spruce", spruce, 3, 131)]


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
                print("%-14s tris: %d  size: %.1f x %.1f x %.1f" % (obj.name, len(mesh.polygons), *obj.dimensions))
                bpy.ops.object.select_all(action="DESELECT")
                obj.select_set(True)
                bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, obj.name + ".glb"), export_format="GLB",
                                          use_selection=True, export_yup=True, export_colors=True,
                                          export_normals=True, export_texcoords=False, export_apply=True)
                bpy.data.objects.remove(obj)


if __name__ == "__main__":
    main()
