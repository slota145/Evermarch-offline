"""Humanoids with layered gear built from code: a trial with a goblin (ref_humanoid_goblin_a / _b.jpg).

blender -b -P tools/models/gen_humanoids.py -- <out dir> [--render sheet.png] [--heads heads.png]
        [--compare dir] [--plain]

Same rules as gen_animals.py (whose Builder, Sheet and fit_trunk are used here): flat shaded, colours in the
vertex attribute "Col", no UVs, one material, front looks along -Y, feet on z = 0, T-pose.

Two sheets with one layout: B = the bare body, A = the same figure dressed.
1. body (sheet B): hips, torso, neck and head are ONE skin along a path that runs UP the side view; the
   front and back points of each ring come from the side silhouette, the half width from the front view
   (flag x). Legs are scanned the same way from hip to ankle, feet run forward. Arms run sideways, which the
   side view cannot describe: `limb` reads their top and bottom from the front view instead;
2. gear (sheet A): a piece of armour is a LAYER over the body's own rings between two heights (`layer`):
   the same rings pushed out by the piece's thickness, read from sheet A where its outline is free, else a
   hand thickness. Plates, flaps and straps are small closed shells (`plate`, `pauldron`).
Writes <name>_body.glb (bare) and <name>.glb (dressed).
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animal_ref  # noqa: E402
import gen_animals as ga  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "build/humanoids"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""
HEADS = ARGS[ARGS.index("--heads") + 1] if "--heads" in ARGS else ""
COMPARE = ARGS[ARGS.index("--compare") + 1] if "--compare" in ARGS else ""
PLAIN = "--plain" in ARGS
ROOT = ga.ROOT

for _side in ("_l", "_r"):
    ga.BONES += [n + _side for n in ("arm_upper", "arm_lower", "hand", "leg_upper", "leg_lower", "foot")]
ga.BONES += ["hips"]


def mid(st):
    return (st["T"] + st["B"]) / 2 + Vector((st.get("lat", 0.0), 0, 0))


# ---------------------------------------------------------------------------------------------------------
# Shapes the animals did not need

def limb(rows, ref, sheet, step=9):
    """A limb that runs sideways (a T-pose arm) as rings for `tube`.
    rows: [sideways px from the middle line, py, side-view px (how far forward it is), radius up, radius down,
    radius front-back, flags, bone]. Resampled every `step` px; with flag v the top and bottom come from the
    front view (a reading far from the guess is the torso or a hand in the way: the guess holds, scaled like
    its neighbours); the front-back radius follows the height it was guessed with."""
    k = sheet.k
    st = []
    for a, b in zip(rows, rows[1:]):
        m = max(1, int(round(abs(b[0] - a[0]) / step)))
        for j in range(m):
            f = j / m
            st.append({"row": [a[i] + (b[i] - a[i]) * f for i in range(6)], "bone": a[7],
                       "flags": a[6] if j == 0 else "".join(ch for ch in a[6] if ch in b[6])})
    st.append({"row": list(rows[-1][:6]), "bone": rows[-1][7], "flags": rows[-1][6]})
    read = 0
    for x in st:
        lat, py, px, ru, rd, ry = x["row"]
        c = sheet.p(px, py, lat)
        x["c"], x["ru"], x["rd"], x["ry"] = c, ru * k, rd * k, ry * k
        if ref and "v" in x["flags"]:
            up, down = ref.first_exit("front", c, Vector((0, 0, 1))), ref.first_exit("front", c, Vector((0, 0, -1)))
            if up and down and 0.6 * (ru + rd) * k <= up + down <= 1.6 * (ru + rd) * k:
                r = (up + down) / 2
                x["c"] = c + Vector((0, 0, (up - down) / 2))
                x["ry"] *= r / ((ru + rd) * k / 2)
                x["ru"] = x["rd"] = r
                x["read"] = True
                read += 1
    known = [i for i, x in enumerate(st) if x.get("read")]
    if known:  # rings that could not be read follow the nearest ones that could
        ratio = np.interp(range(len(st)), known, [st[i]["ru"] / (st[i]["row"][3] * k) for i in known])
        for i, x in enumerate(st):
            if not x.get("read"):
                x["ru"], x["rd"], x["ry"] = x["ru"] * ratio[i], x["rd"] * ratio[i], x["ry"] * ratio[i]
    return st, "limb: %d of %d rings read from the front view" % (read, len(st))


def tube(b, st, color, suffix="", n=8, mirror=False, cap=0.4, grow=0.0, flat=None):
    """A shell through rings that may run in any direction: st = [{"c", "ru", "rd", "ry", "bone"}] (radius up,
    down, front-back). grow: every radius plus that much (a bracer over an arm). flat: the cross-section's
    'up' when the path itself is vertical."""
    rings = []
    for i, x in enumerate(st):
        t = (st[min(i + 1, len(st) - 1)]["c"] - st[max(i - 1, 0)]["c"]).normalized()
        f = t.cross(flat or Vector((0, 0, 1)))
        f = f.normalized() if f.length > 1e-4 else Vector((0, -1, 0))
        up = f.cross(t)
        pts = []
        for j in range(n):
            a = 2 * math.pi * (j + 0.5) / n
            s = math.sin(a)
            pts.append(x["c"] + f * ((x["ry"] + grow) * math.cos(a)) + up * (((x["ru"] if s >= 0 else x["rd"]) + grow) * s))
        rings.append(pts)
    tips = [st[0]["c"] + (st[0]["c"] - st[1]["c"]).normalized() * (cap * st[0]["ru"]),
            st[-1]["c"] + (st[-1]["c"] - st[-2]["c"]).normalized() * (cap * st[-1]["ru"])]
    if mirror:
        rings = [[Vector((-p.x, p.y, p.z)) for p in r] for r in rings]
        tips = [Vector((-p.x, p.y, p.z)) for p in tips]
    vr = [[b.bm.verts.new(p) for p in r] for r in rings]
    vt = [b.bm.verts.new(p) for p in tips]
    for i in range(len(vr) - 1):
        faces = []
        for j in range(n):
            p, q, r, s = vr[i][j], vr[i][(j + 1) % n], vr[i + 1][(j + 1) % n], vr[i + 1][j]
            faces += [b.bm.faces.new((p, q, r)), b.bm.faces.new((p, r, s))] if (i + j) % 2 else [b.bm.faces.new((p, q, s)), b.bm.faces.new((q, r, s))]
        if i == 0:
            faces += [b.bm.faces.new((vt[0], vr[0][(j + 1) % n], vr[0][j])) for j in range(n)]
        if i == len(vr) - 2:
            faces += [b.bm.faces.new((vt[1], vr[-1][j], vr[-1][(j + 1) % n])) for j in range(n)]
        b._tag(faces, color, st[i]["bone"] + suffix)


def rod(points, bone):
    """[(centre, radius)] -> rings for `tube` (fingers, toes, tusks)."""
    return [{"c": c, "ru": r, "rd": r, "ry": r, "bone": bone} for c, r in points]


def plate(b, pts, thickness, color, bone):
    """A flat piece (cloth flap, strap, buckle): a convex outline pushed out by the vector `thickness`."""
    front = [b.bm.verts.new(p) for p in pts]
    back = [b.bm.verts.new(p + thickness) for p in pts]
    n = len(pts)
    faces = []
    for i in range(1, n - 1):
        faces += [b.bm.faces.new((front[0], front[i], front[i + 1])), b.bm.faces.new((back[0], back[i + 1], back[i]))]
    for i in range(n):
        j = (i + 1) % n
        faces += [b.bm.faces.new((front[i], back[i], back[j])), b.bm.faces.new((front[i], back[j], front[j]))]
    b._tag(faces, color, bone)


def pauldron(b, centre, axis, along, across, height, colors, bone, mirror=False, n=8):
    """A shoulder plate: a low faceted dome, `along` x `across` wide (across = front-back), rim darker."""
    axis = axis.normalized()
    f = Vector((0, -1, 0))
    s = f.cross(axis).normalized()
    rings = []
    for share, lift in ((1.0, 0.0), (0.66, 0.68)):
        rings.append([centre + s * (along * share * math.cos(2 * math.pi * j / n)) + f * (across * share * math.sin(2 * math.pi * j / n))
                      + axis * (height * lift) for j in range(n)])
    ends = [centre + axis * height, centre - axis * (0.15 * height)]
    if mirror:
        rings = [[Vector((-p.x, p.y, p.z)) for p in r] for r in rings]
        ends = [Vector((-p.x, p.y, p.z)) for p in ends]
    vr = [[b.bm.verts.new(p) for p in r] for r in rings]
    ve = [b.bm.verts.new(p) for p in ends]
    rim, top, under = [], [], []
    for j in range(n):
        p, q, r, t = vr[0][j], vr[0][(j + 1) % n], vr[1][(j + 1) % n], vr[1][j]
        rim += [b.bm.faces.new((p, q, r)), b.bm.faces.new((p, r, t))]
        top.append(b.bm.faces.new((ve[0], t, r)))
        under.append(b.bm.faces.new((ve[1], q, p)))
    b._tag(rim, colors[0], bone)
    b._tag(top, colors[1], bone)
    b._tag(under, colors[2], bone)


def boxy(power):
    """Cross-section between an ellipse (2) and a box (large): flat chests and faces instead of tubes."""
    return lambda v: (1 - abs(v) ** power) ** (1.0 / power)


def layer(b, stations, lo, hi, grow, color, ref=None, flare=0.0, lift=0.0, hw=None, cap=0.12, n=12, mirror=False, suffix="",
          profiles=None):
    """A piece of gear over a skin: the skin's own rings between the heights lo and hi (metres), pushed out
    by `grow`. With the dressed sheet `ref` the thickness is read from it where the piece's outline is free
    (2 mm .. 3 cm more than the body; anything else is another piece in the way). flare: extra thickness
    towards the lower edge (a skirt), lift: the upper end is raised (a cap's crown), hw: fixed half width
    (a strip running front to back over the skin). Returns how many thicknesses were read."""
    picked = []
    for i, a in enumerate(stations):
        za = mid(a).z
        if lo <= za <= hi:
            picked.append(dict(a))
        if i + 1 < len(stations):
            c = stations[i + 1]
            zc = mid(c).z
            for z in sorted((z for z in (lo, hi) if min(za, zc) < z < max(za, zc)), reverse=zc < za):
                f = (z - za) / (zc - za)
                picked.append({"T": a["T"].lerp(c["T"], f), "B": a["B"].lerp(c["B"], f), "hw": a["hw"] + (c["hw"] - a["hw"]) * f,
                               "lat": a.get("lat", 0.0) + (c.get("lat", 0.0) - a.get("lat", 0.0)) * f, "bone": a["bone"]})
    read = 0
    for x in picked:
        c = (x["T"] + x["B"]) / 2
        share = (hi - c.z) / max(1e-6, hi - lo)  # 0 at the upper edge, 1 at the lower
        g = grow + flare * share
        d = (x["T"] - c).normalized()
        thick = {"T": g, "B": g, "hw": g}
        if ref:
            got = {"T": ref.first_exit("side", c, d), "B": ref.first_exit("side", c, -d),
                   "hw": ref.first_exit("front", c + Vector((x.get("lat", 0.0), 0, 0)), Vector((1, 0, 0)))}
            body = {"T": (x["T"] - c).length, "B": (x["B"] - c).length, "hw": x["hw"]}
            for key in thick:
                if got[key] is not None and 0.002 <= got[key] - body[key] <= 0.03:
                    thick[key] = got[key] - body[key] + flare * share
                    read += 1
        up = Vector((0, 0, lift * (1 - share)))
        x["T"], x["B"] = x["T"] + d * thick["T"] + up, x["B"] - d * thick["B"] + up
        x["hw"] = hw if hw else x["hw"] + thick["hw"]
    b.skin(picked, color, n=n, cap=cap, mirror=mirror, suffix=suffix, profiles=None if hw else profiles)
    return read


def rags(b, st, count, length, width, color, bone, start=0.0):
    """A ragged hem: wedges of cloth hanging from the ring of one station."""
    c, up = (st["T"] + st["B"]) / 2, (st["T"] - st["B"]) / 2
    for i in range(count):
        a = start + 2 * math.pi * i / count
        out = (up * math.sin(a) + Vector((st["hw"] * math.cos(a), 0, 0)))
        along = (up * math.cos(a) - Vector((st["hw"] * math.sin(a), 0, 0))).normalized()
        p = c + out
        drop = length * (0.7 + 0.6 * b.rng.random())
        pts = [p - along * width + Vector((0, 0, 0.01)), p + along * width + Vector((0, 0, 0.01)), p * 1.0 + out.normalized() * 0.008 - Vector((0, 0, drop)),
               c + out * 0.8 - Vector((0, 0, 0.3 * drop))]
        v = [b.bm.verts.new(q) for q in pts]
        b._tag([b.bm.faces.new(t) for t in ((v[0], v[1], v[2]), (v[1], v[3], v[2]), (v[3], v[0], v[2]), (v[0], v[3], v[1]))], color, bone)


# ---------------------------------------------------------------------------------------------------------
# Goblin

GOBLIN = {name: ga.rgb(h) for name, h in {
    "skin": "9da44c", "skin_light": "b3b661", "skin_dark": "7a8640", "ear_in": "c08a66", "nose": "c79370", "mouth": "4a4a2a",
    "eye": "e2a31c", "pupil": "3a1c0c", "tooth": "e6dcb8", "nail": "b9a769", "cloth": "5d4030", "cloth_dark": "4b3327",
    "leather": "7a4d32", "leather_dark": "5c3a27", "leather_light": "966640", "iron": "8b8c90", "iron_light": "b4b5b9",
    "iron_dark": "5d5f64", "red": "8e3d2e", "red_dark": "742f25", "skirt": "6f5238", "wrap": "8e785a", "wrap_dark": "6f5c44",
}.items()}
GOBLIN_SHEETS = ("concept-art/referencje/ref_humanoid_goblin_b.jpg", "concept-art/referencje/ref_humanoid_goblin_a.jpg")
GOBLIN_X0, GOBLIN_K = 645, 0.0025  # side view: column of the spine, metres per pixel (1.2 m tall)
GOBLIN_COLUMNS = {"b": [(0, 540), (540, 725), (725, 1300), (1400, 2000)], "a": [(0, 540), (540, 725), (725, 1262), (1262, 1700)]}
GOBLIN_BLANK = {"b": [], "a": [(1140, 420, 1262, 560)]}  # the top view's hand under the back view's
GOBLIN_HEAD = ((540, 200), (720, 350))


def goblin(body_ref=None, gear_ref=None, gear=False, ground=695.0):
    b = ga.Builder(7)
    pal = GOBLIN
    k = GOBLIN_K
    sheet = ga.Sheet(GOBLIN_X0, ground, k)
    P = sheet.p
    b.notes = []

    def z(py):
        return (ground - py) * k

    def skin(c, n):
        return pal["skin_light"].lerp(pal["skin"], 0.55) if n.z > 0.55 else pal["skin_dark"] if n.z < -0.45 else pal["skin"]

    # Hips to the top of the head: [px, py, half width, back, front, flags, bone]
    trunk_rows = [
        [645, 536, 50, 36, 36, "", "hips"],
        [645, 505, 58, 46, 46, "tbx", "hips"],
        [643, 478, 58, 48, 50, "tbx", "spine"],
        [642, 450, 55, 50, 50, "tbx", "spine"],
        [650, 400, 54, 47, 45, "tbx", "chest"],
        [656, 362, 58, 33, 31, "tb", "chest"],
        [649, 348, 23, 24, 24, "tbx", "neck"],
        [636, 341, 27, 38, 53, "tb", "head"],
        [634, 332, 32, 42, 56, "tbx", "head"],
        [632, 318, 37, 51, 59, "tbx", "head"],
        [632, 300, 42, 56, 57, "t", "head"],
        [632, 278, 45, 58, 59, "b", "head"],
        [634, 256, 43, 56, 55, "b", "head"],
        [636, 244, 41, 52, 49, "bx", "head"],
        [641, 231, 32, 40, 40, "tbx", "head"],
        [645, 223, 22, 25, 25, "tbx", "head"],
        [646, 219, 10, 12, 12, "", "head"],
    ]
    spacing = {"hips": 12, "spine": 12, "chest": 12, "neck": 8, "head": 7}
    tolerance = {"hips": 2.5, "spine": 2.5, "chest": 2.5, "neck": 2.0, "head": 1.5}
    trunk, report = ga.fit_trunk(trunk_rows, body_ref, sheet, spacing, tolerance)
    b.notes.append(report)
    shapes = {"head": boxy(2.7), "chest": boxy(2.5), "spine": boxy(2.3), "hips": boxy(2.3)}
    b.skin(trunk, skin, n=12, cap=0.35, profiles=shapes)

    # Legs, hip to ankle: [px, py, half width, back, front, flags, bone, sideways]
    leg_rows = [
        [647, 506, 27, 30, 30, "", "leg_upper", 32],
        [645, 545, 25, 27, 28, "x", "leg_upper", 44],
        [641, 592, 19, 20, 20, "tbx", "leg_lower", 54],
        [652, 622, 17, 21, 20, "tbx", "leg_lower", 53],
        [656, 660, 13, 16, 16, "tbx", "leg_lower", 49],
        [657, 678, 12, 15, 15, "", "leg_lower", 50],
    ]
    leg, report = ga.fit_trunk(leg_rows, body_ref, sheet, {"leg_upper": 12, "leg_lower": 10}, {"leg_upper": 2.5, "leg_lower": 2.0})
    b.notes.append("leg " + report)
    b.notes.append(ga.tidy_leg(leg, sheet, "goblin"))
    foot_rows = [
        [676, ground - 14, 13, 9, 13, "", "foot", 50],
        [652, ground - 16, 16, 14, 15, "t", "foot", 52],
        [622, ground - 12, 21, 10, 11, "t", "foot", 55],
        [596, ground - 8, 26, 7, 7, "t", "foot", 58],
        [586, ground - 6, 24, 5, 5, "", "foot", 58],
    ]
    foot, report = ga.fit_trunk(foot_rows, body_ref, sheet, {"foot": 10}, {"foot": 2.0})
    b.notes.append("foot " + report)

    # Arms: [sideways px, py, side-view px, radius up, down, front-back, flags, bone]
    arm_rows = [
        [48, 372, 657, 18, 18, 18, "", "arm_upper"],
        [78, 373, 657, 20, 19, 19, "", "arm_upper"],
        [100, 377, 656, 17, 17, 16, "v", "arm_upper"],
        [128, 380, 655, 15, 15, 14, "v", "arm_lower"],
        [155, 380, 654, 16, 16, 14, "v", "arm_lower"],
        [180, 381, 653, 10, 10, 11, "v", "arm_lower"],
        [192, 380, 652, 8, 8, 15, "", "hand"],
        [208, 379, 651, 8, 7, 20, "", "hand"],
        [222, 379, 651, 6, 6, 19, "", "hand"],
    ]
    arm, report = limb(arm_rows, body_ref, sheet)
    b.notes.append("arm " + report)

    for mirror, s in ((False, "_l"), (True, "_r")):
        b.skin(leg, skin, n=10, cap=0.3, mirror=mirror, suffix=s)
        b.skin(foot, skin, n=8, cap=0.5, mirror=mirror, suffix=s)
        for lat in (40, 57, 74):  # toes
            tube(b, rod([(P(594, ground - 6, lat), 6.0 * k), (P(580, ground - 5, lat + (lat - 57) * 0.25), 5.0 * k)], "foot"), pal["skin"], s, n=5, mirror=mirror, cap=0.7)
        tube(b, arm, skin, s, n=8, mirror=mirror, cap=0.3)
        for off, tip, splay in ((-14, 250, -9), (-5, 258, -3), (4, 256, 3), (13, 246, 9)):  # fingers
            tube(b, rod([(P(651 + off, 379, 218), 5.0 * k), (P(651 + off + splay * 0.5, 380, (218 + tip) / 2), 4.5 * k),
                         (P(651 + off + splay, 382, tip), 3.2 * k)], "hand"), pal["skin"], s, n=4, mirror=mirror, cap=0.6)
        tube(b, rod([(P(640, 384, 196), 5.5 * k), (P(628, 390, 210), 5.0 * k), (P(620, 396, 222), 3.5 * k)], "hand"), pal["skin"], s, n=4, mirror=mirror, cap=0.6)
        # Ears: wide leaves pointing out and back
        ears = {"back": pal["skin"], "rim": pal["skin_light"], "inside": pal["ear_in"], "tip": pal["skin"]}
        b.ear(P(654, 283, 36), P(708, 247, 123), Vector((0.3, -1.0, 0.1)), 26 * k, 12 * k, ears, "ear" + s, mirror=mirror,
              shape=[(0.0, 0.9), (0.15, 1.0), (0.4, 0.78), (0.7, 0.44), (0.9, 0.18), (1.0, 0.05)])

    # Face: seated on the skin by rays from the front
    tree = BVHTree.FromBMesh(b.bm)

    def face(lat, py, out=0.0):
        hit = tree.ray_cast(Vector((lat * k, -2.0, z(py))), Vector((0, 1, 0)))[0]
        return (hit or P(580, py, lat)) + Vector((0, -out * k, 0))

    ctx = {"P": P, "k": k}
    ga.horn(b, ctx, [[594, 272, 0, 8], [580, 288, 0, 11], [565, 302, 0, 11.5], [554, 309, 0, 7.5], [549, 312, 0, 3]], pal["nose"], False, n=6)
    for sign in (1, -1):
        eye = face(sign * 24, 278, 0.0)
        look = Vector((sign * 0.25, -1.0, 0.05))
        b.dome(eye, look, 12.5 * k, 1.5 * k, pal["skin_dark"], "head", n=7, squash=0.75)  # socket
        b.dome(eye + Vector((0, -1.0 * k, 0)), look, 8.5 * k, 3.5 * k, pal["eye"], "head", n=6, squash=0.62, roll=sign * -0.35)
        b.dome(eye + look.normalized() * (3.0 * k) + Vector((-sign * 1.5 * k, 0, 0)), look, 3.0 * k, 2.0 * k, pal["pupil"], "head", n=5)
        # brow: a heavy ridge slanting down to the nose
        tube(b, rod([(face(sign * 6, 274, 2.0), 5.5 * k), (face(sign * 24, 267, 4.5), 7.0 * k), (face(sign * 42, 264, 2.0), 5.0 * k)], "head"),
             pal["skin"], n=5, cap=0.5)
        b.dome(face(sign * 31, 298, -1.0), Vector((sign * 0.5, -1, 0.1)), 13 * k, 5 * k, pal["skin_light"].lerp(pal["skin"], 0.5), "head", n=6)  # cheekbone
        # mouth, tusk
        tube(b, rod([(face(0, 323, 0.5), 3.4 * k), (face(sign * 16, 323, 0.5), 3.2 * k), (face(sign * 29, 319, 0.0), 2.0 * k)], "head"), pal["mouth"], n=4, cap=0.3)
        tube(b, rod([(face(sign * 17, 324, 2.5), 3.8 * k), (face(sign * 18, 314, 4.0), 2.8 * k), (face(sign * 18, 306, 4.5), 1.0 * k)], "head"),
             pal["tooth"], n=5, cap=0.5, flat=Vector((0, -1, 0)))

    b.dome(face(0, 337, -2.0), Vector((0, -1, -0.25)), 15 * k, 6 * k, skin, "head", n=6, squash=0.6)  # chin
    front = lambda py: face(0, py).y  # noqa: E731
    rear = lambda py: tree.ray_cast(Vector((0, 2.0, z(py))), Vector((0, -1, 0)))[0].y  # noqa: E731

    def flap(y, pts, thickness, color, lean=0.0):
        """lean: how far the lower end hangs back towards the legs (metres, + = backwards)."""
        top, low = min(py for _, py in pts), max(py for _, py in pts)
        plate(b, [Vector((lat * k, y + lean * (py - top) / (low - top), z(py))) for lat, py in pts], Vector((0, thickness, 0)), color, "hips")

    if not gear:  # the loincloth of sheet B
        layer(b, trunk, z(503), z(480), 0.007, pal["cloth"], cap=0.05, profiles=shapes)
        flap(front(500) - 0.016, [(-33, 498), (33, 498), (22, 575), (0, 603), (-20, 578)], 0.016, pal["cloth"], 0.03)
        flap(rear(500), [(-33, 498), (33, 498), (20, 578), (0, 600), (-22, 575)], 0.016, pal["cloth_dark"], -0.03)
        b.notes.append("body only: loincloth")
        return b

    read = 0
    # Jerkin, belt, skirt over the torso's rings
    read += layer(b, trunk, z(441), z(352), 0.011, pal["leather"], gear_ref, profiles=shapes)
    for py in (398, 410):  # lacing
        tube(b, rod([(Vector((-0.02, front(py) - 0.012, z(py))), 2.2 * k), (Vector((0.02, front(py) - 0.012, z(py))), 2.2 * k)], "chest"),
             pal["leather_dark"], n=4, cap=0.5)
    read += layer(b, trunk, z(501), z(479), 0.014, pal["leather_dark"], gear_ref, cap=0.05, profiles=shapes)
    read += layer(b, trunk, z(536), z(499), 0.010, pal["skirt"], gear_ref, flare=0.03, cap=0.05, profiles=shapes)
    hem = [x for x in trunk if x["bone"] == "hips"][0]
    hem = dict(hem, hw=hem["hw"] + 0.036, T=hem["T"] + Vector((0, 0.034, 0)), B=hem["B"] - Vector((0, 0.034, 0)))
    rags(b, hem, 11, 0.045, 0.028, pal["skirt"], "hips", start=0.3)
    yb = front(497) - 0.02
    flap(yb, [(-22, 482), (22, 482), (22, 514), (-22, 514)], 0.008, pal["iron"])
    flap(yb - 0.004, [(-13, 489), (13, 489), (13, 507), (-13, 507)], 0.006, pal["leather_dark"])
    flap(front(505) - 0.042, [(-31, 503), (31, 503), (24, 572), (0, 605), (-22, 576)], 0.014, pal["red"], 0.035)
    flap(rear(505) + 0.028, [(-31, 503), (31, 503), (22, 576), (0, 601), (-24, 572)], 0.014, pal["red_dark"], -0.035)
    # Cap: leather crown, iron rim and a strip front to back
    read += layer(b, trunk, z(262), z(215), 0.011, pal["leather"], gear_ref, lift=0.018, cap=0.4, profiles=shapes)
    read += layer(b, trunk, z(264), z(247), 0.019, pal["iron"], gear_ref, cap=0.05, profiles=shapes)
    layer(b, trunk, z(250), z(215), 0.026, pal["iron_light"], lift=0.018, hw=8 * k, cap=0.4, profiles=shapes)
    for mirror, s in ((False, "_l"), (True, "_r")):
        sign = -1 if mirror else 1
        # cheek flaps of the cap
        xs = sign * (max(x["hw"] for x in trunk if x["bone"] == "head") - 0.004)
        plate(b, [Vector((xs, (px - GOBLIN_X0) * k, z(py))) for px, py in ((612, 258), (641, 258), (641, 318), (627, 336), (612, 318))],
              Vector((sign * 0.012, 0, 0)), pal["leather_dark"], "head")
        pauldron(b, P(659, 370, 64), Vector((0.5, 0, 0.87)), 36 * k, 41 * k, 24 * k, (pal["iron"], pal["iron_light"], pal["iron_dark"]),
                 "arm_upper" + s, mirror=mirror)
        bracer = [x for x in arm if 135 * k <= x["c"].x <= 182 * k]
        tube(b, bracer, pal["leather_dark"], s, n=8, mirror=mirror, cap=0.05, grow=4 * k)
        tube(b, bracer[:2], pal["leather_light"], s, n=8, mirror=mirror, cap=0.05, grow=6.5 * k)
        tube(b, bracer[-2:], pal["leather"], s, n=8, mirror=mirror, cap=0.05, grow=5.5 * k)
        read += layer(b, leg, z(656), z(604), 0.008, pal["wrap"], gear_ref, n=10, mirror=mirror, suffix=s, cap=0.05)
        for py in (618, 640):
            layer(b, leg, z(py + 5), z(py - 5), 0.012, pal["wrap_dark"], n=10, mirror=mirror, suffix=s, cap=0.05)
    b.notes.append("gear: %d thicknesses read from the dressed sheet" % read)
    return b


# ---------------------------------------------------------------------------------------------------------

def render(path, objects, head=None):
    """Rows of views like the reference sheet: front, left side, back, game camera (and from above). With
    `head` (z limit, centre) only what is above the limit is drawn, enlarged: the face decides the look."""
    scene = bpy.context.scene
    size = max(max(o.dimensions) for o in objects)
    zoom = 2.6 if head else 1.0
    step = size * 1.12
    views = [Matrix.Identity(4), Matrix.Rotation(math.radians(-90), 4, "Z"), Matrix.Rotation(math.radians(180), 4, "Z"),
             Matrix.Rotation(math.radians(35), 4, "X") @ Matrix.Rotation(math.radians(-35), 4, "Z"),
             Matrix.Rotation(math.radians(90), 4, "X")]
    if head:
        views = [views[0], views[1], Matrix.Rotation(math.radians(-40), 4, "Z"), views[3]]
    for r, o in enumerate(objects):
        for v, m in enumerate(views):
            c = o.copy()
            c.data = o.data.copy()
            bpy.context.collection.objects.link(c)
            centre = Vector((0, 0, size * 0.5))
            if head:
                cut = bmesh.new()
                cut.from_mesh(c.data)
                bmesh.ops.delete(cut, geom=[f for f in cut.faces if f.calc_center_median().z < head[0]], context="FACES")
                cut.to_mesh(c.data)
                cut.free()
                centre = head[1]
            c.matrix_world = Matrix.Translation(((v - (len(views) - 1) / 2) * step, v * 3.0, -r * step)) @ m @ Matrix.Scale(zoom, 4) @ Matrix.Translation(-centre)
        o.hide_render = True
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.42, 0.42, 0.42, 1)
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 2.6
    sun.rotation_euler = (math.radians(55), 0, math.radians(-35))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = step * len(views)
    cam.data.clip_end = 200
    cam.location = (0, -60, -(len(objects) - 1) * step * 0.5)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    scene.render.resolution_x = 2000
    scene.render.resolution_y = int(2000 / len(views) * len(objects))
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = ga.material("Humanoid")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    refs = {}
    if not PLAIN:
        for key, path in zip("ba", GOBLIN_SHEETS):
            refs[key] = animal_ref.Ref(os.path.join(ROOT, path), GOBLIN_X0, GOBLIN_K, order=("front", "side", "back", "top"),
                                       columns=GOBLIN_COLUMNS[key], blank=GOBLIN_BLANK[key])
    ground = refs["b"].views["side"].y1 * 2000.0 / refs["b"].img.shape[1] if refs else 695.0
    objects = []
    for name, gear, key in (("goblin_body", False, "b"), ("goblin", True, "a")):
        builder = goblin(refs.get("b"), refs.get("a"), gear, ground)
        o = builder.finish(name.capitalize(), mat)
        for note in builder.notes:
            print("  " + note)
        tris = np.array([[tuple(o.data.vertices[i].co) for i in p.vertices] for p in o.data.polygons])
        print("%-12s tris: %d  size (m): %.2f x %.2f x %.2f" % (o.name, len(tris), o.dimensions.x, o.dimensions.y, o.dimensions.z))
        objects.append(o)
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True,
                                  export_yup=True, export_colors=True, export_normals=True, export_texcoords=False, export_apply=True)
        if COMPARE and refs:
            ref = refs[key]
            os.makedirs(COMPARE, exist_ok=True)
            views = ("side", "front", "back")
            scores, picture = animal_ref.compare(ref, tris, views)
            lo, hi = ((0, (px - GOBLIN_X0) * GOBLIN_K, (ground - py) * GOBLIN_K) for px, py in GOBLIN_HEAD)
            print("%-12s overlap: %s  mean %.1f%%  head (side view) %.1f%%" % (
                name, "  ".join("%s %.1f%%" % (v, 100 * x) for v, x in scores.items()), 100 * sum(scores.values()) / len(scores),
                100 * animal_ref.region(ref, tris, lo, hi)))
            for view, kind, count, at in animal_ref.worst(ref, tris, views=views):
                print("  worst: %s view, model %s around sheet px %s (%d px)" % (view, kind, at, count))
            animal_ref.save_image(os.path.join(COMPARE, name + "_diff.png"), picture)
    if HEADS:
        render(HEADS, objects, head=((ground - 352) * GOBLIN_K, Vector((0, -0.03, (ground - 280) * GOBLIN_K))))
    elif RENDER:
        render(RENDER, objects)


if __name__ == "__main__":
    main()
