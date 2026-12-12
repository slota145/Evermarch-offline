"""Humanoids with layered gear built from code (D-313, D-315): goblin (ref_humanoid_goblin_a / _b / _c.jpg).

blender -b -P tools/models/gen_humanoids.py -- <out dir> [--only goblin] [--render sheet.png] [--heads heads.png]
        [--compare dir] [--plain]

Same rules as gen_animals.py (whose Builder, Sheet and fit_trunk are used here): flat shaded, colours in the
vertex attribute "Col", no UVs, one material, front looks along -Y, feet on z = 0, T-pose.

A humanoid is a TABLE for humanoid() (see goblin_spec): numbers in pixels of the reference's side view
(sheet scaled to 2000 px width). Three sheets: B = the bare body, A = the same figure dressed (same layout),
C = close-ups (the bare head from the front is used).
1. body (sheet B): hips, torso, neck and head are ONE skin along a path that runs UP the side view; front
   and back points of each ring come from the side silhouette, the half width from the front view (flag x).
   Legs are scanned the same way from hip to ankle, feet run forward. Arms run sideways, which the side view
   cannot describe: `limb` reads their top and bottom from the front view. The hand is a mitten (four
   fingers as one shape, own bone) and a thumb, so that a weapon's grip is one bend;
2. joints: every skin gets a ring just before and after each change of bone (elbow, knee, wrist, neck),
   so a bend has geometry to fold. Faces carry their bone in the face layer "bone";
3. face (sheet C, else B): eyes, tusks and nose are found by their colour; the eyes found in both sheets
   give C's scale. Brow, cheekbones, mouth and chin follow from them;
4. colours: every palette entry is sampled from a box of a sheet (hex = fallback without sheets);
5. gear (sheet A): each piece is named and becomes its own object in the .glb (Body, Loincloth, Cap,
   Jerkin, ...), so sets can be swapped on one body. Kinds: layer (the body's own rings between two
   heights pushed out by a thickness read from sheet A), band (the same over an arm), drape (cloth hanging
   from a ring of the body: folds, ragged hem), plate, pauldron, rod.
Writes <name>.glb with all pieces as separate nodes.
"""
import json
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
import animal_rig  # noqa: E402
import humanoid_clips  # noqa: E402
import humanoid_check  # noqa: E402
import humanoid_pose  # noqa: E402
import humanoid_rig  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "build/humanoids"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""
HEADS = ARGS[ARGS.index("--heads") + 1] if "--heads" in ARGS else ""
COMPARE = ARGS[ARGS.index("--compare") + 1] if "--compare" in ARGS else ""
CHECK = "--check" in ARGS  # the clips in numbers (humanoid_check): limbs cutting into the figure, sliding feet, the hands' grip
POSED = ARGS[ARGS.index("--posed") + 1] if "--posed" in ARGS else ""  # folder: the sets laid over their own sheets, posed like them
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else []
PLAIN = "--plain" in ARGS
NO_TRIM = "--no-trim" in ARGS  # keep every triangle (to see what the trimming costs)
GAME = ARGS[ARGS.index("--game") + 1] if "--game" in ARGS else ""  # also the game's copy: with a skeleton and clips
MOVIE = ARGS[ARGS.index("--movie") + 1] if "--movie" in ARGS else ""  # with --game: every frame of the clips, side and game camera
ANIMS = ARGS[ARGS.index("--anims") + 1] if "--anims" in ARGS else ""  # with --game: contact sheets of the clips
ROOT = ga.ROOT

for _side in ("_l", "_r"):
    ga.BONES += [n + _side for n in ("arm_upper", "arm_lower", "hand", "fingers", "thumb", "leg_upper", "leg_lower", "foot")]
ga.BONES += ["hips"]


class Builder(ga.Builder):
    """Every face also remembers the piece it belongs to (body, cap, jerkin, ...)."""

    def __init__(self, seed):
        super().__init__(seed)
        self.piece = self.bm.faces.layers.int.new("piece")
        self.pieces = ["body"]
        self.now = 0
        self.feature = self.bm.faces.layers.int.new("feature")  # index into FEATURES: what the fragments are judged by
        self.mark = 0
        self.calm = 4e-4
        self.tagged = self.bm.faces.layers.int.new("tagged")  # index into self.tags: pieces of gear judged on their own
        self.tags = [""]
        self.tag_now = 0
        self.ride = self.bm.faces.layers.float.new("ride")  # share of its limb's turn a plate follows (0 = all of it)
        self.ride_now = 0.0

    def part(self, name):
        if name not in self.pieces:
            self.pieces.append(name)
        self.now = self.pieces.index(name)

    def _tag(self, faces, color, bone, paint=0):
        super()._tag(faces, color, bone, paint)
        for f in faces:
            f[self.piece] = self.now
            f[self.feature] = self.mark
            f[self.tagged] = self.tag_now
            f[self.ride] = self.ride_now


FEATURES = ["", "eye", "nose", "tusk", "mouth", "brow", "rim"]
# A fragment passes when its mask overlaps the reference's by at least this much (intersection over union).
# Small fragments lose a lot to one pixel of offset, so their bars are lower; the face's side profile is a big
# clean outline and must be nearly exact.
# "brow" is the shadow under the brow ridge; "eye_clear" is the share of the eye that lies clear of that shadow
# (an eye must sit under its brow, not on it).
PASS = {"eye": 0.60, "nose": 0.75, "tusk": 0.55, "mouth": 0.45, "brow": 0.45, "eye_clear": 0.90, "profile": 0.93, "look": 0.70}


def mid(st):
    return (st["T"] + st["B"]) / 2 + Vector((st.get("lat", 0.0), 0, 0))


def blend(a, b, f):
    """A ring between two rings (skin stations or tube rings)."""
    out = dict(a)
    for key, va in a.items():
        vb = b.get(key)
        if isinstance(va, Vector):
            out[key] = va.lerp(vb, f)
        elif isinstance(va, float) and isinstance(vb, float):
            out[key] = va + (vb - va) * f
    return out


def joints(st, gap, centre=mid):
    """Rings `gap` metres before and after every change of bone: a joint needs geometry on both sides."""
    out = [st[0]]
    for i in range(1, len(st)):
        a, x = st[i - 1], st[i]
        if x["bone"] == a["bone"]:
            out.append(x)
            continue
        d = (centre(x) - centre(a)).length
        if d > 1.6 * gap:
            out.append(blend(a, x, 1 - gap / d))
        out.append(x)
        if i + 1 < len(st) and st[i + 1]["bone"] == x["bone"]:
            d = (centre(st[i + 1]) - centre(x)).length
            if d > 1.6 * gap:
                out.append(blend(x, st[i + 1], gap / d))
    return out


def boxy(power):
    """Cross-section between an ellipse (2) and a box (large): flat chests and faces instead of tubes."""
    return lambda v: (1 - abs(v) ** power) ** (1.0 / power)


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
            if not x.get("read") and "v" in x["flags"]:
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
    """[(centre, radius)] -> rings for `tube` (thumbs, tusks, brows)."""
    return [{"c": c, "ru": r, "rd": r, "ry": r, "bone": bone} for c, r in points]


def plate(b, pts, thickness, color, bone):
    """A flat stiff piece (strap, buckle): a convex outline pushed out by the vector `thickness`."""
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


def pauldron(b, centre, axis, along, across, height, colors, bone, mirror=False, n=6):
    """A shoulder plate: an angular outline with a raised rim, facets rising to a low ridge point.
    colors: (rim, facets, crown, underside); `along` x `across` wide (across = front-back)."""
    axis = axis.normalized()
    f = Vector((0, -1, 0))
    s = f.cross(axis).normalized()
    levels = ((1.0, -0.16), (1.0, 0.10), (0.84, 0.20), (0.5, 0.78))  # lip, rim outer, rim inner, facet ring
    rings = [[centre + s * (along * share * math.cos(2 * math.pi * (j + 0.5) / n)) + f * (across * share * math.sin(2 * math.pi * (j + 0.5) / n))
              + axis * (height * lift) for j in range(n)] for share, lift in levels]
    ends = [centre + axis * height, centre - axis * (0.16 * height)]
    if mirror:
        rings = [[Vector((-p.x, p.y, p.z)) for p in r] for r in rings]
        ends = [Vector((-p.x, p.y, p.z)) for p in ends]
    vr = [[b.bm.verts.new(p) for p in r] for r in rings]
    ve = [b.bm.verts.new(p) for p in ends]
    groups = [[], [], [], []]
    for j in range(n):
        for level, group in ((0, 0), (1, 0), (2, 1)):
            p, q, r, t = vr[level][j], vr[level][(j + 1) % n], vr[level + 1][(j + 1) % n], vr[level + 1][j]
            groups[group] += [b.bm.faces.new((p, q, r)), b.bm.faces.new((p, r, t))]
        groups[2].append(b.bm.faces.new((ve[0], vr[3][j], vr[3][(j + 1) % n])))
        groups[3].append(b.bm.faces.new((ve[1], vr[0][(j + 1) % n], vr[0][j])))
    for group, color in zip(groups, colors):
        b._tag(group, color, bone)


def cut(stations, height):
    """The ring of a skin at a height (metres), between the two stations around it."""
    for a, c in zip(stations, stations[1:]):
        za, zc = mid(a).z, mid(c).z
        if min(za, zc) <= height <= max(za, zc) and za != zc:
            x = blend(a, c, (height - za) / (zc - za))
            x.setdefault("lat", 0.0)
            return x
    return dict(min(stations, key=lambda x: abs(mid(x).z - height)))


def layer(b, stations, lo, hi, grow, color, ref=None, flare=0.0, lift=0.0, hw=None, cap=0.12, n=12, mirror=False, suffix="",
          profiles=None):
    """A piece of gear over a skin: the skin's own rings between the heights lo and hi (metres), pushed out
    by `grow`. With the dressed sheet `ref` the thickness is read from it where the piece's outline is free
    (2 mm .. 3 cm more than the body; anything else is another piece in the way). flare: extra thickness
    towards the lower edge, lift: the upper end is raised (a cap's crown), hw: fixed half width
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
                x = blend(a, c, (z - za) / (zc - za))
                x.setdefault("lat", 0.0)
                picked.append(x)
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


def ring_points(st, angles, profile, grow):
    """Points of a station's ring and their outward directions; angle 90 = the back, -90 = the front."""
    c, up = (st["T"] + st["B"]) / 2, (st["T"] - st["B"]) / 2
    out = []
    for a in angles:
        v, w = math.sin(math.radians(a)), math.cos(math.radians(a))
        if profile and abs(v) < 0.999:
            w = math.copysign(profile(v), w)
        p = c + up.normalized() * ((up.length + grow) * v) + Vector(((st["hw"] + grow) * w + st.get("lat", 0.0), 0, 0))
        d = Vector(((p - c).x / max(1e-6, st["hw"]), (p - c).y / max(1e-6, up.length), 0))  # the ellipse's normal
        out.append((p, d.normalized()))
    return out


def drape(b, tops, lengths, colors, bone, rows=3, flare=0.0, wave=0.0, lean=0.0, thick=0.007, ring=False, hem=None, bow=0.0, oval=1.0,
          hem_size=None, edge=None):
    """Cloth hanging from a line on the body: tops = [(point, outward direction)] along its upper edge,
    lengths = how far each column hangs (uneven lengths are the ragged hem). Columns swing out and in by
    `wave` (folds, growing towards the hem), flare pushes the hem out (a skirt), lean pulls it in towards the
    legs. A closed shell with an inner side, so it has a back from every view. colors: (ridge, valley).
    hem: the lowest row's colour (a trim), hem_size its share of the length; edge: the colour of the two end
    columns (the trim of an opening). bow: the flare comes early (a mantle lying on the shoulders); oval: share
    of the flare that goes to the front and back (a mantle reaches further over the shoulders than over the chest)."""
    cols = len(tops)
    outer, inner = [], []
    for i, ((p, d), length) in enumerate(zip(tops, lengths)):
        fold = wave if i % 2 else -wave
        oc, ic = [], []
        wide = flare * (1.0 - (1.0 - oval) * abs(d.y))
        for j in range(rows + 1):
            t = j / rows if hem is None or hem_size is None else 1.0 if j == rows else j / (rows - 1) * (1.0 - hem_size)
            q = p + d * ((wide * (t ** (1.0 / (1.0 + bow))) + (fold - lean) * t)) - Vector((0, 0, length * t))
            oc.append(b.bm.verts.new(q))
            ic.append(b.bm.verts.new(q - d * (thick * (1 - 0.6 * t))))
        outer.append(oc)
        inner.append(ic)
    groups = [[], [], [], []]
    for i in range(cols if ring else cols - 1):
        k = (i + 1) % cols
        ends = edge is not None and not ring and i in (0, cols - 2)
        for j in range(rows):
            g = groups[2] if hem is not None and j == rows - 1 else groups[3] if ends else groups[i % 2]
            g += [b.bm.faces.new((outer[i][j], outer[k][j], outer[k][j + 1])), b.bm.faces.new((outer[i][j], outer[k][j + 1], outer[i][j + 1])),
                  b.bm.faces.new((inner[i][j], inner[k][j + 1], inner[k][j])), b.bm.faces.new((inner[i][j], inner[i][j + 1], inner[k][j + 1]))]
        for j in (0, rows):
            g = groups[2] if hem is not None and j == rows else groups[i % 2]
            g += [b.bm.faces.new((outer[i][j], inner[i][j], inner[k][j])), b.bm.faces.new((outer[i][j], inner[k][j], outer[k][j]))]
    if not ring:
        for i in (0, cols - 1):
            for j in range(rows):
                groups[0] += [b.bm.faces.new((outer[i][j], outer[i][j + 1], inner[i][j + 1])), b.bm.faces.new((outer[i][j], inner[i][j + 1], inner[i][j]))]
    b._tag(groups[0], colors[0], bone)
    b._tag(groups[1], colors[1], bone)
    if groups[2]:
        b._tag(groups[2], hem, bone)
    if groups[3]:
        b._tag(groups[3], edge, bone)


def cowl(b, stations, levels, cols, color, profile_of, centre=90.0, tip=None, sink=0.004, mirror=False):
    """A shell over part of a skin's rings: hair, an open-faced helmet, a hood. levels = [(height in metres,
    half arc in degrees, thickness in metres)] from the lowest up: at each height the shell covers the ring
    from `centre` (90 = the back) that far to both sides (180 = all round). tip: the crown is closed by a
    point that much above the last ring. The inner side lies `sink` under the skin, so nothing shows through."""
    outer, inner, bones = [], [], []
    for height, half, grow in levels:
        st = cut(stations, height)
        angles = [centre - half + 2 * half * i / (cols - 1) for i in range(cols)]
        shape = profile_of.get(st["bone"]) if profile_of else None
        outer.append([b.bm.verts.new(p) for p, _ in ring_points(st, angles, shape, grow)])
        inner.append([b.bm.verts.new(p) for p, _ in ring_points(st, angles, shape, -sink)])
        bones.append(st["bone"])
    last = cut(stations, levels[-1][0])
    for i in range(len(levels) - 1):
        faces = []
        for j in range(cols - 1):
            for ring, flip in ((outer, False), (inner, True)):
                quad = [ring[i][j], ring[i][j + 1], ring[i + 1][j + 1], ring[i + 1][j]]
                quad = quad[::-1] if flip else quad
                faces += [b.bm.faces.new((quad[0], quad[1], quad[2])), b.bm.faces.new((quad[0], quad[2], quad[3]))]
        for j in (0, cols - 1):  # the two ends of the arc
            faces += [b.bm.faces.new((outer[i][j], inner[i][j], inner[i + 1][j])), b.bm.faces.new((outer[i][j], inner[i + 1][j], outer[i + 1][j]))]
        b._tag(faces, color, bones[i])
    faces = []
    for j in range(cols - 1):
        faces += [b.bm.faces.new((outer[0][j], inner[0][j], inner[0][j + 1])), b.bm.faces.new((outer[0][j], inner[0][j + 1], outer[0][j + 1]))]
        if tip is None:
            faces += [b.bm.faces.new((outer[-1][j], inner[-1][j + 1], inner[-1][j])), b.bm.faces.new((outer[-1][j], outer[-1][j + 1], inner[-1][j + 1]))]
    if tip is not None:
        c = mid(last)
        top, low = b.bm.verts.new(c + Vector((0, 0, tip))), b.bm.verts.new(c - Vector((0, 0, sink)))
        for j in range(cols - 1):
            faces += [b.bm.faces.new((top, outer[-1][j], outer[-1][j + 1])), b.bm.faces.new((low, inner[-1][j + 1], inner[-1][j]))]
        faces += [b.bm.faces.new((top, low, outer[-1][0])), b.bm.faces.new((low, inner[-1][0], outer[-1][0])),
                  b.bm.faces.new((top, outer[-1][-1], low)), b.bm.faces.new((low, outer[-1][-1], inner[-1][-1]))]
    b._tag(faces, color, bones[-1])


def shell(b, levels, arc, cols, thick, color, bone, mirror=False):
    """A curved plate over a limb that runs sideways (a shoulder plate, a lame): levels = [(centre, radius up,
    radius front-back)] along the limb, the plate covers the arc (from, to) in degrees around it: 0 = the
    front, 90 = the top, 180 = the back. Open underneath, `thick` deep, closed all round."""
    outer, inner = [], []
    for c, ru, rf in levels:
        ring_o, ring_i = [], []
        for j in range(cols):
            a = math.radians(arc[0] + (arc[1] - arc[0]) * j / (cols - 1))
            d = Vector((0, -math.cos(a), math.sin(a)))
            for ring, cut_ in ((ring_o, 0.0), (ring_i, thick)):
                q = c + Vector((0, d.y * (rf - cut_), d.z * (ru - cut_)))
                ring.append(b.bm.verts.new(Vector((-q.x, q.y, q.z)) if mirror else q))
        outer.append(ring_o)
        inner.append(ring_i)
    faces = []
    n = len(levels)
    for i in range(n - 1):
        for j in range(cols - 1):
            for ring, flip in ((outer, False), (inner, True)):
                quad = [ring[i][j], ring[i][j + 1], ring[i + 1][j + 1], ring[i + 1][j]]
                quad = quad[::-1] if flip else quad
                faces += [b.bm.faces.new((quad[0], quad[1], quad[2])), b.bm.faces.new((quad[0], quad[2], quad[3]))]
        for j in (0, cols - 1):
            faces += [b.bm.faces.new((outer[i][j], inner[i][j], inner[i + 1][j])), b.bm.faces.new((outer[i][j], inner[i + 1][j], outer[i + 1][j]))]
    for i in (0, n - 1):
        for j in range(cols - 1):
            faces += [b.bm.faces.new((outer[i][j], inner[i][j], inner[i][j + 1])), b.bm.faces.new((outer[i][j], inner[i][j + 1], outer[i][j + 1]))]
    b._tag(faces, color, bone)


def carved(b, front, side, z_top, z_low, y_back, colors, bones, tree, cols=12, power=2.3, tol=0.004, margin=0.012,
           opening=None, split=None, thick=0.008, dense=64, clear=-1.0, x_mid=0.0, mirror=False, hem=0.0, trim=0.02, most=1.35,
           paint=None, gain=0.85, bands=0, keep_edge=False):
    """A piece taken from its two drawings: front and side are masks of the piece drawn alone (each at its own
    scale, the side one looking left). For every height the front drawing gives the width and the side one the
    reach to the front and to the back, pixel by pixel; of the dense rings only those stay that the outline
    needs (the rest lie within `tol` metres of a straight line between their neighbours). The piece stands
    between z_top and z_low with its rearmost point at y_back, and never comes nearer than `margin` to what
    `tree` holds (the head). opening: (z from, z to, half width) cut out of the front (a face looks out);
    there the shell gets an inside. clear: only above this z does the piece make room (below a hood lies on the
    shoulders, and outstretched arms are no reason to widen it). x_mid, mirror: the piece stands beside the
    middle line (a boot), on the figure's left or right. hem: height of the lowest band (it takes the edge's
    colour: a hem, a sole). most: how far a ring may grow to make room.
    paint: (front pixels, side pixels) of the two drawings: every outside face takes the colour drawn where it
    lies (`gain` of the way from its plain colour); bands: up to this many more rings where the drawn colour
    changes with height (a brim, a cuff, a sole); keep_edge: the edge keeps its plain colour. colors: (outside, edge, inside); bones: (upper, lower), split at z `split`."""
    height = z_top - z_low

    def spans(mask):
        any_ = mask.any(axis=1)
        first = np.where(any_, mask.argmax(axis=1), np.nan).astype(float)
        last = np.where(any_, mask.shape[1] - 1 - mask[:, ::-1].argmax(axis=1), np.nan).astype(float)
        rows = np.arange(len(first))
        ok = np.isfinite(first)
        return np.interp(rows, rows[ok], first[ok]), np.interp(rows, rows[ok], last[ok])

    (ff, fl), (sf, sl) = spans(front), spans(side)
    kf, ks = height / front.shape[0], height / side.shape[0]
    levels = []
    for i in range(dense + 1):
        t = i / dense
        rf, rs = min(front.shape[0] - 1, int(t * front.shape[0])), min(side.shape[0] - 1, int(t * side.shape[0]))
        levels.append((t, (fl[rf] - ff[rf] + 1) / 2 * kf, y_back - (side.shape[1] - 1 - sf[rs]) * ks, y_back - (side.shape[1] - 1 - sl[rs]) * ks))
    keep = [0, dense] + ([dense - max(1, int(round(dense * hem / height)))] if hem else [])
    if opening:  # rings at the opening's ends and a trim's width above it, so the trim is an even band
        keep += [max(1, min(dense - 1, int(round((z_top - zz) / height * dense)))) for zz in (opening[0] + trim, opening[0], opening[1])]
    if paint and bands:  # a ring where the side drawing changes colour from one height to the next
        rows = []
        for i in range(dense + 1):
            r = min(side.shape[0] - 1, int(i / dense * side.shape[0]))
            px = paint[1][r][side[r]]
            light = px.sum(axis=1)
            rows.append(px[light >= np.quantile(light, 0.25)].mean(axis=0) if len(px) else np.zeros(3))
        jump = [(float(np.abs(rows[i + 1] - rows[i - 1]).sum()), i) for i in range(2, dense - 1)]
        for _ in range(bands):
            strength, i = max(jump)
            if strength < 0.12:
                break
            keep.append(i)
            jump = [(0.0, j) if abs(j - i) < 2 else (v, j) for v, j in jump]
    sx = -1.0 if mirror else 1.0

    def worst(i0, i1):  # the level between two kept ones that a straight line misses most
        out = (0.0, None)
        for i in range(i0 + 1, i1):
            u = (levels[i][0] - levels[i0][0]) / (levels[i1][0] - levels[i0][0])
            miss = max(abs(levels[i][c] - (levels[i0][c] + (levels[i1][c] - levels[i0][c]) * u)) for c in (1, 2, 3))
            out = max(out, (miss, i), key=lambda q: q[0])
        return out
    while True:
        keep = sorted(set(keep))
        miss, i = max((worst(a, c) for a, c in zip(keep, keep[1:])), key=lambda q: q[0])
        if i is None or miss < tol:
            break
        keep.append(i)
    rings, mids = [], []
    for i in keep:
        t, a, yf, yb = levels[i]
        zz, cy, d = z_top - t * height, (yf + yb) / 2, (yb - yf) / 2
        ring = []
        axis = Vector((x_mid, cy, zz))

        def at(ang):
            cx, sy = math.cos(ang), math.sin(ang)
            return Vector((x_mid + a * math.copysign(abs(cx) ** (2 / power), cx), cy + d * math.copysign(abs(sy) ** (2 / power), sy), zz))
        for j in range(cols):
            ang = -math.pi / 2 + 2 * math.pi * j / cols
            p = at(ang)
            grow = 1.0
            for part in (-0.5, -0.25, 0.0, 0.25, 0.5):  # the head keeps its room, an ear between two corners too
                out = at(ang + part * 2 * math.pi / cols) - axis
                faces_out = opening and opening[1] <= zz <= opening[0] and out.y < 0 and abs(out.x) < 1.6 * opening[2]  # the nose is no reason
                if tree and out.length > 1e-6 and zz > clear and not faces_out:
                    hit = tree.ray_cast(axis + out.normalized() * max(2 * out.length, out.length + 0.06), -out.normalized())[0]  # not past a neighbour (the other leg)
                    if hit:
                        grow = max(grow, min(most, ((hit - axis).length + margin) / out.length))
            q = axis + (p - axis) * grow
            ring.append(Vector((sx * q.x, q.y, q.z)))
        rings.append(ring)
        mids.append((cy, zz))
    for _ in range(1 if tree else 0):  # the flat faces between the rings keep clear of the body too, not only their corners
        push = {}
        for i in range(len(rings) - 1):
            for j in range(cols):
                j1 = (j + 1) % cols
                c = (rings[i][j] + rings[i][j1] + rings[i + 1][j1] + rings[i + 1][j]) / 4
                axis = Vector((sx * x_mid, (mids[i][0] + mids[i + 1][0]) / 2, c.z))
                out = c - axis
                if c.z <= clear or out.length < 1e-6 or (opening and opening[1] <= c.z <= opening[0] and out.y < 0 and abs(out.x) < 1.6 * opening[2]):
                    continue
                hit = tree.ray_cast(axis + out.normalized() * (out.length + 0.03), -out.normalized(), 0.03 + margin)[0]  # only what pokes through
                if hit:
                    f = min(1.3, ((hit - axis).length + margin) / out.length)
                    for key in ((i, j), (i, j1), (i + 1, j1), (i + 1, j)):
                        push[key] = max(push.get(key, 1.0), f)
        for (i, j), f in push.items():
            centre = Vector((sx * x_mid, mids[i][0], mids[i][1]))
            rings[i][j] = centre + (rings[i][j] - centre) * f
    verts = [[b.bm.verts.new(p) for p in ring] for ring in rings]
    inner = [[b.bm.verts.new(p - (p - Vector((sx * x_mid, cy, zz))).normalized() * thick) for p in ring] for ring, (cy, zz) in zip(rings, mids)]
    cut = set()
    if opening:
        for i in range(len(rings) - 1):
            for j in range(cols):
                c = (rings[i][j] + rings[i][(j + 1) % cols] + rings[i + 1][j] + rings[i + 1][(j + 1) % cols]) / 4
                if opening[1] <= c.z <= opening[0] and abs(c.x - sx * x_mid) < opening[2] and c.y < (mids[i][0] + mids[i + 1][0]) / 2:
                    cut.add((i, j))
    groups = {}

    def drawn(mid, toward, wide, tall):  # the colour the drawings show where an outside face lies
        t = (z_top - mid.z) / height
        if toward.y < 0 and abs(toward.y) > 0.8 * abs(toward.x):  # it faces the viewer of the front drawing
            row = int(t * front.shape[0])
            rr = min(front.shape[0] - 1, max(0, row))
            return humanoid_pose.sample(paint[0], front, row, (ff[rr] + fl[rr]) / 2 + (mid.x - sx * x_mid) / kf, max(2, int(wide / kf / 3)), max(1, int(tall / kf * 0.35)))
        return humanoid_pose.sample(paint[1], side, int(t * side.shape[0]), side.shape[1] - 1 - (y_back - mid.y) / ks, max(2, int(wide / ks / 3)), max(1, int(tall / ks * 0.35)), inset=0.18)

    def add(quad, color, bone, toward, outside=False):  # a quad as two triangles that face `toward`
        normal = (quad[1].co - quad[0].co).cross(quad[2].co - quad[0].co) + (quad[2].co - quad[0].co).cross(quad[3].co - quad[0].co)
        if normal.dot(toward) < 0:
            quad = quad[::-1]
        faces = [b.bm.faces.new((quad[0], quad[1], quad[2])), b.bm.faces.new((quad[0], quad[2], quad[3]))]
        if paint and outside and not (keep_edge and color is colors[1]):
            mid = sum((v.co for v in quad), Vector()) / 4
            zs = [v.co.z for v in quad]
            got = drawn(mid, toward, max((quad[0].co - quad[1].co).length, (quad[2].co - quad[3].co).length, (quad[1].co - quad[2].co).length * 0.5), max(zs) - min(zs))
            if got is not None:
                plain = Vector(color[:3])
                shade = plain + (Vector([float(c) for c in got]) - plain) * gain
                b._tag(faces, type(color)(list(shade) + list(color[3:])), bone)
                return
        groups.setdefault((colors.index(color), bone), []).extend(faces)
    n = len(rings)
    for i in range(n - 1):
        bone = bones[0] if split is None or (mids[i][1] + mids[i + 1][1]) / 2 > split else bones[1]
        axis = Vector((sx * x_mid, (mids[i][0] + mids[i + 1][0]) / 2, (mids[i][1] + mids[i + 1][1]) / 2))
        for j in range(cols):
            if (i, j) in cut:
                continue
            j1 = (j + 1) % cols
            mid_q = (rings[i][j] + rings[i][j1] + rings[i + 1][j1] + rings[i + 1][j]) / 4
            sides = (((i, j), (i, j1), (i - 1, j)), ((i + 1, j), (i + 1, j1), (i + 1, j)), ((i, j1), (i + 1, j1), (i, j1)), ((i, j), (i + 1, j), (i, (j - 1) % cols)))
            edge = i == n - 2 or any(other in cut for _, _, other in sides)
            add((verts[i][j], verts[i][j1], verts[i + 1][j1], verts[i + 1][j]), colors[1] if edge else colors[0], bone, mid_q - axis, outside=True)
            if opening and mids[i + 1][1] <= opening[0]:  # seen from inside through the opening and from below
                add((inner[i][j], inner[i][j1], inner[i + 1][j1], inner[i + 1][j]), colors[2], bone, axis - mid_q)
                for (ia, ja), (ib, jb), other in sides:  # the shell's thickness where it ends
                    if other in cut or (other[0] == i + 1 and i + 1 == n - 1):
                        add((verts[ia][ja], verts[ib][jb], inner[ib][jb], inner[ia][ja]), colors[1], bone, (rings[ia][ja] + rings[ib][jb]) / 2 - mid_q)
    top = b.bm.verts.new(Vector((sx * x_mid, mids[0][0], rings[0][0].z)))
    cap = [b.bm.faces.new((top, verts[0][j], verts[0][(j + 1) % cols]) if not mirror else (top, verts[0][(j + 1) % cols], verts[0][j])) for j in range(cols)]
    groups.setdefault((0, bones[0]), []).extend(cap)
    for (ci, bone), faces in groups.items():
        b._tag(faces, colors[ci], bone)
    return len(keep)


# ---------------------------------------------------------------------------------------------------------
# Measuring the sheets

def palette(spec, refs):
    """name -> colour. Entries: hex | (hex, sheet key, box) sampled from that sheet | ("=name", factor)."""
    pal, lines = {}, []
    for name, entry in spec["pal"].items():
        if isinstance(entry, str):
            pal[name] = ga.rgb(entry)
        elif not entry[0].startswith("="):
            got = refs[entry[1]].colour(entry[2]) if entry[1] in refs else None
            pal[name] = Vector(got) if got else ga.rgb(entry[0])
            if got:
                lines.append("%s %02x%02x%02x" % ((name,) + tuple(int(round(255 * v)) for v in got)))
    for name, entry in spec["pal"].items():
        if not isinstance(entry, str) and entry[0].startswith("="):
            pal[name] = Vector([min(1.0, v * entry[1]) for v in pal[entry[0][1:]]])
    return pal, "colours from the sheets: " + (", ".join(lines) or "none (hand palette)")


def ellipse(g):
    """A colour patch (animal_ref.blobs) as an ellipse: (half long axis, half short axis, tilt of the long
    axis in the picture, radians, y down). From the patch's second moments, so a slanted eye stays slim."""
    n = sx = sy = sxx = syy = sxy = 0.0
    for y, left, right in g["rows"]:
        w = right - left
        c = (left + right) / 2
        n, sx, sy = n + w, sx + w * c, sy + w * y
        sxx, syy, sxy = sxx + w * (c * c + w * w / 12.0), syy + w * y * y, sxy + w * c * y
    mx, my = sx / n, sy / n
    val, vec = np.linalg.eigh(np.array([[sxx / n - mx * mx, sxy / n - mx * my], [sxy / n - mx * my, syy / n - my * my + 1 / 12.0]]))
    tilt = math.atan2(vec[1, 1], vec[0, 1])
    return 2 * math.sqrt(val[1]), 2 * math.sqrt(max(val[0], 1e-9)), (tilt + math.pi / 2) % math.pi - math.pi / 2


def human_features(img, eyes, dark=(0.45, 0.5, 0.14)):
    """A human's features on the close-up, found around the eyes' known middles (px of the 2000 px wide sheet):
    the eyes (lash line and iris), the brows and the mouth's line are what is dark there; the windows are
    shares of the distance between the eyes. dark: (eye, brow: brightest channel below this; mouth: this much
    darker than the skin around). Returns the judge's context: box, eyes, brows, mouth."""
    f = img.shape[1] / 2000.0
    (ax, ay), (bx, by) = eyes
    d, mx, my = bx - ax, (ax + bx) / 2, (ay + by) / 2
    top = img[:, :, :3].max(axis=2)

    def window(cx, cy, left, right, up, down):
        return (slice(int((cy + up * d) * f), int((cy + down * d) * f)), slice(int((cx + left * d) * f), int((cx + right * d) * f)))

    def blob(mask, win):  # rows of a mask as the judge reads them, in px of the 2000 px wide sheet
        ys, xs = np.where(mask)
        if not len(ys):
            return None
        y0, x0 = win[0].start, win[1].start
        rows = [((y + y0) / f, (xs[ys == y].min() + x0) / f, (xs[ys == y].max() + 1 + x0) / f) for y in np.unique(ys)]
        return {"rows": rows, "x": (xs.mean() + x0) / f, "y": (ys.mean() + y0) / f, "x0": (xs.min() + x0) / f, "x1": (xs.max() + 1 + x0) / f,
                "y0": (ys.min() + y0) / f, "y1": (ys.max() + 1 + y0) / f}

    found, brows = [], []
    for ex, ey in eyes:
        win = window(ex, ey, -0.34, 0.34, -0.1, 0.12)
        found.append(blob(top[win] < dark[0], win))
        win = window(ex, ey, -0.45, 0.45, -0.42, -0.17)
        m = top[win] < dark[1]
        runs = [[]]
        for x in range(m.shape[1]):  # the brow is the longest unbroken run of dark columns (hair at the temple is another)
            col = np.where(m[:, x])[0]
            if len(col):
                runs[-1].append((int(x + win[1].start), int(col.min() + win[0].start), int(col.max() + 1 + win[0].start)))
            elif runs[-1]:
                runs.append([])
        brows.append(max(runs, key=len))
    win = window(mx, my, -0.4, 0.4, 0.78, 1.15)
    part = top[win]
    line = part < np.median(part) - dark[2]
    row = int(np.argmax(line.sum(axis=1)))
    line[:max(0, row - int(4 * f))] = False
    line[row + int(5 * f):] = False
    return {"box": (mx - 1.15 * d, my - 1.3 * d, mx + 1.15 * d, my + 1.75 * d), "eyes": [g for g in found if g], "brows": brows,
            "mouth": [g for g in [blob(line, win)] if g], "tusks": None, "nose": None, "brow_alone": True}


def measure_face(spec, refs, sheet, images):
    """Eyes, tusks and nose as the sheets paint them, in metres: {"eye": (sideways, z, half width, half
    height), "tusk": (sideways, z of the base, z of the tip, radius), "nose": (half width, z of the bridge,
    z of the tip), "tip": (px, py) of the nose's tip in the side view}. The hand numbers of the table hold
    for whatever cannot be found. Sheet C is drawn larger: the eyes found in both sheets give its scale."""
    k, face = sheet.k, spec["face"]
    z = lambda py: (sheet.ground - py) * k  # noqa: E731
    lat, py, a, bh = face["eye"]
    out = {"eye": (lat * k, z(py), a * k, bh * k)}
    lat, base, tip, r = face["tusk"]
    out["tusk"] = (lat * k, z(base), z(tip), r * k)
    hw, top, low = face["nose"]
    out["nose"] = (hw * k, z(top), z(low))
    out["tip"] = face["tip"]
    out["eye_tilt"] = (face["slant"], -face["slant"])
    out["profile"] = sorted((z(py), (px - spec["sheet"][0]) * k) for py, px in face["profile"])  # (z, y of the face's front line)
    out["nose_rows"] = None
    out["mouth_half"] = 1.75 * out["tusk"][0]
    ref = refs.get("b")
    if not ref:
        return out, "face: hand numbers"
    if "pupil" in face:
        out["pupil"] = tuple(v * k for v in face["pupil"])
    if face.get("by_hand"):  # features too small to find by colour (a human's eyes): only the side outline is read
        big = images.get("c")
        if big is not None and "c_eyes" in face:  # where the close-up's eyes are: the face is painted from it
            (ax, ay), (bx, by) = face["c_eyes"]
            out["judge"] = {"img": big, "origin": ((ax + bx) / 2, (ay + by) / 2), "s": 2 * out["eye"][0] / (bx - ax), "zero": out["eye"][1]}
            out["judge"].update(human_features(big, face["c_eyes"], face.get("c_dark", (0.45, 0.5, 0.14))))
        return out, "face: hand numbers, %s read from sheet B" % ", ".join(outline_of(spec, ref, sheet, out, z))
    found = []
    view = ref.views["front"]
    x0, y0 = ref.at("front", (0.0, 0.0, 0.0))
    scale = ref.img.shape[1] / 2000.0  # sheet pixels per pixel of the 2000 px wide sheet

    def pair(img, box, key, least):
        got = [g for g in animal_ref.blobs(img, box, face["rgb"][key], face["tol"][key], least)][:2]
        if len(got) == 2 and abs(got[0]["y"] - got[1]["y"]) < 0.3 * abs(got[0]["x"] - got[1]["x"]):
            return sorted(got, key=lambda g: g["x"])
        return None

    eyes = pair(ref.img, face["box_b"], "eye", 6)
    if not eyes:
        return out, "face: eyes not found on sheet B, hand numbers"
    middle = ((eyes[0]["x"] + eyes[1]["x"]) / 2, (eyes[0]["y"] + eyes[1]["y"]) / 2)
    m = view.mpp * scale  # metres per pixel of the 2000 px wide sheet B
    img, box, s, origin, name = ref.img, face["box_b"], m, middle, "B"
    zero = (y0 / scale - middle[1]) * m  # the eyes' height in metres
    big = images.get("c")
    if big is not None:
        eyes_c = pair(big, face["box_c"], "eye", 12)
        if eyes_c:
            s = (eyes[1]["x"] - eyes[0]["x"]) * m / (eyes_c[1]["x"] - eyes_c[0]["x"])
            img, box, origin, name, eyes = big, face["box_c"], ((eyes_c[0]["x"] + eyes_c[1]["x"]) / 2, (eyes_c[0]["y"] + eyes_c[1]["y"]) / 2), "C", eyes_c
    up = lambda y: zero - (y - origin[1]) * s  # noqa: E731
    axes = [ellipse(g) for g in eyes]  # (half long axis, half short axis, tilt) of each eye's patch
    out["eye"] = ((eyes[1]["x"] - eyes[0]["x"]) / 2 * s, zero, (axes[0][0] + axes[1][0]) / 2 * s, (axes[0][1] + axes[1][1]) / 2 * s)
    out["eye_tilt"] = (axes[1][2], axes[0][2])  # the figure's left eye (right in the picture), then its right eye
    found.append("eyes")
    # The eye's opening as an outline (an almond cut off by the brow) and the pupil in it, mean of both eyes,
    # mirrored: [(towards the ear, up)] in metres from the eye's middle.
    fq = img.shape[1] / 2000.0
    shapes_, pupils = [], []
    for g, out_ in zip(eyes, (-1, 1)):  # the picture's left eye looks outwards to the left
        cols = {}
        for y, left, right in g["rows"]:
            for x in range(int(left * fq), int(right * fq)):
                lo, hi = cols.get(x, (y, y))
                cols[x] = (min(lo, y), max(hi, y))
        xs_ = sorted(cols)
        while len(xs_) > 8 and cols[xs_[0]][1] - cols[xs_[0]][0] < 1.5:  # a stray streak of the colour is not the eye's corner
            xs_.pop(0)
        while len(xs_) > 8 and cols[xs_[-1]][1] - cols[xs_[-1]][0] < 1.5:
            xs_.pop()
        if len(xs_) < 8:
            continue
        if out_ < 0:
            xs_ = xs_[::-1]  # from the inner corner outwards
        pick = [xs_[min(len(xs_) - 1, int(f * (len(xs_) - 1)))] for f in (0.0, 0.12, 0.3, 0.5, 0.7, 0.88, 1.0)]
        to = lambda x, y: (out_ * (x / fq - g["x"]) * s, -(y - g["y"]) * s)  # noqa: E731
        upper = [to(x, cols[x][0]) for x in pick]
        lower = [to(x, cols[x][1] + 1 / fq) for x in pick[-2:0:-1]]
        shapes_.append(upper + lower)
        inside = [(x, y) for y, left, right in g["rows"] for x in range(int(left * fq) + 1, int(right * fq) - 1)
                  if img[int(y * fq), x, :3].max() < face.get("pupil_dark", 0.3)]
        if len(inside) >= 4:
            px_, py_2 = np.mean([q[0] for q in inside]), np.mean([q[1] for q in inside])
            pupils.append(to(px_, py_2) + (math.sqrt(len(inside) / fq / math.pi) / math.sqrt(fq) * s,))
    out["eye_shape"] = [tuple(np.mean([sh[n] for sh in shapes_], axis=0)) for n in range(len(shapes_[0]))] if len(shapes_) == 2 else None
    out["pupil"] = tuple(np.mean(pupils, axis=0)) if len(pupils) == 2 else None
    if out["eye_shape"]:
        found.append("eye outline" + (" and pupil" if out["pupil"] else ""))
    # The brow: the dark shadow right above each eye. Its upper edge is the ridge's underside (a line that may
    # slant), its thickness how far the ridge hangs over the eye.
    fp = img.shape[1] / 2000.0
    dim = img[:, :, :3].max(axis=2) < face.get("brow_dark", face["dark"])
    brows, pts, thick = [], [], []
    for g in eyes:
        cols = []
        tops = {}
        for y, left, right in g["rows"]:
            for x in range(int(left * fp), int(right * fp)):
                tops.setdefault(x, int(y * fp))
        for x in sorted(tops):
            y, gap, yt, yb = tops[x] - 1, 0, None, None
            while y > 0 and gap <= 3 * fp:
                if dim[y, x]:
                    yt, gap = y, 0
                    yb = y + 1 if yb is None else yb
                else:
                    gap += 1
                y -= 1
            if yt is not None and yb - yt >= 2 and tops[x] - yb <= 3 * fp:
                cols.append((x, yt, tops[x]))
        if cols:
            usual = float(np.median([yb - yt for x, yt, yb in cols]))
            cols = [(x, max(yt, int(yb - 1.6 * usual)), yb) for x, yt, yb in cols]  # a wrinkle above is not the shadow
            brows.append(cols)
            pts += [(abs(x / fp - origin[0]) * s, up(yt / fp)) for x, yt, yb in cols]
            thick += [(yb - yt) / fp * s for x, yt, yb in cols]
    out["brow"] = None
    if len(brows) == 2 and len(pts) >= 12:
        lat_ = out["eye"][0]
        ax, bz = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
        near = np.abs(ax - lat_) < 0.35 * (ax.max() - ax.min())
        zc = float(np.median(bz[near]))
        slope = [float(np.polyfit(ax[m], bz[m], 1)[0]) if m.sum() >= 4 else 0.0 for m in (ax < lat_, ax > lat_)]
        out["brow"] = {"z": zc, "in": -slope[0], "out": slope[1], "t": float(np.median(thick)), "reach": float((ax.max() - ax.min()) / 2)}
        found.append("brows")
    low = (box[0], max(g["y1"] for g in eyes) + (eyes[0]["y1"] - eyes[0]["y0"]), box[2], box[3])  # below the eyes
    tusks = pair(img, low, "tusk", 6)
    if tusks:
        out["tusk"] = ((tusks[1]["x"] - tusks[0]["x"]) / 2 * s, up(max(g["y1"] for g in tusks)), up(min(g["y0"] for g in tusks)),
                       sum(g["x1"] - g["x0"] for g in tusks) / 4 * s)
        found.append("tusks")
    out["mouth_line"] = None
    if tusks:
        # The mouth: the dark line followed from the middle outwards, column by column, to its corners.
        dark = img[:, :, :3].max(axis=2) < face["dark"]
        tall = max(g["y1"] - g["y0"] for g in tusks)
        ya, yb = int((min(g["y0"] for g in tusks) + 0.3 * tall) * fp), int((max(g["y1"] for g in tusks) + 0.7 * tall) * fp)
        cx, reach = int(origin[0] * fp), int(2.4 * (tusks[1]["x"] - tusks[0]["x"]) / 2 * fp)

        def runs(x):
            col, got, start = dark[ya:yb, x], [], None
            for n, v in enumerate(list(col) + [False]):
                if v and start is None:
                    start = n
                elif not v and start is not None:
                    got.append((start + ya, n + ya))
                    start = None
            return got

        first = max(runs(cx), key=lambda r: r[1] - r[0], default=None)
        line = []
        if first:
            for sign in (1, -1):
                y, missed = (first[0] + first[1]) / 2, 0
                for d in range(0 if sign > 0 else 1, reach):
                    near = [r for r in runs(cx + sign * d) if abs((r[0] + r[1]) / 2 - y) < 3 * fp and r[1] - r[0] >= 2]
                    if not near:
                        missed += 1
                        if missed > 4 * fp:
                            break
                        continue
                    missed = 0
                    y = min(((r[0] + r[1]) / 2 for r in near), key=lambda v: abs(v - y))
                    line.append((d / fp * s, up(y / fp)))
        if len(line) > 12:
            ax, mz = np.array([p[0] for p in line]), np.array([p[1] for p in line])
            drop, z0 = np.polyfit(ax ** 2, mz, 1)
            out["mouth_line"] = {"z": float(z0), "drop": float(-drop), "half": float(ax.max())}
            found.append("mouth line")
    nose = [g for g in animal_ref.blobs(img, box, face["rgb"]["nose"], face["tol"]["nose"], 12) if g["x0"] < origin[0] < g["x1"]]
    if nose:
        g = nose[0]
        out["nose"] = ((g["x1"] - g["x0"]) / 2 * s, up(g["y0"]), up(g["y1"]))
        # one side of a nose is often in painted shadow: the wider side from the middle line counts
        out["nose_rows"] = sorted((up(y), max(origin[0] - left, right - origin[0]) * s) for y, left, right in g["rows"])
        out["nose"] = (max(r[1] for r in out["nose_rows"]), up(g["y0"]), up(g["y1"]))
        found.append("nose")
    found += outline_of(spec, ref, sheet, out, z)
    side = ref.views["side"]
    top, low = (int(side.y1 - z(py) / side.mpp) for py in face["rows"])
    # A drooping nose: rows under the tip where background shows between the hanging tip and the face.
    hang, off = [], spec["sheet"][0] * scale
    for y in range(int(out["tip"][1] * scale), low):
        row = ref.mask[y, side.x0:side.x1]
        if not row.any():
            break
        first = int(np.argmax(row))
        gap = int(np.argmin(row[first:])) + first  # where the tip's run ends
        if gap == first or not row[gap:gap + int(30 * scale)].any():
            if hang:
                break
            continue
        face_x = int(np.argmax(row[gap:])) + gap
        hang.append(((side.y1 - y) * side.mpp, *((v + side.x0 - off) * side.mpp for v in (first, gap, face_x))))
    out["hang"] = sorted(hang) if len(hang) >= 3 else None
    if out["hang"]:
        found.append("nose droop")
    out["judge"] = {"img": img, "box": box, "s": s, "origin": origin, "zero": zero, "eyes": eyes, "tusks": tusks, "nose": nose[0] if nose else None,
                    "brows": brows if out["brow"] else None}
    return out, "face: %s read from sheet %s" % (", ".join(found), name)


def outline_of(spec, ref, sheet, out, z):
    """The nose's tip and the face's front line from the side silhouette, written into `out`."""
    found, face = [], spec["face"]
    scale = ref.img.shape[1] / 2000.0
    # The nose's tip: the foremost point of the side silhouette between the eyes and the mouth.
    side = ref.views["side"]
    rows = range(int(side.y1 - out["eye"][1] / side.mpp), int(side.y1 - out["tusk"][1] / side.mpp))
    firsts = [(int(np.argmax(ref.mask[y, side.x0:side.x1])) + side.x0, y) for y in rows if ref.mask[y, side.x0:side.x1].any()]
    if firsts:
        x, y = min(firsts)
        out["tip"] = (x / scale, y / scale)
        found.append("nose tip")
    # The face's front line: the foremost point of the side silhouette on every row of the face.
    top, low = (int(side.y1 - z(py) / side.mpp) for py in face["rows"])
    line = [((side.y1 - y) * side.mpp, (int(np.argmax(ref.mask[y, side.x0:side.x1])) + side.x0 - spec["sheet"][0] * scale) * side.mpp)
            for y in range(top, low) if ref.mask[y, side.x0:side.x1].any()]
    if len(line) > 8:
        out["profile"] = sorted(line)
        found.append("profile")
    return found


# ---------------------------------------------------------------------------------------------------------

def face_line(feat):
    """The face's front line in the side view as (z, y) arrays; under a drooping nose tip it is the face behind
    the tip, not the tip."""
    hang = feat.get("hang")
    behind = {round(h[0] * 1e4): h[3] for h in hang} if hang else {}
    pz = np.array([p[0] for p in feat["profile"]])
    return pz, np.array([behind.get(round(p[0] * 1e4), p[1]) for p in feat["profile"]])


def face_patch(b, tree, feat, style, pal, skin, k, x0):
    """The whole face as ONE mesh: a grid seated on the head's skin by rays from the front and pushed out by a
    relief. Along the middle line the relief is the side silhouette itself (brow, nose, lips, chin). Sideways it
    has four zones: above the brow line it runs across the whole face (the brow ridge, a shelf over the eyes),
    between brow and nose only the nose's bridge stands out (so the eyes lie in sockets under the ridge), the
    nose is as wide as the sheet paints it on each row, below it the lips. The brow line is measured (it may
    slant) and one row of the grid runs along it; the cells right under it are the ridge's shadow. Columns run
    along the nose's edge and through the eyes. Flat cells are merged afterwards. Returns surface(x, z) for
    what sits on the face (eyeballs, tusks)."""
    lat, ez, a, bh = feat["eye"]
    nw, n_top, n_low = feat["nose"]
    t_lat, t_base, t_tip, t_r = feat["tusk"]
    mouth = feat["mouth_z"]
    half, step = style["half"] * k, style["step"] * k
    z_top, z_low = ((b.sheet.ground - py) * k for py in style["rows"])
    hang = feat.get("hang")
    pz, py_ = face_line(feat)
    rows_w = feat["nose_rows"]
    brow = feat["brow_line"]  # {"z": at the eye's middle, "in" / "out": drop per metre towards the nose / the ear, "t", "reach"}
    zc, band, reach_b = brow["z"], brow["t"], brow["reach"]

    def skin_y(x, height):
        hit = tree.ray_cast(Vector((x, -2.0, height)), Vector((0, 1, 0)))[0]
        return hit.y if hit else None

    def middle(height):
        y0 = skin_y(0.0, height)
        return 0.0 if y0 is None else max(0.0, y0 - float(np.interp(height, pz, py_)))

    # The nose ends where the front line is back on the face (its underside is still nose, not lip).
    tip_z = (b.sheet.ground - feat["tip"][1]) * k
    while n_low > tip_z - 12 * k and middle(n_low - k) > 0.3 * middle(tip_z):
        n_low -= k
    n_low = min(n_low, tip_z - k)
    if hang:
        z_bot, z_a = hang[0][0], hang[-1][0] + 0.4 * k
        n_low = z_a
    cheek_z = ez - 3.6 * bh

    def nose_w(height):
        w = float(np.interp(height, [r[0] for r in rows_w], [r[1] for r in rows_w])) if rows_w else nw
        return max(2.5 * k, w * feat["nose_gain"])

    bridge = nose_w(n_top)
    plain_w = nose_w(n_low)

    def brow_z(ax):
        """Height of the brow line at a distance from the middle line."""
        ax = min(max(ax, bridge), half)
        return zc - (brow["in"] * (lat - ax) if ax < lat else brow["out"] * (ax - lat))

    m_half = feat["mouth_half"]

    def warp(ax, height):
        """Rows near the brow bend to run along it, rows near the mouth along its line (the corners hang)."""
        return (brow_z(ax) - zc) * max(0.0, 1.0 - abs(height - zc) / (10 * k)) \
            - feat["mouth_drop"] * min(ax, 1.15 * m_half) ** 2 * max(0.0, 1.0 - abs(height - mouth) / (9 * k))

    # Colours as the close-up paints them (shadow under the brow, bags under the eyes, the lips' shadow).
    ctx = feat.get("judge")
    paint_at = None
    if ctx and style.get("paint", True):
        fp = ctx["img"].shape[1] / 2000.0
        pic = ctx["img"][:, :, :3]
        ground_c = np.median(pic[:12, :12].reshape(-1, 3), axis=0)
        rad = max(1, int(round(style.get("brush", 4.0) * fp)))

        def paint_at(x, height):
            px, py = int((ctx["origin"][0] + x / ctx["s"]) * fp), int((ctx["origin"][1] - (height - ctx["zero"]) / ctx["s"]) * fp)
            if not (rad <= px < pic.shape[1] - rad and rad <= py < pic.shape[0] - rad):
                return None
            wide = 2 * rad
            around = pic[max(0, py - wide):py + wide + 1, max(0, px - wide):px + wide + 1].reshape(-1, 3)
            if (np.abs(around - ground_c).max(axis=1) < 0.08).mean() > 0.04:  # the head's outline on the close-up: not the face
                return None
            got = np.median(pic[py - rad:py + rad + 1, px - rad:px + rad + 1].reshape(-1, 3), axis=0)
            return Vector(got)

    def painted(base, at=None):
        """at: the middle of the grid's cell (both of its triangles take one colour)."""
        def colour(c, n):
            own = base(c, n) if callable(base) else base
            c = at or c
            ax_ = abs(c.x)
            # the skin keeps one colour; the close-up paints only the shadows that make the face: around the eyes
            # and under the brows, and around the mouth
            wanted = style.get("paint_all") or c.z > ez - 2.2 * bh or (abs(c.z - mouth + feat["mouth_drop"] * min(ax_, 1.15 * m_half) ** 2) < 5 * k and ax_ < 1.3 * m_half)
            if "paint_below" in style and c.z < mouth - style["paint_below"] * k:  # the chin: the close-up's outline would land on it
                wanted = False
            got = paint_at(c.x, c.z) if paint_at and wanted and n.y < -0.3 else None  # only what looks to the front is on the close-up
            other = paint_at(-c.x, c.z) if got is not None else None
            if got is None:
                return own
            if other is not None:  # the close-up is lit from one side; the face is the same on both
                got = (got + other) / 2
            rim = min(half - abs(c.x), c.z - z_low, z_top - c.z) / (6 * k)
            # a real shadow or light is taken over, a brush stroke's small change of tone is not (it would chequer the cells)
            strong = (max(abs(v) for v in got - own) - style.get("paint_from", 0.08)) / 0.10
            if "paint_light" in style:  # a painted highlight is a stripe on flat cells: shadows only, lights capped
                got = Vector([min(g, o + style["paint_light"]) for g, o in zip(got, own)])
            return own.lerp(got, max(0.0, min(style.get("paint_gain", 1.0), rim, strong)))
        return colour

    def relief(x, height, zone, w=None, mid=True, above=0.0, at=None):
        """zone: "brow", "bridge", "nose" or "lip"; above: how far over the brow line (brow zone); at: the
        height on the middle line this point belongs to (a row bent along the mouth keeps its lip)."""
        ax = abs(x)
        w, p, e = {"brow": (1.9 * lat, 4.0, 1.0), "bridge": (bridge, 2.0, 0.7), "nose": (w or nose_w(height), 2.0, 0.7),
                   "lip": (min(0.95 * half, 1.25 * m_half), 2.5, 1.0)}[zone]
        u = ax / w
        r = middle(height if at is None else at) * feat["profile_gain"] * (1 - u ** p) ** e if mid and u < 1 else 0.0
        if zone == "lip" and ax > plain_w:  # beside the nose's base the lip's swell has run out (the nose's rows have none)
            r *= min(1.0, max(0.0, (n_low - (height if at is None else at)) / (7 * k)))
        if zone == "brow":  # the ridge is a wedge: highest right at its underside (a steep dark face over the eye), sloping
            # away upwards; heavy at its inner end, lighter towards the ear, with a furrow between the two over the nose
            along = max(0.0, min(1.0, (ax - 0.15 * lat) / (0.25 * lat), (half - ax) / (0.3 * lat)))
            heavy = 1.0 - 0.45 * max(0.0, min(1.0, (ax - 0.5 * lat) / (half - 0.5 * lat)))
            r += style["brow"] * k * math.exp(-(max(0.0, above) / (6 * k)) ** 2) * along * heavy
        r += style["cheek"] * k * math.exp(-(((ax - 1.15 * lat) / (1.5 * a)) ** 2 + ((height - cheek_z) / (1.6 * a)) ** 2))
        return r

    def zone_at(ax, height):
        return "brow" if height >= brow_z(ax) else "bridge" if height > n_top else "nose" if height >= n_low else "lip"

    def surface(x, height, out=0.0):
        y0 = skin_y(x, height)
        ax = abs(x)
        return Vector((x, (y0 if y0 is not None else -0.16) - relief(x, height, zone_at(ax, height), above=height - brow_z(ax)) - out * k, height))

    count = int(round((z_top - z_low) / step))
    keys = [mouth + 0.9 * k, mouth - 0.9 * k, mouth + 3.6 * k, mouth - 3.6 * k, tip_z, n_low, n_low + 1.2 * k, zc, zc - band, zc + 4 * k, ez - 1.4 * bh]
    zs = sorted([z_low + (z_top - z_low) * j / count for j in range(count + 1)] + [v for v in keys if z_low < v < z_top])
    kept = []
    for v in zs:  # a key row replaces a plain one next to it
        if kept and v - kept[-1] < 1.6 * k:
            if any(abs(v - q) < 1e-9 for q in keys) and not any(abs(kept[-1] - q) < 1e-9 for q in (zc, zc - band)):
                kept[-1] = v
            continue
        kept.append(v)
    zs = kept
    # Rows: (height on the middle line, height at the nose's edge, relief on the middle line, part of the nose).
    rows = [[v, v, middle(v), n_low <= v <= n_top] for v in zs]
    apex, squeezed, span = -1, [], []
    if hang:
        def at(height, col):
            y0 = skin_y(0.0, height)
            return 0.0 if y0 is None else max(0.0, y0 - float(np.interp(height, [h[0] for h in hang], [h[col] for h in hang])))
        half_z = (z_bot + z_a) / 2
        low_rows = [r for r in rows if r[0] < z_bot - 1.2 * k]
        high_rows = [r for r in rows if r[0] > z_a + 1.6 * k]
        tip_y = (hang[0][1] + hang[0][2]) / 2
        y0 = skin_y(0.0, z_bot)
        path = [[z_bot, z_bot, at(z_bot, 3), False], [half_z, half_z, at(half_z, 3), False], [z_a, z_a, at(z_a, 3), False],  # the face behind the tip
                [half_z, None, at(half_z, 2), True],  # the tip's back, going down
                [z_bot - 0.5 * k, None, max(0.0, (y0 or 0.0) - tip_y), True],  # its lowest point
                [half_z, None, at(half_z, 1), True], [z_a, None, at(z_a, 1), True]]  # its front, going up
        apex = len(low_rows) + 2
        rows = low_rows + path + high_rows
        # at the nose's edge those rows squeeze in above the apex, together with the rows just over it
        span = [n for n, r in enumerate(rows) if n > apex and r[0] < min(z_a + 12 * k, zc - band - 2 * k)]
        squeezed = span[1:-1]  # beside the nose these rows are one line: they share its vertices
        for m, n in enumerate(span):
            rows[n][1] = z_a + 0.6 * k + (rows[span[-1]][0] - z_a - 0.6 * k) * m / max(1, len(span) - 1)
    zs = [r[1] for r in rows]
    j_brow = min(range(len(zs)), key=lambda n: abs(zs[n] - zc))  # the row that runs along the brow line
    j_mouth = min(range(len(zs)), key=lambda n: abs(zs[n] - mouth - 0.9 * k))  # the row over the mouth's slot
    # Columns: the middle line, most of the nose, the nose's edge, the eye's inner end, its middle, its outer
    # end, the rim. The nose's edge runs smoothly from row to row.
    plain = 0.8 * float(np.mean([nose_w(v) for v in zs if n_low <= v <= n_top] or [nw]))
    guide = [nose_w(r[0]) if r[3] else plain for r in rows]
    for _ in range(2):
        guide = [guide[0]] + [0.25 * guide[n - 1] + 0.5 * guide[n] + 0.25 * guide[n + 1] for n in range(1, len(guide) - 1)] + [guide[-1]]
    nx = 6
    grid, where = [], []
    for j, height in enumerate(zs):
        g = guide[j]
        inner = max(g + 1.5 * k, lat - reach_b)
        outer_ = min(max(lat + reach_b, inner + 3 * k), half - 1.5 * k)
        near_mouth = max(0.0, 1.0 - abs(height - mouth) / (10 * k))  # a column runs through the mouth's corner
        outer_ = max(inner + 3 * k, outer_ + (min(m_half, half - 1.5 * k) - outer_) * near_mouth)
        right = [0.6 * g, g, inner, (inner + outer_) / 2, outer_, half]
        xs = [-x for x in reversed(right)] + [0.0] + right
        zm, _, mid, nose = rows[j]
        row = []
        for i, x in enumerate(xs):
            if j in squeezed and abs(i - nx) > 2:
                row.append(grid[span[0]][i])
                continue
            ax = abs(x)
            z = height + warp(ax, height)
            y0 = skin_y(x, z)
            if y0 is None:
                row.append(None)
                continue
            edge = max(0.0, min(1.0, (nx - abs(i - nx)) / 1.5, j / 2.0, (len(zs) - 1 - j) / 2.0))  # fades into the skin at its rim
            zone = "brow" if j >= j_brow else "bridge" if height > n_top else "lip"
            if nose:  # the nose may droop: its middle hangs lower than its edge
                u = ax / g
                fall = (1 - u ** 2) ** 0.7 if u < 1 else 0.0
                z += (zm - height) * ((1 - u ** 4) ** 0.6 if u < 1 else 0.0)
                y0 = skin_y(x, z) or y0
                r = mid * feat["profile_gain"] * fall + relief(x, z, "nose", mid=False)
                if j >= j_brow:  # a nose that starts between the brows: the ridge runs on beside it
                    r = max(r, relief(x, z, "brow", above=zs[j] - zc))
            else:
                r = relief(x, z, zone, above=zs[j] - zc, at=height)
            row.append(b.bm.verts.new(Vector((x, y0 - r * edge - 0.0008, z))))
        grid.append(row)
        where.append(xs)
    groups, edges, cells = {}, {}, {}
    for j in range(len(zs) - 1):
        for i in range(2 * nx):
            quad = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
            if None in quad:
                continue
            cx, cz = (where[j][i] + where[j][i + 1] + where[j + 1][i] + where[j + 1][i + 1]) / 4, (zs[j] + zs[j + 1]) / 2
            side = min(i, 2 * nx - 1 - i)  # 0 at the rim .. nx - 1 next to the middle line
            if rows[j + 1][3] and (rows[j][3] or j == apex) and side >= nx - 2:
                key = ("nose", 2)
            elif j == j_mouth - 1 and side >= 1:
                key = ("mouth", 4)
            elif (j == j_brow - 1 or (style.get("brow_fill") and j < j_brow and zs[j] > zc - band - 0.5 * k)) and side in (1, 2):  # under the ridge, over the eye
                key = ("shade", 5)
            else:
                key = (None, 0)
            # the same diagonals on both halves of the face, mirrored
            tris = ((quad[0], quad[1], quad[2]), (quad[0], quad[2], quad[3])) if i >= nx else ((quad[0], quad[1], quad[3]), (quad[1], quad[2], quad[3]))
            centre = sum((v.co for v in set(quad)), Vector()) / len(set(quad))
            for t in tris:
                if len(set(t)) < 3:  # rows that share a vertex here
                    continue
                groups.setdefault(key, []).append(b.bm.faces.new(t))
                cells[groups[key][-1]] = centre
                for p, q in zip(t, t[1:] + t[:1]):
                    e = tuple(sorted((p, q), key=id))
                    edges[e] = edges.get(e, 0) + 1
    # close the shell behind the face, inside the head
    inner = b.bm.verts.new(Vector((0, min(v.co.y for row in grid for v in row if v) + 0.05, (z_top + z_low) / 2)))
    back = [b.bm.faces.new((p, q, inner)) for (p, q), n in edges.items() if n == 1]
    b.mark = 0
    b._tag(back, pal["skin"], "head")
    # Plain skin: neighbouring cells that lie in one plane become one face (fewer triangles on forehead and cheeks).
    flat = groups.pop((None, 0), [])
    if flat and style.get("merge", 0):
        own = set(flat)
        before = len(flat)
        for f in flat:
            f[b.feature] = 99
        def tint(f):
            c = f.calc_center_median()
            got = paint_at(c.x, c.z) if paint_at else None
            return got or Vector((0, 0, 0))
        tints = {f: tint(f) for f in flat}
        inside = [e for e in {e for f in flat for e in f.edges} if all(f in own for f in e.link_faces)
                  and max(abs(v) for v in tints[e.link_faces[0]] - tints[e.link_faces[1]]) < style.get("alike", 0.07)]
        verts = [v for v in {v for f in flat for v in f.verts} if all(f in own for f in v.link_faces)]
        b.bm.normal_update()
        bmesh.ops.dissolve_limit(b.bm, angle_limit=math.radians(style["merge"]), use_dissolve_boundaries=False, verts=verts, edges=inside)
        cells = {f: c for f, c in cells.items() if f.is_valid}
        for f in [f for f in b.bm.faces if f[b.feature] == 99 and len(f.verts) > 3]:
            centre = f.calc_center_median()
            for t in bmesh.ops.triangulate(b.bm, faces=[f])["faces"]:
                cells[t] = centre
        flat = [f for f in b.bm.faces if f[b.feature] == 99]
        b.notes.append("face: %d plain triangles merged into %d" % (before, len(flat)))
    # the body's painting by direction (dark undersides, light tops) would stripe the face's small steps
    plain_skin = lambda c, n: skin(c, Vector((n.x, n.y, min(0.5, max(-0.4, n.z)))))  # noqa: E731
    for f in flat:
        b._tag([f], painted(plain_skin, cells.get(f)), "head")
    for (name, mark), faces in groups.items():
        b.mark = mark
        for f in faces:
            b._tag([f], pal[name] if name in ("mouth", "nose") else painted(pal[name], cells.get(f)), "head")
    b.mark = 0
    return surface


def humanoid(spec, refs=None, images=None, adjust=None):
    """A humanoid from its table: the body, then every piece of `bare` and `gear` as named parts.
    refs: {"b": bare sheet, "a": dressed sheet} (animal_ref.Ref), images: {"c": close-ups}."""
    refs, images = refs or {}, images or {}
    body_ref, gear_ref = refs.get("b"), refs.get("a")
    b = Builder(spec.get("seed", 7))
    x0, k = spec["sheet"]
    ground = body_ref.views["side"].y1 * 2000.0 / body_ref.img.shape[1] if body_ref else spec["ground"]
    sheet = ga.Sheet(x0, ground, k)
    P = sheet.p
    b.notes = []
    b.ground = ground
    pal, note = palette(spec, refs)
    b.notes.append(note)

    def z(py):
        return (ground - py) * k

    def col(name):
        return pal[name] if isinstance(name, str) else name

    skin = spec["skin"](pal, z, k, body_ref) if spec.get("skin_from_sheet") else spec["skin"](pal, z, k)
    shapes = spec["shapes"]
    gap = spec.get("joint", 5) * k

    trunk, report = ga.fit_trunk(spec["trunk"], body_ref, sheet, spec["spacing"], spec["tolerance"])
    b.notes.append(report)
    # The skull may not stand in front of the face's line: the face's mesh only adds to it.
    feat, face_note = measure_face(spec, refs, sheet, images)
    pz, py_ = face_line(feat)
    pulled = 0
    for _ in range(3):
        for st, nxt in zip(trunk, trunk[1:] + [None]):
            if st["bone"] != "head":
                continue
            for f in ((0.0,) if nxt is None or nxt["bone"] != "head" else (0.0, 0.25, 0.5, 0.75)):
                p = st["B"] if not f else st["B"].lerp(nxt["B"], f)
                if not pz[0] + 8 * k <= p.z <= pz[-1] - 8 * k:  # the face's mesh fades out at its rim
                    continue
                short = float(np.interp(p.z, pz, py_)) + 0.4 * k - p.y
                if short > 1e-5:
                    st["B"].y += short
                    if f:
                        nxt["B"].y += short
                    pulled += 1
    b.notes.append("skull: %d corrections to keep it behind the face's line" % pulled)
    trunk = joints(trunk, gap)
    b.skin(trunk, skin, n=12, cap=0.35, profiles=shapes)
    leg, report = ga.fit_trunk(spec["leg"], body_ref, sheet, spec["spacing"], spec["tolerance"])
    b.notes.append("leg " + report)
    b.notes.append(ga.tidy_leg(leg, sheet, "leg"))
    leg = joints(leg, gap)
    foot, report = ga.fit_trunk([[r[0], ground - r[1]] + r[2:] for r in spec["foot"]], body_ref, sheet, spec["spacing"], spec["tolerance"])
    b.notes.append("foot " + report)
    arm, report = limb(spec["arm"], body_ref, sheet)
    b.notes.append("arm " + report)
    arm = joints(arm, gap, lambda x: x["c"])
    hand = spec["hand"]
    for mirror, s in ((False, "_l"), (True, "_r")):
        b.skin(leg, skin, n=10, cap=0.3, mirror=mirror, suffix=s)
        b.skin(foot, skin, n=8, cap=0.5, mirror=mirror, suffix=s)
        for px, up, lat, r in hand.get("nails", []):
            b.dome(P(px, ground - up, lat), Vector((0, -0.75, 0.66)), r * k, 0.5 * r * k, pal["nail"], "foot" + s, n=5, mirror=mirror, squash=0.8)
        tube(b, arm, skin, s, n=8, mirror=mirror, cap=0.5)
        tube(b, rod([(P(px, py, lat), r * k) for px, py, lat, r in hand["thumb"]], "thumb"), pal["skin"], s, n=5, mirror=mirror, cap=0.6)
        e = spec["ear"]
        ears = {kind: pal[name] for kind, name in e["colors"].items()}
        b.ear(P(*e["base"]), P(*e["tip"]), Vector(e["facing"]), e["width"] * k, e["depth"] * k, ears, "ear" + s, mirror=mirror, shape=e["shape"])

    # Face: measured on the sheets, corrected by the judge's last round, built as one mesh on the skin
    tree = BVHTree.FromBMesh(b.bm)
    b.sheet = sheet
    b.notes.append(face_note)
    style = spec["face"]
    adj = dict({"eye": (0.0, 0.0, style["eye_size"], style["eye_size"]), "tusk": (0.0, 0.0, 1.0, 1.0), "nose": 1.0, "mouth": (0.0, 1.0), "profile": 1.0,
                "brow": (0.0, 1.0)}, **(adjust or {}))
    lat, ez, a, bh = feat["eye"]
    feat["eye"] = (lat + adj["eye"][0], ez + adj["eye"][1], a * adj["eye"][2], bh * adj["eye"][3])  # the sheet shows the iris: the eye is larger
    t_lat, t_base, t_tip, t_r = feat["tusk"]
    t_mid, t_len = (t_base + t_tip) / 2 + adj["tusk"][1], (t_tip - t_base) * adj["tusk"][3]
    feat["tusk"] = (t_lat + adj["tusk"][0], t_mid - t_len / 2, t_mid + t_len / 2, t_r * adj["tusk"][2])
    line = feat.get("mouth_line")
    feat["mouth_z"] = (line["z"] if line else t_base - 1.5 * k) + adj["mouth"][0]
    feat["mouth_half"] = (line["half"] if line else feat["mouth_half"]) * adj["mouth"][1]
    feat["mouth_drop"] = line["drop"] if line else 0.0
    feat["nose_gain"], feat["profile_gain"] = adj["nose"], adj["profile"]
    line = feat.get("brow") or {"z": feat["eye"][1] + style["brow_at"] * feat["eye"][3], "in": 0.0, "out": 0.0, "t": style["brow_t"] * k if "brow_t" in style else 0.9 * feat["eye"][3], "reach": 1.2 * feat["eye"][2]}
    feat["brow_line"] = dict(line, z=line["z"] + adj["brow"][0], t=max(1.7 * k, line["t"] * adj["brow"][1]))
    b.feat = feat
    surface = face_patch(b, tree, feat, style, pal, skin, k, x0)

    def face(x, height, out=0.0):
        hit = tree.ray_cast(Vector((x, -2.0, height)), Vector((0, 1, 0)))[0]
        return (hit or Vector((x, -0.16, height))) + Vector((0, -out * k, 0))

    lat, ez, a, bh = feat["eye"]
    t_lat, t_base, t_tip, t_r = feat["tusk"]
    sw, sh = adj["eye"][2], adj["eye"][3]
    outline = feat.get("eye_shape")
    if not outline:  # no sheet: an ellipse of the table's size
        outline = [(a / sw * math.cos(t), bh / sh * math.sin(t)) for t in (math.pi - n * math.pi / 5 for n in range(10))]
    pupil = feat.get("pupil") or (0.0, 0.1 * bh, 0.45 * bh)

    def lid(points, out, color, deep=2.0):
        """A flat piece lying in the eye's socket: its outline follows the skull, pushed out by `out` px."""
        centre = sum(points, Vector()) / len(points)
        front = [b.bm.verts.new(p + Vector((0, -out * k, 0))) for p in points]
        back = [b.bm.verts.new(p + Vector((0, deep * k, 0))) for p in points]
        mid_ = b.bm.verts.new(centre + Vector((0, -out * k, 0)))
        faces, n = [], len(points)
        for i in range(n):
            j = (i + 1) % n
            faces += [b.bm.faces.new((mid_, front[i], front[j])), b.bm.faces.new((front[i], back[i], back[j])), b.bm.faces.new((front[i], back[j], front[j]))]
        faces += [b.bm.faces.new((back[0], back[i + 1], back[i])) for i in range(1, n - 1)]
        b._tag(faces, color, "head")

    for sign in (1, -1):
        seat = surface(sign * lat, ez).y - face(sign * lat, ez).y  # the eye lies as deep as the socket's floor at its middle

        def on(u, v):
            x, height = sign * (lat + u), ez + v
            return Vector((x, face(x, height).y + seat, height))

        b.mark = 6
        rim = []
        for u, v in outline:  # the dark line around the eye, heavier on top
            length = math.hypot(u * sw, v * sh) or 1.0
            grow = (style.get("lash", 1.3) + (0.6 if v > 0 else 0.0)) * k
            rim.append(on(u * sw * (1 + grow / length), v * sh * (1 + grow / length)))
        lid(rim, 0.3, pal["shade"].lerp(pal["pupil"], 0.5))
        b.mark = 1
        lid([on(u * sw, v * sh) for u, v in outline], 0.9, pal["eye"])
        pu, pv, pr = pupil
        pr = max(pr, 1.1 * k) * (sw + sh) / 2
        lid([on(pu * sw + pr * math.cos(t), pv * sh + pr * math.sin(t)) for t in (n * math.pi / 3 for n in range(6))], 1.4, pal["pupil"])
        if style.get("tusks", True):
            b.mark = 3
            deep = 0.3 * t_r / k  # the tusk's front lies in the lip's line, as in the side view
            tube(b, rod([(surface(sign * t_lat, t_base - 2 * k, deep), t_r), (surface(sign * 1.02 * t_lat, (t_base + t_tip) / 2, deep + 1.0), 0.8 * t_r),
                         (surface(sign * 1.04 * t_lat, t_tip, deep + 2.0), 0.3 * t_r)], "head"), pal["tooth"], n=5, cap=0.5, flat=Vector((0, -1, 0)))
        b.mark = 0

    # Pieces: the bare body's own cloth, then the gear
    skins = {"trunk": trunk, "leg": leg, "foot": foot}
    read = 0
    tuned = (adjust or {}).get("gear", {})
    for piece in spec["bare"] + spec["gear"]:
        b.part(piece["name"])
        kind = piece["kind"]
        tag = piece.get("tag", "")
        if tag and tag not in b.tags:
            b.tags.append(tag)
        b.tag_now = b.tags.index(tag)
        fix = tuned.get(tag)
        if fix:  # the gear judge's corrections: {"scale", "shift": (side px, py, sideways px), "length"}
            piece = dict(piece)
            if kind == "pauldron":
                piece.update({key: piece[key] * fix.get("scale", 1.0) for key in ("along", "across", "height")})
                piece["at"] = tuple(v + d for v, d in zip(piece["at"], fix.get("shift", (0, 0, 0))))
                turn, (nx_, ny_, nz_) = -fix.get("turn", 0.0), piece["axis"]  # the picture's y runs down
                piece["axis"] = (nx_ * math.cos(turn) - nz_ * math.sin(turn), ny_, nx_ * math.sin(turn) + nz_ * math.cos(turn))
            elif kind == "drape":
                piece["length"] = piece["length"] * fix.get("length", 1.0)
                piece["py"] = piece["py"] + fix.get("top", 0.0)
            elif kind == "layer":
                piece["grow"] = max(0.004, piece["grow"] + fix.get("grow", 0.0))
        both = ((False, "_l"), (True, "_r")) if piece.get("mirror") else ((False, ""),)
        if piece.get("side") in ("l", "r"):  # worn or held on one side only
            both = ((True, "_r"),) if piece["side"] == "r" else ((False, "_l"),)
        if kind == "layer":
            lo, hi = sorted(z(v) for v in piece["py"])
            for mirror, s in both:
                read += layer(b, skins[piece["on"]], lo, hi, piece["grow"], col(piece["color"]), gear_ref if piece.get("read") else None,
                              flare=piece.get("flare", 0.0), lift=piece.get("lift", 0.0), hw=piece["hw"] * k if "hw" in piece else None,
                              cap=piece.get("cap", 0.05), n=12 if piece["on"] == "trunk" else 8 if piece["on"] == "foot" else 10, mirror=mirror, suffix=s,
                              profiles=shapes if piece["on"] == "trunk" else None)
        elif kind == "band":  # over the arm between two sideways distances; grow (a, b): wider towards the hand (a sleeve)
            rings = [x for x in arm if piece["lat"][0] * k <= x["c"].x <= piece["lat"][1] * k]
            grow = piece["grow"]
            if isinstance(grow, tuple):
                span = max(1e-6, rings[-1]["c"].x - rings[0]["c"].x)
                wide = [(grow[0] + (grow[1] - grow[0]) * (x["c"].x - rings[0]["c"].x) / span) * k for x in rings]
                rings = [dict(x, ru=x["ru"] + g, rd=x["rd"] + g * piece.get("hang", 1.0), ry=x["ry"] + g) for x, g in zip(rings, wide)]
                grow = 0.0
            for mirror, s in both:
                tube(b, rings, col(piece["color"]), s, n=8, mirror=mirror, cap=piece.get("cap", 0.05), grow=grow * k)
        elif kind == "shell":  # levels: [(sideways px, py, radius up px, radius front-back px)] around the column `px` of the side view
            b.ride_now = piece.get("ride", 0.0)  # a shoulder plate rides the shoulder: it takes this share of the arm's turn
            for mirror, s in both:
                shell(b, [(P(piece["px"], py, lat), ru * k, rf * k) for lat, py, ru, rf in piece["levels"]], piece.get("arc", (-30, 210)), piece.get("cols", 7),
                      piece.get("thick", 3) * k, col(piece["color"]), piece["bone"] + s, mirror=mirror)
            b.ride_now = 0.0
        elif kind == "carved":  # the piece's own two drawings give its shape (see carved)
            where = os.path.join(ROOT, piece["sheet"])
            lo_open = piece.get("opening")
            for mirror, sfx in both:
                kept = carved(b, humanoid_pose.drawing(where, piece["front"]), humanoid_pose.drawing(where, piece["side"]), z(piece["py"][0]), z(piece["py"][1]),
                              (piece["back"] - x0) * k, [col(c) for c in piece["colors"]], [n + (sfx if n + sfx in ga.BONES else "") for n in piece["bones"]], tree,
                              cols=piece.get("cols", 12), power=piece.get("power", 2.3), tol=piece.get("tol", 1.5) * k, margin=piece.get("margin", 4) * k,
                              opening=(z(lo_open[0]), z(lo_open[1]), lo_open[2] * k) if lo_open else None,
                              split=z(piece["split"]) if "split" in piece else None, thick=piece.get("thick", 3) * k,
                              clear=z(piece["clear"]) if "clear" in piece else -1.0, x_mid=piece.get("lat", 0) * k, mirror=mirror, hem=piece.get("hem", 0) * k, most=piece.get("most", 1.35),
                              paint=(humanoid_pose.drawing_colors(where, piece["front"]), humanoid_pose.drawing_colors(where, piece["side"])) if piece.get("paint") else None,
                              gain=piece.get("gain", 0.85), bands=piece.get("bands", 0), keep_edge=piece.get("keep_edge", False))
            b.notes.append("%s: carved from its drawings, %d rings kept" % (piece["name"], kept))
        elif kind == "cowl":  # levels: [(py, half arc in degrees, thickness px)] from the lowest up
            levels = [(z(py), half, grow * k) for py, half, grow in piece["levels"]]
            cowl(b, skins[piece["on"]], levels, piece.get("cols", 12), col(piece["color"]), shapes if piece["on"] == "trunk" else None,
                 centre=piece.get("centre", 90.0), tip=piece["tip"] * k if "tip" in piece else None)
        elif kind == "drape":
            st = cut(trunk, z(piece["py"]))
            centre, half = piece.get("arc", (0, 180))
            cols = piece["cols"]
            ring = half >= 180
            angles = [centre - half + 2 * half * i / (cols if ring else cols - 1) for i in range(cols)]
            tops = ring_points(st, angles, shapes.get(st["bone"]), piece["grow"])
            lengths = []
            for i in range(cols):
                u = 0.0 if ring else 2 * i / (cols - 1) - 1
                shape = 1 - piece.get("point", 0.0) * abs(u) ** 1.4  # longest in the middle
                torn = 1 - piece.get("ragged", 0.0) * (b.rng.random() if i % 2 else 0.25 * b.rng.random())
                lengths.append(piece["length"] * k * shape * torn)
            drape(b, tops, lengths, (col(piece["color"]), col(piece["fold"])), piece.get("bone", "hips"), rows=piece.get("rows", 3), flare=piece.get("flare", 0.0),
                  wave=piece.get("wave", 0.0), lean=piece.get("lean", 0.0), ring=ring, hem=col(piece["hem"]) if "hem" in piece else None,
                  bow=piece.get("bow", 0.0), oval=piece.get("oval", 1.0), hem_size=piece.get("hem_size"),
                  edge=col(piece["edge"]) if "edge" in piece else None)
        elif kind == "plate":
            pts = piece["pts"]
            if piece["face"] == "side":  # points in side-view pixels, on the body's side
                for mirror, s in both:
                    sign = -1 if mirror else 1
                    px, py = pts[0]
                    hit = tree.ray_cast(Vector((2.0, (px - x0) * k, z(py))), Vector((-1, 0, 0)))[0]
                    x = sign * ((hit.x if hit else 0.1) + piece.get("out", 0) * k)
                    plate(b, [Vector((x, (px - x0) * k, z(py))) for px, py in pts], Vector((sign * piece["thick"] * k, 0, 0)), col(piece["color"]), piece["bone"])
            else:
                y = face(pts[0][0] * k, z(pts[0][1])).y - piece.get("out", 0) * k
                plate(b, [Vector((u * k, y, z(py))) for u, py in pts], Vector((0, -piece["thick"] * k, 0)), col(piece["color"]), piece["bone"])
        elif kind == "pauldron":
            for mirror, s in both:
                pauldron(b, P(*piece["at"]), Vector(piece["axis"]), piece["along"] * k, piece["across"] * k, piece["height"] * k,
                         [col(c) for c in piece["colors"]], piece["bone"] + s, mirror=mirror)
        elif kind == "rod":  # [(sideways px, py, px out of the front surface, radius px)]
            tube(b, rod([(face(u * k, z(py), out), r * k) for u, py, out, r in piece["pts"]], piece["bone"]), col(piece["color"]), n=piece.get("n", 4), cap=0.5)
        elif kind == "stick":  # a round bar anywhere: [(side px, py, sideways px, radius px[, sideways radius px])]
            for mirror, s in both:
                bone = piece["bone"] + (s if piece["bone"] + s in ga.BONES else "")
                rings = [{"c": P(q[0], q[1], q[2]), "ru": q[3] * k, "rd": q[3] * k, "ry": q[-1] * k, "bone": bone} for q in piece["pts"]]
                tube(b, rings, col(piece["color"]), n=piece.get("n", 5), mirror=mirror, cap=piece.get("cap", 0.5))
        elif kind == "slab":  # a flat stiff piece anywhere: a convex outline [(side px, py, sideways px)], `thick` px
            for mirror, s in both:
                pts = [P(*q) for q in piece["pts"]]
                if mirror:
                    pts = [Vector((-q.x, q.y, q.z)) for q in reversed(pts)]
                normal = sum(((pts[i] - pts[0]).cross(pts[i + 1] - pts[0]) for i in range(1, len(pts) - 1)), Vector()).normalized()
                half = normal * (piece["thick"] * k / 2)
                plate(b, [q + half for q in pts], -2 * half, col(piece["color"]), piece["bone"] + (s if piece["bone"] + s in ga.BONES else ""))
    b.tag_now = 0
    if spec.get("under"):  # what clothes cover is a piece of its own: the game hides it under them
        b.part(spec["under"]["name"])
        hidden = {i for i, n in enumerate(ga.BONES) if (n[:-2] if n.endswith(("_l", "_r")) else n) in spec["under"]["bones"]}
        for f in b.bm.faces:
            if f[b.piece] == 0 and f[b.bone] in hidden:
                f[b.piece] = b.now
    b.notes.append("gear: %d thicknesses read from the dressed sheet" % read)
    b.notes.append("pieces: " + ", ".join(b.pieces))
    return b


def judge(b, spec, refs, path=None, look=False):
    """The face fragment by fragment against the sheets, stricter than the whole silhouette: eyes, nose, tusks
    and mouth as masks seen from the front (the sheet's colour patches against the model's faces of that
    fragment, hidden parts removed), the face's front line in the side view. Returns ({fragment: overlap},
    corrections for the next build, lines for the report). `path`: a picture of the masks (grey = both,
    red = only the sheet, blue = only the model)."""
    feat = b.feat
    ctx = feat.get("judge")
    if not ctx:
        return {}, {}, ["judge: no sheet to judge the face by"]
    face, k = spec["face"], spec["sheet"][1]
    b.bm.faces.ensure_lookup_table()
    marks = np.array([f[b.feature] for f in b.bm.faces])
    tris = np.array([[tuple(v.co) for v in f.verts] for f in b.bm.faces])
    near = (tris[:, :, 2].min(axis=1) > feat["profile"][0][0] - 0.05) & (np.array([f[b.piece] for f in b.bm.faces]) == 0)  # the bare head
    tris, marks = tris[near], marks[near]
    img, box, s, origin, zero = ctx["img"], ctx["box"], ctx["s"], ctx["origin"], ctx["zero"]
    f = img.shape[1] / 2000.0
    x0, y0, x1, y1 = (int(v * f) for v in box)
    view = animal_ref.View("face", (0, 0, x1 - x0, y1 - y0))
    view.px = lambda p: ((origin[0] + p[:, 0] / s) * f - x0, (origin[1] - (p[:, 2] - zero) / s) * f - y0, -p[:, 1])
    ids = animal_ref.raster(view, tris, (y1 - y0, x1 - x0), pad=0)
    seen = np.where(ids >= 0, marks[np.maximum(ids, 0)], 0)
    sub = img[y0:y1, x0:x1, :3]

    def patch(key, found, mirror=False):
        """The sheet's patches as solid shapes: every row filled between its ends (a pupil is part of the
        eye). mirror: also its mirror image about the face's middle line (a nose half in painted shadow)."""
        m = np.zeros(sub.shape[:2], dtype=bool)
        for g in found:
            for y, left, right in g["rows"]:
                m[int(round(y * f)) - y0, int(left * f) - x0:int(right * f) - x0] = True
        if mirror:
            cx = origin[0] * f - x0
            ys, xs = np.where(m)
            xm = np.round(2 * cx - xs).astype(int)
            ok = (xm >= 0) & (xm < m.shape[1])
            m[ys[ok], xm[ok]] = True
            for y in np.unique(ys):  # and what lies between the two halves
                row = np.where(m[y])[0]
                m[y, row.min():row.max() + 1] = True
        return m

    want = {"eye": patch("eye", ctx["eyes"])}
    if ctx["tusks"]:
        want["tusk"] = patch("tusk", ctx["tusks"])
        # the mouth: the dark line between the tusks, on the rows around its darkest one
        left, right_ = int(ctx["tusks"][0]["x1"] * f) - x0 + 2, int(ctx["tusks"][1]["x0"] * f) - x0 - 2
        top, low = int(min(g["y0"] for g in ctx["tusks"]) * f) - y0, int(max(g["y1"] for g in ctx["tusks"]) * f) - y0
        dark = np.zeros(sub.shape[:2], dtype=bool)
        dark[top:low + (low - top) // 2, left:right_] = sub[top:low + (low - top) // 2, left:right_].max(axis=2) < face["dark"]
        line = int(np.argmax(dark.sum(axis=1)))
        dark[:max(0, line - 4)] = False
        dark[line + 5:] = False
        want["mouth"] = dark
        clip = np.zeros_like(dark)
        clip[:, left:right_] = True
    elif ctx.get("mouth"):  # a human's mouth: its dark line as the close-up shows it
        want["mouth"] = patch("mouth", ctx["mouth"])
        clip = np.ones(sub.shape[:2], dtype=bool)
    if ctx["nose"]:
        want["nose"] = patch("nose", [ctx["nose"]], mirror=True)
    if ctx.get("brows"):
        shade = np.zeros(sub.shape[:2], dtype=bool)
        for cols in ctx["brows"]:
            for x, yt, yb in cols:
                if 0 <= x - x0 < shade.shape[1]:
                    shade[max(0, yt - y0):max(0, yb - y0), x - x0] = True
        want["brow"] = shade
    scores, fix, lines = {}, {}, []
    picture = np.full(sub.shape[:2] + (3,), 0.93, dtype=np.float32)
    picture[ids >= 0] = (0.84, 0.84, 0.84)

    def boxes(m):
        """Left and right half of a mask: (centre x, centre y, width, height) each, in pixels."""
        out = []
        cx = (origin[0] * f - x0)
        for part in (m[:, :int(cx)], m[:, int(cx):]):
            ys, xs = np.where(part)
            if not len(ys):
                return None
            out.append((xs.mean() + (0 if not out else int(cx)), ys.mean(), xs.max() - xs.min() + 1.0, ys.max() - ys.min() + 1.0))
        return out

    m = s / f  # metres per pixel of the picture
    for key, ref_mask in want.items():
        got = seen == FEATURES.index(key)
        if key == "mouth":
            got = got & clip
        if key == "brow":  # the upper half of the eye's dark rim is one shape with the shadow under the brow
            eye_rows = np.where(seen == FEATURES.index("eye"))[0]
            if len(eye_rows) and not ctx.get("brow_alone"):  # (a human's brow is hair, apart from the eye)
                upper = seen == FEATURES.index("rim")
                upper[int(eye_rows.mean()):] = False
                got = got | upper
        both = float((got & ref_mask).sum())
        scores[key] = both / max(1.0, float((got | ref_mask).sum()))
        picture[got & ref_mask] = (0.45, 0.45, 0.45)
        picture[ref_mask & ~got] = (0.9, 0.2, 0.15)
        picture[got & ~ref_mask] = (0.15, 0.35, 0.95)
        if key == "brow":  # an eye sits under its brow: how much of the model's eye is clear of the sheet's shadow
            eye = seen == FEATURES.index("eye")
            scores["eye_clear"] = 1.0 - float((eye & ref_mask).sum()) / max(1.0, float(eye.sum()))
            a, c = boxes(got), boxes(ref_mask)
            if a and c:
                fix[key] = (((a[0][1] + a[1][1]) - (c[0][1] + c[1][1])) / 2 * m, (c[0][3] + c[1][3]) / (a[0][3] + a[1][3]))
        elif key in ("eye", "tusk"):
            a, c = boxes(got), boxes(ref_mask)
            if a and c:
                dx = ((c[1][0] - c[0][0]) - (a[1][0] - a[0][0])) / 2 * m      # further apart
                dz = ((a[0][1] + a[1][1]) - (c[0][1] + c[1][1])) / 2 * m      # picture y runs down
                fix[key] = (dx, dz, (c[0][2] + c[1][2]) / (a[0][2] + a[1][2]), (c[0][3] + c[1][3]) / (a[0][3] + a[1][3]))
        else:
            ya, xa_ = np.where(got)
            yc, xc = np.where(ref_mask)
            if len(ya) and len(yc):
                width = (xc.max() - xc.min() + 1.0) / (xa_.max() - xa_.min() + 1.0)
                if key == "nose":  # compare the mean width over the rows both have
                    rows_ = [y for y in np.unique(ya) if (yc == y).any()]
                    if rows_:
                        width = float(np.mean([(xc[yc == y].max() - xc[yc == y].min() + 1.0) for y in rows_]) / np.mean([(xa_[ya == y].max() - xa_[ya == y].min() + 1.0) for y in rows_]))
                fix[key] = ((ya.mean() - yc.mean()) * m, width)
    ref = refs.get("b")
    if ref:
        zs = [p[0] for p in feat["profile"]]
        tip = min(p[1] for p in feat["profile"])
        lo, hi = (0.0, tip - 0.012, zs[0]), (0.0, tip + face.get("strip", 30) * k, zs[-1])
        scores["profile"] = animal_ref.region(ref, tris, lo, hi)
        v = ref.views["side"]
        (xa, ya), (xb, yb) = ref.at("side", lo), ref.at("side", hi)
        cut_ = (slice(int(min(ya, yb)), int(max(ya, yb))), slice(int(min(xa, xb)), int(max(xa, xb))))
        model = (animal_ref.raster(v, tris, ref.mask.shape) >= 0)[cut_]
        small, big = float((ref.mask[cut_] & ~model).sum()), float((model & ~ref.mask[cut_]).sum())
        fix["profile"] = (small - big) / max(1.0, float(ref.mask[cut_].sum()))  # > 0: the model's face is too flat
        tile = np.full(model.shape + (3,), 0.93, dtype=np.float32)
        tile[model & ref.mask[cut_]] = (0.45, 0.45, 0.45)
        tile[ref.mask[cut_] & ~model] = (0.9, 0.2, 0.15)
        tile[model & ~ref.mask[cut_]] = (0.15, 0.35, 0.95)
        hh = max(picture.shape[0], tile.shape[0])
        joined = np.full((hh, picture.shape[1] + tile.shape[1] + 8, 3), 1.0, dtype=np.float32)
        joined[:picture.shape[0], :picture.shape[1]] = picture
        joined[:tile.shape[0], picture.shape[1] + 8:] = tile
        picture = joined
    if look:
        # The look: the model's own colours seen from the front against the close-up, pixel by pixel.
        b.bm.normal_update()
        bmesh.ops.recalc_face_normals(b.bm, faces=b.bm.faces)
        b.bm.faces.index_update()
        tint = {}
        for faces, color in b.jobs:
            for fc in faces:
                if fc.is_valid:
                    tint[fc.index] = color(fc.calc_center_median(), fc.normal) if callable(color) else color
        kept_ = np.where(near)[0]
        shown = np.zeros(sub.shape[:2] + (3,), dtype=np.float32)
        fill = ids >= 0
        table = np.array([tuple(tint.get(int(n), (0, 0, 0)))[:3] for n in kept_], dtype=np.float32)
        shown[fill] = table[ids[fill]]
        ground_c = np.median(img[:12, :12, :3].reshape(-1, 3), axis=0)
        both = fill & (np.abs(sub - ground_c).max(axis=2) > 0.08)
        off = np.abs(shown - sub).max(axis=2)
        scores["look"] = float((off[both] < 0.12).mean()) if both.any() else 0.0
        pair = np.full((sub.shape[0], 2 * sub.shape[1] + 8, 3), 1.0, dtype=np.float32)
        pair[:, :sub.shape[1]] = np.where(fill[:, :, None], shown, 0.93)
        pair[:, sub.shape[1] + 8:] = sub
        hh = max(picture.shape[0], pair.shape[0])
        joined = np.full((hh, picture.shape[1] + pair.shape[1] + 8, 3), 1.0, dtype=np.float32)
        joined[:picture.shape[0], :picture.shape[1]] = picture
        joined[:pair.shape[0], picture.shape[1] + 8:] = pair
        picture = joined
    for key, value in scores.items():
        lines.append("%-8s %5.1f%%  (bar %2.0f%%)  %s" % (key, 100 * value, 100 * PASS[key], "ok" if value >= PASS[key] else "FAILS"))
    if path:
        animal_ref.save_image(path, np.repeat(np.repeat(picture, 3, axis=0), 3, axis=1))
    return scores, fix, lines


def corrected(adjust, fix, style, damp=0.7):
    """The judge's findings as the next build's corrections (each moves `damp` of the way)."""
    new = dict(adjust)
    for key in ("eye", "tusk"):
        if key in fix:
            dx, dz, sw, sh = fix[key]
            old = adjust.get(key, (0.0, 0.0, style["eye_size"] if key == "eye" else 1.0, style["eye_size"] if key == "eye" else 1.0))
            new[key] = (old[0] + damp * dx, old[1] + damp * dz, old[2] * sw ** damp, old[3] * sh ** damp)
    if "nose" in fix:
        new["nose"] = adjust.get("nose", 1.0) * fix["nose"][1] ** damp
    if "mouth" in fix:
        old = adjust.get("mouth", (0.0, 1.0))
        new["mouth"] = (old[0] + damp * fix["mouth"][0], old[1] * fix["mouth"][1] ** damp)
    if "brow" in fix:
        old = adjust.get("brow", (0.0, 1.0))
        new["brow"] = (old[0] + damp * fix["brow"][0], old[1] * min(1.5, max(0.67, fix["brow"][1])) ** damp)
    # The profile is measured, not tuned: where it fails the mesh cannot follow the line (see the picture).
    return new


def fit_face(spec, refs, images, rounds=6, path=None):
    """Build, judge the face's fragments, correct, build again: until every fragment passes, the mean stops
    rising (going round in circles) or `rounds` are used up. Returns the best builder and the report."""
    adjust, best, report, stale = {}, None, [], 0
    for n in range(rounds):
        b = humanoid(spec, refs, images, adjust)
        scores, fix, lines = judge(b, spec, refs)
        if not scores:
            return b, lines, adjust
        mean = sum(scores.values()) / len(scores)
        failed = [key for key, value in scores.items() if value < PASS[key]]
        report.append("round %d: %s  mean %.1f%%%s" % (n + 1, "  ".join("%s %.1f%%" % (key, 100 * v) for key, v in scores.items()), 100 * mean,
                                                       "" if failed else "  all pass"))
        rank = (-len(failed), mean)  # fewer failing fragments first, then the mean
        if best is None or rank > (best[0][0], best[0][1] + 0.002):
            if best:
                best[1].bm.free()
            best, stale = (rank, b, dict(adjust)), 0
        else:
            b.bm.free()
            stale += 1
        if not failed or stale >= 2:
            if failed:
                report.append("stopped: two rounds without progress (going round in circles); still failing: " + ", ".join(failed))
            break
        adjust = corrected(adjust, fix, spec["face"])
    b = best[1]
    scores, fix, lines = judge(b, spec, refs, path, look=True)
    return b, report + ["best:"] + ["  " + line for line in lines], best[2]


def spread(seed, allowed, steps=10000):
    """Grow a mask through `allowed` pixels, one pixel a step (all that is connected, by default)."""
    m = seed.copy()
    for _ in range(steps):
        g = m.copy()
        g[1:] |= m[:-1]
        g[:-1] |= m[1:]
        g[:, 1:] |= m[:, :-1]
        g[:, :-1] |= m[:, 1:]
        g &= allowed | m
        if (g == m).all():
            break
        m = g
    return m


def judge_gear(b, spec, refs, pal, path=None):
    """Pieces of gear one by one against the dressed sheet, like the face's fragments: where the sheet paints
    the piece's colours (inside the silhouette, around where the model has the piece) against where the model
    shows the piece, in every view of its row of spec["judge"]. Returns ({tag: overlap}, corrections, report
    lines). Colours are compared by hue (a painted facet is lighter or darker than the sampled colour)."""
    ref, table = refs.get("a"), spec.get("judge", [])
    if not ref or not table:
        return {}, {}, []
    worn = {b.pieces.index(n) for n in spec["sets"]["dressed"][1] if n in b.pieces}
    tris, tags = [], []
    for f in b.bm.faces:
        if f[b.piece] in worn:
            vs = [tuple(v.co) for v in f.verts]
            for n in range(1, len(vs) - 1):
                tris.append((vs[0], vs[n], vs[n + 1]))
                tags.append(f[b.tagged])
    tris, tags = np.array(tris), np.array(tags)
    img = ref.img[:, :, :3]
    total = img.sum(axis=2) + 1e-6
    hue = img / total[:, :, None]
    fpx = ref.img.shape[1] / 2000.0
    scores, fix, lines, tiles = {}, {}, [], []
    seen = {}
    for row in table:
        tag = row["tag"]
        if tag not in b.tags:
            continue
        index = b.tags.index(tag)
        like = np.zeros(img.shape[:2], dtype=bool)
        for name in row["colors"]:
            c = np.array(pal[name][:3])
            like |= (np.abs(hue - c / (c.sum() + 1e-6)).max(axis=2) < row.get("tol", 0.035)) & (total > 0.45 * c.sum()) & (total < 1.7 * c.sum())
        like &= ref.mask
        ink = ref.mask & (total < 0.8)  # the drawing's dark outline belongs to the piece it runs around
        parts, boxes = [], {}
        for name in row["views"]:
            v = ref.views[name]
            if name not in seen:
                seen[name] = animal_ref.raster(v, tris, ref.mask.shape)
            ids = seen[name]
            got = np.where(ids >= 0, tags[np.maximum(ids, 0)], -1) == index
            ys, xs = np.where(got)
            if not len(ys):
                continue
            pad = int(max(8 * fpx, 0.3 * max(xs.max() - xs.min(), ys.max() - ys.min())))
            cut_ = (slice(max(0, ys.min() - pad), ys.max() + pad), slice(max(v.x0, xs.min() - pad), min(v.x1, xs.max() + pad)))
            have = got[cut_]
            near = spread(have, np.ones_like(have), int(round(3 * fpx)))
            want = spread(like[cut_] & near, like[cut_])  # only what touches the model's piece: the same colour elsewhere is another thing
            want = spread(want, ink[cut_], int(round(2.5 * fpx)))
            want &= spread(have, np.ones_like(have), int(round(row.get("reach", 7) * fpx)))  # an ear of the same colour is not the cap
            both = float((want & have).sum())
            parts.append((name, both / max(1.0, float((want | have).sum()))))
            cx = ref.at(name, (0.0, 0.0, 0.0))[0] - cut_[1].start
            def box(m):
                yy, xx = np.where(m)
                if len(yy) < 6:
                    return None
                ax = np.abs(xx - cx) if name != "side" else xx + 0.0
                turn = 0.5 * math.atan2(2 * float(np.cov(ax, yy)[0, 1]), float(ax.var() - yy.var()))  # its long axis in the picture
                return (float(ax.mean()), float(yy.mean()), float(len(yy)), float(yy.max() - yy.min() + 1.0), float(yy.min()), turn)
            boxes[name] = (box(have), box(want))
            tile = np.full(want.shape + (3,), 0.93, dtype=np.float32)
            tile[ref.mask[cut_]] = (0.84, 0.84, 0.84)
            tile[want & have] = (0.45, 0.45, 0.45)
            tile[want & ~have] = (0.9, 0.2, 0.15)
            tile[have & ~want] = (0.15, 0.35, 0.95)
            tiles.append(tile)
        if not parts:
            continue
        scores[tag] = sum(v for _, v in parts) / len(parts)
        bar = row.get("bar", 0.6)
        lines.append("%-10s %5.1f%%  (bar %2.0f%%)  %s   [%s]" % (tag, 100 * scores[tag], 100 * bar, "ok" if scores[tag] >= bar else "FAILS",
                                                                "  ".join("%s %.0f%%" % (name, 100 * v) for name, v in parts)))
        front, side = boxes.get("front"), boxes.get("side")
        if front and front[0] and front[1]:
            have, want = front
            out = {"scale": min(1.25, max(0.8, math.sqrt(want[2] / have[2]))), "length": min(1.3, max(0.77, want[3] / have[3])),
                   "shift": [0.0, (want[1] - have[1]) / fpx, (want[0] - have[0]) / fpx], "top": (want[4] - have[4]) / fpx, "turn": want[5] - have[5],
                   "grow": (math.sqrt(want[2] / have[2]) - 1.0) * math.sqrt(have[2] / math.pi) * ref.views["front"].mpp}
            if side and side[0] and side[1]:
                out["shift"][0] = (side[1][0] - side[0][0]) / fpx
            fix[tag] = out
    if path and tiles:
        h = max(t.shape[0] for t in tiles)
        sheet = np.full((h, sum(t.shape[1] + 6 for t in tiles), 3), 1.0, dtype=np.float32)
        x = 0
        for t in tiles:
            sheet[:t.shape[0], x:x + t.shape[1]] = t
            x += t.shape[1] + 6
        animal_ref.save_image(path, np.repeat(np.repeat(sheet, 2, axis=0), 2, axis=1))
    return scores, fix, lines


def fit_gear(spec, refs, images, adjust, rounds=5, path=None):
    """The same loop for the gear: build, judge every tagged piece, correct size and place (pauldrons) or
    length (cloth), build again; stops like fit_face. Returns the best builder and the report."""
    bars = {row["tag"]: row.get("bar", 0.6) for row in spec.get("judge", [])}
    pal = palette(spec, refs)[0]
    adjust, best, report, stale = dict(adjust), None, [], 0
    for n in range(rounds):
        b = humanoid(spec, refs, images, adjust)
        scores, fix, lines = judge_gear(b, spec, refs, pal)
        if not scores:
            return b, lines
        mean = sum(scores.values()) / len(scores)
        failed = [key for key, value in scores.items() if value < bars[key]]
        report.append("round %d: %s  mean %.1f%%%s" % (n + 1, "  ".join("%s %.1f%%" % (key, 100 * v) for key, v in scores.items()), 100 * mean,
                                                       "" if failed else "  all pass"))
        rank = (-len(failed), mean)
        if best is None or rank > (best[0][0], best[0][1] + 0.002):
            if best:
                best[1].bm.free()
            best, stale = (rank, b), 0
        else:
            b.bm.free()
            stale += 1
        if not failed or stale >= 2:
            if failed:
                report.append("stopped: two rounds without progress (going round in circles); still failing: " + ", ".join(failed))
            break
        gear = {key: dict(value) for key, value in adjust.get("gear", {}).items()}
        for tag in failed:
            if tag in fix:
                old = gear.get(tag, {"scale": 1.0, "length": 1.0, "shift": (0.0, 0.0, 0.0), "top": 0.0, "grow": 0.0, "turn": 0.0})
                gear[tag] = {"scale": old["scale"] * fix[tag]["scale"] ** 0.7, "length": old["length"] * fix[tag]["length"] ** 0.7,
                             "shift": tuple(o + 0.7 * d for o, d in zip(old["shift"], fix[tag]["shift"])),
                             "top": old["top"] + 0.7 * fix[tag]["top"], "grow": old["grow"] + 0.7 * fix[tag]["grow"],
                             "turn": old["turn"] + 0.7 * fix[tag]["turn"]}
        adjust = dict(adjust, gear=gear)
    b = best[1]
    scores, fix, lines = judge_gear(b, spec, refs, pal, path)
    return b, report + ["best:"] + ["  " + line for line in lines]


# ---------------------------------------------------------------------------------------------------------
# Goblin

def goblin_spec():
    def skin(pal, z, k):
        """Zones painted by place: light belly, pale knees, dark undersides."""
        def colour(c, n):
            if n.y < -0.45 and abs(c.x) < 40 * k and z(486) < c.z < z(418):
                return pal["skin_light"].lerp(pal["skin"], 0.35)
            if n.y < -0.3 and z(606) < c.z < z(580) and abs(c.x) > 30 * k:
                return pal["knee"]
            return pal["skin_light"].lerp(pal["skin"], 0.6) if n.z > 0.55 else pal["skin_dark"] if n.z < -0.45 else pal["skin"]
        return colour

    A, B = "a", "b"
    return {
        "sheets": {"b": "concept-art/referencje/ref_humanoid_goblin_b.jpg", "a": "concept-art/referencje/ref_humanoid_goblin_a.jpg",
                   "c": "concept-art/referencje/ref_humanoid_goblin_c.jpg"},
        "sheet": (645, 0.0025),  # side view: column of the spine, metres per pixel (1.2 m tall)
        "ground": 695.0,
        # T-pose: the hands of one view reach over the next, so the views' columns are given
        "columns": {"b": [(0, 540), (540, 725), (725, 1300), (1400, 2000)], "a": [(0, 540), (540, 725), (725, 1262), (1262, 1700)]},
        "blank": {"b": [], "a": [(1140, 420, 1262, 560)]},  # the top view's hand under the back view's
        "head": ((540, 200), (720, 350)),
        "pal": {
            "skin": ("9da44c", B, (372, 368, 420, 388)), "skin_light": ("b3b661", B, (255, 440, 295, 470)), "skin_dark": ("=skin", 0.8), "shade": ("=skin", 0.5),
            "cheek": ("=skin", 1.08), "knee": ("b09a5a", B, (218, 583, 236, 598)), "ear_in": ("c08a66", B, (178, 262, 212, 282)),
            "nose": ("c79370", B, (270, 292, 281, 310)), "mouth": "4a4a2a", "eye": "e2a31c", "pupil": "3a1c0c", "tooth": "e6dcb8", "nail": "b9a769",
            "cloth": ("5d4030", B, (255, 510, 295, 560)), "cloth_dark": ("=cloth", 0.82),
            "leather": ("7a4d32", A, (236, 402, 262, 430)), "leather_dark": ("=leather", 0.78), "leather_light": ("=leather", 1.22),
            "crown": ("8a5a3a", A, (238, 216, 262, 240)), "iron": ("8b8c90", A, (196, 352, 226, 372)), "iron_light": ("=iron", 1.25),
            "iron_dark": ("=iron", 0.68), "red": ("8e3d2e", A, (262, 520, 290, 560)), "red_dark": ("=red", 0.8),
            "skirt": ("6f5238", A, (214, 506, 240, 528)), "skirt_dark": ("=skirt", 0.82), "wrap": ("8e785a", A, (212, 612, 238, 650)),
            "wrap_dark": ("=wrap", 0.78),
            # the alternative pieces have no sheet: colours by hand, kept close to the sheet's dull browns
            "wood": "6b4a2c", "wood_dark": ("=wood", 0.72), "wood_light": ("=wood", 1.25), "bone": "d2c8a4", "bone_dark": ("=bone", 0.8),
            "fur": "6a5846", "fur_dark": ("=fur", 0.72), "fur_light": ("=fur", 1.25), "tunic": "7d6b40", "tunic_dark": ("=tunic", 0.8),
            "rope": "a48e5e", "rope_dark": ("=rope", 0.75), "hood": "4c5661", "hood_dark": ("=hood", 0.78), "rust": "7b4c36",
        },
        "skin": skin,
        "shapes": {"head": boxy(2.7), "chest": boxy(2.5), "spine": boxy(2.3), "hips": boxy(2.3)},
        "spacing": {"hips": 12, "spine": 12, "chest": 12, "neck": 8, "head": 7, "leg_upper": 12, "leg_lower": 10, "foot": 10},
        "tolerance": {"hips": 2.5, "spine": 2.5, "chest": 2.5, "neck": 2.0, "head": 1.5, "leg_upper": 2.5, "leg_lower": 2.0, "foot": 2.0},
        # Hips to the top of the head: [px, py, half width, back, front, flags, bone]. No reading where an ear
        # (back) or the nose (front) is in the way.
        "trunk": [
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
        ],
        # Hip to ankle: [px, py, half width, back, front, flags, bone, sideways]
        "leg": [
            [647, 506, 27, 30, 30, "", "leg_upper", 32],
            [645, 545, 25, 27, 28, "x", "leg_upper", 44],
            [641, 592, 19, 20, 20, "tbx", "leg_lower", 54],
            [652, 622, 17, 21, 20, "tbx", "leg_lower", 53],
            [656, 660, 13, 16, 16, "tbx", "leg_lower", 49],
            [657, 678, 12, 15, 15, "", "leg_lower", 50],
        ],
        # Heel to toes, one shape: [px, height above the ground, half width, up, down, flags, bone, sideways]
        "foot": [
            [676, 14, 13, 9, 13, "", "foot", 50],
            [652, 16, 16, 14, 15, "t", "foot", 52],
            [622, 12, 21, 10, 11, "t", "foot", 55],
            [598, 9, 27, 8, 8, "t", "foot", 58],
            [585, 7, 26, 6, 6, "", "foot", 58],
        ],
        # Shoulder to fingertips: [sideways px, py, side-view px, radius up, down, front-back, flags, bone].
        # The four fingers are one mitten with its own bone.
        "arm": [
            [48, 372, 657, 18, 18, 18, "", "arm_upper"],
            [78, 373, 657, 20, 19, 19, "", "arm_upper"],
            [100, 377, 656, 17, 17, 16, "v", "arm_upper"],
            [128, 380, 655, 15, 15, 14, "v", "arm_lower"],
            [155, 380, 654, 16, 16, 14, "v", "arm_lower"],
            [180, 381, 653, 10, 10, 11, "v", "arm_lower"],
            [192, 380, 652, 8, 8, 15, "", "hand"],
            [207, 379, 651, 8, 7.5, 20, "", "hand"],
            [221, 379, 651, 7, 6.5, 20, "", "fingers"],
            [240, 380, 651, 6, 5.5, 19, "", "fingers"],
            [254, 381, 651, 4, 4, 14, "", "fingers"],
        ],
        "hand": {"thumb": [(641, 383, 197, 6.0), (627, 388, 211, 5.5), (618, 393, 224, 3.8)],  # (side px, py, sideways, radius)
                 "nails": [(583, 9, 41, 5.5), (580, 9, 58, 6.0), (583, 9, 75, 5.5)]},        # toes: (side px, height, sideways, radius)
        "ear": {"base": (654, 283, 36), "tip": (708, 247, 123), "facing": (0.3, -1.0, 0.1), "width": 26, "depth": 12,
                "colors": {"back": "skin", "rim": "skin_light", "inside": "ear_in", "tip": "skin"},
                "shape": [(0.0, 0.9), (0.15, 1.0), (0.4, 0.78), (0.7, 0.44), (0.9, 0.18), (1.0, 0.05)]},
        "face": {
            "box_b": (228, 255, 322, 345), "box_c": (1050, 250, 1240, 445),  # the face on sheet B's front view / on sheet C
            "rgb": {"eye": (0.88, 0.62, 0.12), "tusk": (0.92, 0.86, 0.68), "nose": (0.76, 0.55, 0.42)},
            "tol": {"eye": 0.22, "tusk": 0.16, "nose": 0.10}, "dark": 0.30,  # mouth: darker than this on every channel
            "strip": 30,  # the side profile is judged in a strip this many px deep behind the nose's tip
            # hand numbers, used where the sheets give nothing (pixels of the side sheet)
            "eye": (24, 278, 8.5, 5.3), "tusk": (17, 324, 306, 3.8), "nose": (11.5, 272, 312), "tip": (549, 311),
            "slant": -0.35, "eye_size": 1.0,
            # the face's one mesh: half width, rows (top, bottom) and grid step in px; heights of its bumps and dents in px
            "half": 38, "rows": (250, 347), "step": 5.5, "brow": 6.0, "brow_at": 1.6, "cheek": 3.5, "merge": 10, "brow_dark": 0.30,
            # the face's front line without a sheet: (py, px) of the side view
            "profile": [(238, 584), (252, 578), (265, 573), (278, 574), (295, 560), (311, 549), (314, 571), (320, 573), (330, 576), (340, 580), (347, 590)],
        },
        "bare": [
            {"name": "loincloth", "kind": "layer", "on": "trunk", "py": (503, 480), "grow": 0.007, "color": "cloth"},
            {"name": "loincloth", "kind": "drape", "py": 499, "grow": 0.010, "arc": (-90, 36), "cols": 7, "length": 104, "point": 0.5, "ragged": 0.22,
             "wave": 0.006, "lean": 0.03, "rows": 4, "color": "cloth", "fold": "cloth_dark"},
            {"name": "loincloth", "kind": "drape", "py": 499, "grow": 0.010, "arc": (90, 36), "cols": 7, "length": 100, "point": 0.5, "ragged": 0.22,
             "wave": 0.006, "lean": 0.03, "rows": 4, "color": "cloth_dark", "fold": "cloth"},
        ],
        "gear": [
            {"name": "jerkin", "kind": "layer", "on": "trunk", "py": (441, 352), "grow": 0.011, "color": "leather", "read": True, "cap": 0.12},
            {"name": "jerkin", "kind": "rod", "pts": [(-8, 398, 5, 2.2), (8, 398, 5, 2.2)], "color": "leather_dark", "bone": "chest"},
            {"name": "jerkin", "kind": "rod", "pts": [(-8, 410, 5, 2.2), (8, 410, 5, 2.2)], "color": "leather_dark", "bone": "chest"},
            {"name": "belt", "kind": "layer", "on": "trunk", "py": (501, 479), "grow": 0.014, "color": "leather_dark", "read": True},
            {"name": "belt", "kind": "plate", "face": "front", "pts": [(-22, 482), (22, 482), (22, 514), (-22, 514)], "out": 7, "thick": 3.5,
             "color": "iron", "bone": "hips"},
            {"name": "belt", "kind": "plate", "face": "front", "pts": [(-13, 489), (13, 489), (13, 507), (-13, 507)], "out": 9, "thick": 2.5,
             "color": "leather_dark", "bone": "hips"},
            # the skirt hangs at the sides; front and back are left to the red flap
            {"name": "skirt", "kind": "drape", "py": 499, "grow": 0.014, "arc": (0, 60), "cols": 6, "length": 46, "ragged": 0.5, "flare": 0.026, "wave": 0.006,
             "color": "skirt", "fold": "skirt_dark"},
            {"name": "skirt", "kind": "drape", "py": 499, "grow": 0.014, "arc": (180, 60), "cols": 6, "length": 46, "ragged": 0.5, "flare": 0.026, "wave": 0.006,
             "color": "skirt", "fold": "skirt_dark"},
            {"name": "skirt", "tag": "flap", "kind": "drape", "py": 504, "grow": 0.018, "arc": (-90, 32), "cols": 7, "length": 96, "point": 0.5, "ragged": 0.2,
             "wave": 0.006, "lean": 0.015, "rows": 4, "color": "red", "fold": "red_dark"},
            {"name": "skirt", "tag": "flap", "kind": "drape", "py": 504, "grow": 0.018, "arc": (90, 32), "cols": 7, "length": 92, "point": 0.5, "ragged": 0.2,
             "wave": 0.006, "lean": 0.015, "rows": 4, "color": "red_dark", "fold": "red"},
            {"name": "cap", "tag": "cap", "kind": "layer", "on": "trunk", "py": (262, 215), "grow": 0.011, "lift": 0.018, "color": "crown", "read": True, "cap": 0.4},
            {"name": "cap", "tag": "cap", "kind": "layer", "on": "trunk", "py": (264, 247), "grow": 0.019, "color": "iron", "read": True},
            {"name": "cap", "tag": "cap", "kind": "layer", "on": "trunk", "py": (250, 215), "grow": 0.026, "lift": 0.018, "hw": 8, "color": "iron_light", "cap": 0.4},
            {"name": "cap", "tag": "cap", "kind": "plate", "face": "side", "pts": [(612, 258), (641, 258), (641, 318), (627, 336), (612, 318)], "out": -2, "thick": 5,
             "color": "leather_dark", "bone": "head", "mirror": True},
            {"name": "pauldrons", "tag": "pauldrons", "kind": "pauldron", "at": (659, 371, 64), "axis": (0.5, 0, 0.87), "along": 41, "across": 45, "height": 25,
             "colors": ("iron_light", "iron", "iron_light", "iron_dark"), "bone": "arm_upper", "mirror": True},
            {"name": "bracers", "kind": "band", "lat": (135, 182), "grow": 4, "color": "leather_dark", "mirror": True},
            {"name": "bracers", "kind": "band", "lat": (135, 147), "grow": 6.5, "color": "leather_light", "mirror": True},
            {"name": "bracers", "kind": "band", "lat": (169, 182), "grow": 5.5, "color": "leather", "mirror": True},
            {"name": "wraps", "kind": "layer", "on": "leg", "py": (656, 604), "grow": 0.008, "color": "wrap", "read": True, "mirror": True},
            {"name": "wraps", "kind": "layer", "on": "leg", "py": (623, 613), "grow": 0.012, "color": "wrap_dark", "mirror": True},
            {"name": "wraps", "kind": "layer", "on": "leg", "py": (645, 635), "grow": 0.012, "color": "wrap_dark", "mirror": True},
            # --- alternatives, one or two for every slot (no sheet: drawn by hand in the dressed sheet's manner) ---
            # head: a cloth hood with a tip and a neck cloth / an iron pot with horns
            {"name": "hood", "kind": "layer", "on": "trunk", "py": (268, 215), "grow": 0.012, "lift": 0.012, "color": "hood", "cap": 0.4},
            {"name": "hood", "kind": "layer", "on": "trunk", "py": (270, 258), "grow": 0.019, "color": "hood_dark"},
            {"name": "hood", "kind": "stick", "pts": [(660, 226, 0, 15), (688, 232, 0, 11), (708, 250, 0, 6), (714, 272, 0, 1.5)], "color": "hood", "bone": "head", "n": 6},
            {"name": "hood", "kind": "drape", "py": 268, "grow": 0.016, "arc": (90, 58), "cols": 7, "length": 62, "point": 0.25, "ragged": 0.3,
             "wave": 0.005, "rows": 3, "color": "hood_dark", "fold": "hood", "bone": "head"},
            {"name": "pot", "kind": "layer", "on": "trunk", "py": (266, 215), "grow": 0.013, "lift": 0.012, "color": "iron_dark", "cap": 0.4},
            {"name": "pot", "kind": "layer", "on": "trunk", "py": (270, 258), "grow": 0.023, "color": "iron"},
            {"name": "pot", "kind": "layer", "on": "trunk", "py": (236, 215), "grow": 0.022, "lift": 0.012, "hw": 7, "color": "rust", "cap": 0.4},
            {"name": "pot", "kind": "stick", "pts": [(637, 246, 38, 7.5), (637, 236, 56, 6.5), (636, 218, 66, 4.5), (634, 196, 64, 1.0)], "color": "bone",
             "bone": "head", "mirror": True},
            {"name": "pot", "kind": "stick", "pts": [(637, 250, 36, 9.5), (637, 243, 46, 9.5)], "color": "iron", "bone": "head", "mirror": True, "cap": 0.1},
            # torso: a rough tunic with a shoulder strap / an iron breastplate
            {"name": "tunic", "kind": "layer", "on": "trunk", "py": (474, 352), "grow": 0.010, "color": "tunic", "cap": 0.12},
            {"name": "tunic", "kind": "drape", "py": 470, "grow": 0.012, "cols": 10, "length": 26, "ragged": 0.55, "flare": 0.018, "wave": 0.005,
             "rows": 2, "color": "tunic", "fold": "tunic_dark"},
            {"name": "tunic", "kind": "rod", "pts": [(-40, 366, 4, 3.6), (-22, 388, 4, 3.6), (2, 416, 4, 3.6), (26, 444, 4, 3.6), (40, 462, 4, 3.6)],
             "color": "leather_dark", "bone": "chest"},
            {"name": "tunic", "kind": "plate", "face": "front", "pts": [(-8, 408), (8, 408), (8, 424), (-8, 424)], "out": 8, "thick": 3, "color": "iron", "bone": "chest"},
            {"name": "breastplate", "kind": "layer", "on": "trunk", "py": (446, 358), "grow": 0.016, "color": "iron", "cap": 0.12},
            {"name": "breastplate", "kind": "layer", "on": "trunk", "py": (450, 440), "grow": 0.022, "color": "iron_dark"},
            {"name": "breastplate", "kind": "layer", "on": "trunk", "py": (372, 362), "grow": 0.021, "color": "iron_dark"},
            {"name": "breastplate", "kind": "rod", "pts": [(0, 374, 7, 4.0), (0, 404, 9, 5.0), (0, 438, 7, 4.0)], "color": "iron_light", "bone": "chest"},
            {"name": "breastplate", "kind": "rod", "pts": [(-26, 392, 7, 2.6), (-12, 392, 7, 2.6)], "color": "rust", "bone": "chest"},
            {"name": "breastplate", "kind": "rod", "pts": [(14, 420, 7, 2.6), (28, 414, 7, 2.6)], "color": "rust", "bone": "chest"},
            # shoulders: leather pads with a bone spike / one big spiked plate on the left with its strap
            {"name": "pads", "kind": "pauldron", "at": (659, 372, 66), "axis": (0.5, 0, 0.87), "along": 33, "across": 37, "height": 15,
             "colors": ("leather_dark", "leather", "leather_light", "leather_dark"), "bone": "arm_upper", "mirror": True},
            {"name": "pads", "kind": "stick", "pts": [(659, 364, 70, 5.5), (659, 350, 78, 3.6), (659, 336, 86, 0.6)], "color": "bone", "bone": "arm_upper", "mirror": True},
            {"name": "spike", "kind": "pauldron", "at": (659, 370, 66), "axis": (0.5, 0, 0.87), "along": 50, "across": 52, "height": 30,
             "colors": ("rust", "iron_dark", "iron", "iron_dark"), "bone": "arm_upper", "side": "l"},
            {"name": "spike", "kind": "stick", "pts": [(659, 350, 78, 6.0), (659, 332, 88, 3.5), (659, 316, 97, 0.6)], "color": "iron_light", "bone": "arm_upper", "side": "l"},
            {"name": "spike", "kind": "stick", "pts": [(632, 362, 76, 5.0), (616, 350, 84, 3.0), (602, 340, 91, 0.6)], "color": "iron_light", "bone": "arm_upper", "side": "l"},
            {"name": "spike", "kind": "stick", "pts": [(686, 362, 76, 5.0), (702, 350, 84, 3.0), (716, 340, 91, 0.6)], "color": "iron_light", "bone": "arm_upper", "side": "l"},
            {"name": "spike", "kind": "rod", "pts": [(44, 372, 4, 3.4), (20, 396, 4, 3.4), (-8, 424, 4, 3.4), (-34, 446, 4, 3.4)], "color": "leather_dark", "bone": "chest"},
            # waist: a rope with long cloths front and back / a fur kilt with teeth on the belt
            {"name": "rope", "kind": "layer", "on": "trunk", "py": (500, 488), "grow": 0.013, "color": "rope"},
            {"name": "rope", "kind": "rod", "pts": [(-8, 492, 6, 4.5), (8, 496, 6, 4.5)], "color": "rope_dark", "bone": "hips"},
            {"name": "rope", "kind": "rod", "pts": [(6, 498, 7, 2.4), (10, 516, 8, 2.4), (9, 534, 8, 1.2)], "color": "rope", "bone": "hips"},
            {"name": "rope", "kind": "drape", "py": 497, "grow": 0.014, "arc": (-90, 26), "cols": 5, "length": 122, "ragged": 0.18, "wave": 0.006,
             "lean": 0.012, "rows": 4, "color": "tunic", "fold": "tunic_dark"},
            {"name": "rope", "kind": "drape", "py": 497, "grow": 0.014, "arc": (90, 30), "cols": 5, "length": 112, "ragged": 0.25, "wave": 0.006,
             "lean": 0.012, "rows": 4, "color": "tunic_dark", "fold": "tunic"},
            {"name": "kilt", "kind": "layer", "on": "trunk", "py": (502, 482), "grow": 0.015, "color": "leather"},
            {"name": "kilt", "kind": "drape", "py": 499, "grow": 0.015, "cols": 13, "length": 62, "ragged": 0.6, "flare": 0.034, "wave": 0.008,
             "rows": 3, "color": "fur", "fold": "fur_dark"},
            {"name": "kilt", "kind": "drape", "py": 497, "grow": 0.021, "cols": 13, "length": 24, "ragged": 0.7, "flare": 0.016, "wave": 0.006,
             "rows": 2, "color": "fur_light", "fold": "fur"},
            {"name": "kilt", "kind": "rod", "pts": [(-26, 506, 13, 3.4), (-27, 530, 14, 0.5)], "color": "bone", "bone": "hips"},
            {"name": "kilt", "kind": "rod", "pts": [(-14, 507, 13, 3.8), (-14, 536, 14, 0.5)], "color": "bone", "bone": "hips"},
            {"name": "kilt", "kind": "rod", "pts": [(-2, 507, 13, 3.4), (-1, 529, 14, 0.5)], "color": "bone_dark", "bone": "hips"},
            # arms: cloth wraps / iron vambraces with spikes
            {"name": "armwraps", "kind": "band", "lat": (112, 182), "grow": 3, "color": "wrap", "mirror": True},
            {"name": "armwraps", "kind": "band", "lat": (112, 130), "grow": 5, "color": "wrap_dark", "mirror": True},
            {"name": "armwraps", "kind": "band", "lat": (169, 182), "grow": 5, "color": "wrap_dark", "mirror": True},
            {"name": "vambraces", "kind": "band", "lat": (126, 182), "grow": 4.5, "color": "iron", "mirror": True},
            {"name": "vambraces", "kind": "band", "lat": (124, 138), "grow": 7, "color": "iron_dark", "mirror": True},
            {"name": "vambraces", "kind": "band", "lat": (169, 182), "grow": 6.5, "color": "iron_dark", "mirror": True},
            {"name": "vambraces", "kind": "stick", "pts": [(655, 364, 142, 4.0), (655, 348, 142, 0.5)], "color": "iron_light", "bone": "arm_lower", "mirror": True, "n": 4},
            {"name": "vambraces", "kind": "stick", "pts": [(654, 364, 162, 4.0), (654, 348, 162, 0.5)], "color": "iron_light", "bone": "arm_lower", "mirror": True, "n": 4},
            # legs: leather greaves with an iron knee / fur boots tied with rope
            {"name": "greaves", "kind": "layer", "on": "leg", "py": (664, 600), "grow": 0.010, "color": "leather", "mirror": True},
            {"name": "greaves", "kind": "layer", "on": "leg", "py": (606, 584), "grow": 0.017, "color": "iron", "mirror": True},
            {"name": "greaves", "kind": "layer", "on": "leg", "py": (664, 654), "grow": 0.015, "color": "leather_dark", "mirror": True},
            {"name": "furboots", "kind": "layer", "on": "leg", "py": (676, 628), "grow": 0.015, "color": "fur", "mirror": True},
            {"name": "furboots", "kind": "layer", "on": "leg", "py": (636, 622), "grow": 0.024, "color": "fur_light", "mirror": True},
            {"name": "furboots", "kind": "layer", "on": "leg", "py": (662, 655), "grow": 0.019, "color": "rope", "mirror": True},
            # weapons, in the right hand: under the palm, pointing forward (the fingers close on them in the clips). A blade lies flat in
            # the T-pose with its edge away from the shoulder: once the arm hangs, the edge points down and away from the body
            {"name": "club", "kind": "stick", "pts": [(686, 392, 222, 4.6), (650, 392, 222, 4.0), (606, 391, 222, 6.0), (560, 389, 222, 11.5),
                                                      (522, 388, 222, 15.0), (500, 388, 222, 12.5)], "color": "wood", "bone": "hand", "side": "r", "n": 6, "cap": 0.35},
            {"name": "club", "kind": "stick", "pts": [(668, 392, 222, 5.4), (634, 392, 222, 5.2)], "color": "leather_dark", "bone": "hand", "side": "r", "n": 6, "cap": 0.05},
            {"name": "club", "kind": "stick", "pts": [(566, 389, 222, 12.0), (554, 389, 222, 13.2)], "color": "iron_dark", "bone": "hand", "side": "r", "n": 6, "cap": 0.05},
            {"name": "club", "kind": "stick", "pts": [(528, 378, 222, 4.0), (528, 356, 222, 0.5)], "color": "iron_light", "bone": "hand", "side": "r", "n": 4},
            {"name": "club", "kind": "stick", "pts": [(516, 398, 222, 4.0), (516, 420, 222, 0.5)], "color": "iron_light", "bone": "hand", "side": "r", "n": 4},
            {"name": "club", "kind": "stick", "pts": [(522, 388, 232, 4.0), (522, 388, 254, 0.5)], "color": "iron_light", "bone": "hand", "side": "r", "n": 4},
            {"name": "club", "kind": "stick", "pts": [(512, 388, 212, 4.0), (512, 388, 190, 0.5)], "color": "iron_light", "bone": "hand", "side": "r", "n": 4},
            {"name": "cleaver", "kind": "stick", "pts": [(682, 391, 222, 4.4), (672, 390, 222, 3.6), (630, 390, 222, 3.8)], "color": "wood_dark", "bone": "hand", "side": "r", "n": 6},
            {"name": "cleaver", "kind": "stick", "pts": [(632, 390, 222, 5.6), (624, 390, 222, 5.6)], "color": "iron_dark", "bone": "hand", "side": "r", "n": 6, "cap": 0.1},
            {"name": "cleaver", "kind": "slab", "pts": [(628, 391, 212), (566, 391, 204), (540, 391, 200), (530, 391, 216), (538, 391, 240), (628, 391, 236)],
             "thick": 4.5, "color": "iron", "bone": "hand", "side": "r"},
            {"name": "cleaver", "kind": "slab", "pts": [(622, 391, 232), (540, 391, 234), (530, 391, 244), (548, 391, 252), (626, 391, 246)],
             "thick": 2.2, "color": "iron_light", "bone": "hand", "side": "r"},
            {"name": "cleaver", "kind": "slab", "pts": [(560, 391, 200), (540, 391, 192), (526, 391, 198), (530, 391, 216)],
             "thick": 3.4, "color": "rust", "bone": "hand", "side": "r"},
            {"name": "spear", "kind": "stick", "pts": [(800, 392, 222, 2.8), (700, 391, 222, 3.1), (600, 390, 222, 3.1), (486, 389, 222, 2.8)], "color": "wood",
             "bone": "hand", "side": "r", "n": 5},
            {"name": "spear", "kind": "stick", "pts": [(500, 389, 222, 4.4), (476, 389, 222, 4.4)], "color": "rope", "bone": "hand", "side": "r", "n": 5, "cap": 0.1},
            {"name": "spear", "kind": "stick", "pts": [(482, 389, 222, 3.0, 5.0), (462, 389, 222, 3.4, 12.5), (438, 389, 222, 2.6, 8.5), (404, 389, 222, 0.8, 0.8)],
             "color": "iron_light", "bone": "hand", "side": "r", "n": 4, "cap": 0.2},
            {"name": "spear", "kind": "stick", "pts": [(494, 394, 222, 1.6), (497, 410, 224, 2.6, 1.0), (499, 428, 226, 0.6)], "color": "red", "bone": "hand", "side": "r", "n": 4},
            {"name": "spear", "kind": "stick", "pts": [(488, 394, 220, 1.6), (486, 406, 217, 2.4, 1.0), (485, 420, 215, 0.6)], "color": "bone", "bone": "hand", "side": "r", "n": 4},
        ],
        # Gear judged piece by piece on the dressed sheet: its tag, the palette colours the sheet paints it with, the views
        "judge": [
            {"tag": "cap", "colors": ["crown", "iron", "leather_dark"], "views": ["front", "side", "back"], "bar": 0.60},
            {"tag": "pauldrons", "colors": ["iron", "iron_light", "iron_dark"], "views": ["front", "side", "back"], "bar": 0.60},
            # (a thin cloth seen edge-on is a few pixels: the side view says nothing about it)
            {"tag": "flap", "colors": ["red", "red_dark"], "views": ["front", "back"], "bar": 0.55, "tol": 0.025},
        ],
        # What is worn together: the rows of the preview and the two comparisons with the sheets
        # (a set without a sheet is only shown, not compared)
        "sets": {"body": ("b", ["body", "loincloth"]), "dressed": ("a", ["body", "belt", "jerkin", "skirt", "cap", "pauldrons", "bracers", "wraps"]),
                 "ragged": (None, ["body", "loincloth", "hood", "tunic", "pads", "rope", "armwraps", "furboots", "club"]),
                 "iron": (None, ["body", "pot", "breastplate", "spike", "kilt", "vambraces", "greaves", "spear"]),
                 "mixed": (None, ["body", "cap", "tunic", "spike", "belt", "skirt", "vambraces", "furboots", "cleaver"])},
        # Shoulder plates ride the shoulder: they follow only this share of the upper arm's turn
        "loose": {"pieces": ["pauldrons", "pads", "spike"], "share": 0.35},
        "cloth": ["loincloth", "skirt", "rope", "kilt", "tunic"],  # their hems go with the thighs
        "anim_set": "mixed",
        "trim": 10.0,  # degrees: faces flatter than this to their neighbours are merged
        # What a goblin may wear: one choice per slot (a choice is the pieces worn together), then one weapon
        "slots": {"head": [["cap"], ["hood"], ["pot"]], "torso": [["jerkin"], ["tunic"], ["breastplate"]],
                  "shoulders": [["pauldrons"], ["pads"], ["spike"]], "waist": [["belt", "skirt"], ["rope"], ["kilt"]],
                  "arms": [["bracers"], ["armwraps"], ["vambraces"]], "legs": [["wraps"], ["greaves"], ["furboots"]],
                  "weapon": [["club"], ["cleaver"], ["spear"]]},
    }


# ---------------------------------------------------------------------------------------------------------
# Shapes of armour: each returns pieces for a spec's "pieces" list. Points are side-view pixels (px to the
# front is smaller), heights py and sideways px, like everything else in a spec.

def visor(name, color, top, low, point, half, front, thick=4, bone="head"):
    """A helmet's pointed front plate: two flat halves meeting in a ridge on the middle line. top, low: py of its
    upper edge and of its lower edge at the sides; point: py the ridge reaches down to; half: sideways reach;
    front: px of the ridge at the top, of its point (further forward: a beak) and of the side edge."""
    return [{"name": name, "kind": "slab", "pts": [(front[0], top, 0), (front[2], top, half), (front[2] - 2, low, half + 2), (front[1], point, 0)],
             "thick": thick, "color": color, "bone": bone, "mirror": True}]


def ear_flaps(name, color, top, low, span, side, thick=4, bone="head"):
    """A cap's flaps hanging straight down over the ears: span = (px front, px back), side = sideways px at the
    top and at the bottom (they hang from the cap, they do not follow the neck)."""
    return [{"name": name, "kind": "slab", "pts": [(span[0], top, side[0]), (span[1], top, side[0]), (span[1] - 3, low - 5, side[1]), (span[0] + 4, low, side[1])],
             "thick": thick, "color": color, "bone": bone, "mirror": True}]


def neck_guard(name, color, top, low, back, half, thick=4, bone="head"):
    """A helmet's tail: a plate sweeping out and down from the back of the skull. top, low: py; back = (px at the
    top, px at the lower edge); half = sideways reach at the top and at the lower edge. Three facets a side."""
    (pa, pb), (ha, hb) = back, half
    return [{"name": name, "kind": "slab", "pts": [(pa, top, 0), (pa - 6, top, 0.6 * ha), (pb - 8, low, 0.6 * hb), (pb, low, 0)],
             "thick": thick, "color": color, "bone": bone, "mirror": True},
            {"name": name, "kind": "slab", "pts": [(pa - 6, top, 0.6 * ha), (pa - 24, top - 2, ha), (pb - 30, low - 4, hb), (pb - 8, low, 0.6 * hb)],
             "thick": thick, "color": color, "bone": bone, "mirror": True}]


def player_spec():
    """The player's hero (ref_humanoid_gracz_b / _c.jpg) and three sets of armour, a piece for each of the game's
    slots (head, chest, hands, feet). The dressed sheets (ref_humanoid_gracz_a_*.jpg, _d_*.jpg) stand with
    lowered arms, so nothing is measured on them: the pieces are set by eye on the body's own numbers."""
    def skin(pal, z, k, ref=None):
        """The sheet's own painting (muscles, shadows) where a face looks at the front or the back view; both
        halves of the body take the mean of the two sides, so the sheet's light from one side does not show.
        A reading far from skin (an outline, the shorts, hair, the background) is not taken."""
        def plain(c, n):
            return pal["skin_light"] if n.z > 0.55 else pal["skin_dark"] if n.z < -0.45 else pal["skin"]
        if ref is None:
            return plain
        f = ref.img.shape[1] / 2000.0
        r = max(1, int(round(2.5 * f)))

        def read(view, c):
            x, y, _ = ref.views[view].px(np.array([tuple(c)], dtype=np.float64))
            xi, yi = int(round(float(x[0]))), int(round(float(y[0])))
            if not (r <= xi < ref.img.shape[1] - r and r <= yi < ref.img.shape[0] - r) or not ref.mask[yi - r:yi + r + 1, xi - r:xi + r + 1].all():
                return None
            got = Vector(np.median(ref.img[yi - r:yi + r + 1, xi - r:xi + r + 1, :3].reshape(-1, 3), axis=0))
            return got if max(abs(v) for v in got - pal["skin"]) < 0.2 else None

        def colour(c, n):
            own = plain(c, n)
            view = "front" if n.y < -0.4 else "back" if n.y > 0.4 else None
            if view is None or c.z > z(200):  # the head has its own painting
                return own
            got = [v for v in (read(view, c), read(view, Vector((-c.x, c.y, c.z)))) if v is not None]
            if not got:
                return own
            return own.lerp(sum(got, Vector((0, 0, 0))) / len(got), min(1.0, (abs(n.y) - 0.4) / 0.25))
        return colour

    def strap(py, bone):
        return [{"name": "chest_leather", "kind": "rod", "pts": [(-21, py, 10, 3.2), (21, py, 10, 3.2)], "color": "leather_dark", "bone": bone},
                {"name": "chest_leather", "kind": "plate", "face": "front", "pts": [(-7, py - 7), (7, py - 7), (7, py + 7), (-7, py + 7)], "out": 12, "thick": 3,
                 "color": "iron", "bone": bone}]

    thumb = [(742, 247, 245), (728, 252, 258), (718, 257, 268)]
    return {
        "sheets": {"b": "concept-art/referencje/ref_humanoid_gracz_b.jpg", "c": "concept-art/referencje/ref_humanoid_gracz_c.jpg"},
        "sheet": (750, 0.0026),  # 1.8 m tall
        "ground": 782.0,
        "columns": {"b": [(0, 670), (670, 830), (830, 1490), (1490, 2000)]},
        "blank": {"b": [(1350, 330, 1490, 560)]},  # the top view's hand under the back view's
        "head": ((690, 88), (800, 198)),
        "pal": {
            "skin": "dba47e", "skin_light": "e6b78e", "skin_dark": ("=skin", 0.86), "shade": "4a3024", "cheek": ("=skin", 1.04), "nose": "dfa880",
            "mouth": "a9705a", "eye": "e6ddd0", "pupil": "4a2f1f", "tooth": "e6dcb8", "ear_in": ("=skin", 0.84),
            "hair": "664630", "shorts": "645649", "cloth": "5a4c41", "iron": "6e6f72",
            "leather": "88563a", "leather_dark": "6a4633", "leather_light": "a26c48", "glove": "70482f",
            "steel": "98a0a4", "steel_light": "bcc3c6", "steel_dark": "6f767b", "strap": "785845",
            "robe": "3f547a", "robe_light": "4c648c", "robe_dark": "344566", "sand": "c3ad89", "sand_dark": "a18e6d", "bronze": "b08a45",
        },
        "skin": skin, "skin_from_sheet": True,
        "shapes": {"head": boxy(2.05), "chest": boxy(2.6), "spine": boxy(2.4), "hips": boxy(2.4)},
        "spacing": {"hips": 17, "spine": 17, "chest": 17, "neck": 10, "head": 9, "leg_upper": 18, "leg_lower": 15, "foot": 14},
        "tolerance": {"hips": 3.0, "spine": 3.0, "chest": 3.0, "neck": 2.5, "head": 2.0, "leg_upper": 3.0, "leg_lower": 2.5, "foot": 2.5},
        "joint": 7,
        # Hips to the top of the head: [px, py, half width, back, front, flags, bone]. The head is the bald skull
        # (the sheet's outline minus the hair), by hand.
        "trunk": [
            [746, 486, 50, 30, 30, "", "hips"],
            [748, 462, 74, 44, 44, "tbx", "hips"],
            [748, 430, 70, 49, 49, "tbx", "hips"],
            [743, 395, 63, 45, 45, "tbx", "spine"],
            [741, 360, 58, 41, 41, "tbx", "spine"],
            [743, 330, 60, 44, 44, "tbx", "spine"],
            [747, 300, 71, 50, 50, "tbx", "chest"],
            [752, 272, 78, 52, 51, "tb", "chest"],
            [757, 246, 76, 44, 42, "", "chest"],
            [760, 224, 56, 33, 30, "", "chest"],
            [759, 212, 30, 29, 28, "", "neck"],
            [757, 200, 27, 27, 27, "tb", "neck"],
            [744, 193, 11, 30, 33, "", "head"],
            [742, 186, 19, 35, 36, "", "head"],
            [741, 176, 26, 36, 38, "", "head"],
            [740, 164, 29, 37, 39, "", "head"],
            [741.5, 152, 30, 41, 40.5, "", "head"],
            [744.5, 140, 30.5, 42, 42.5, "", "head"],
            [745, 128, 30.5, 40.5, 41, "", "head"],
            [745, 116, 28.5, 38.5, 39, "", "head"],
            [744.5, 108, 25, 33, 33.5, "", "head"],
            [745.5, 100, 17.5, 24, 23.5, "", "head"],
            [746, 95.5, 9, 11, 11, "", "head"],
        ],
        # Hip to ankle: [px, py, half width, front, back, flags, bone, sideways]
        "leg": [
            [746, 466, 35, 36, 36, "", "leg_upper", 40],
            [747, 540, 30, 32, 33, "tbx", "leg_upper", 45],
            [749, 585, 24, 26, 26, "tbx", "leg_lower", 46],
            [764, 632, 26, 26, 30, "tbx", "leg_lower", 51],
            [766, 690, 19, 21, 21, "tbx", "leg_lower", 54],
            [766, 735, 18, 20, 20, "tbx", "leg_lower", 55],
            [766, 756, 18, 20, 20, "", "leg_lower", 55],
        ],
        # Heel to toes, one shape: [px, height above the ground, half width, up, down, flags, bone, sideways]
        "foot": [
            [789, 14, 14, 12, 14, "", "foot", 55],
            [768, 22, 19, 22, 22, "", "foot", 55],
            [740, 16, 21, 15, 16, "t", "foot", 57],
            [712, 11, 23, 10, 11, "t", "foot", 60],
            [692, 8, 22, 7, 8, "", "foot", 62],
            [684, 7, 18, 5, 6, "", "foot", 62],
        ],
        # Shoulder to fingertips: [sideways px, py, side-view px, radius up, down, front-back, flags, bone]
        "arm": [
            [62, 243, 758, 26, 26, 24, "", "arm_upper"],
            [89, 238, 758, 28, 27, 25, "", "arm_upper"],
            [113, 243, 757, 22, 22, 21, "v", "arm_upper"],
            [137, 243, 757, 19.5, 19.5, 19, "v", "arm_upper"],
            [152, 243, 756, 18.5, 18.5, 18, "v", "arm_lower"],
            [173, 243, 755, 23, 23, 20, "v", "arm_lower"],
            [200, 242, 754, 18, 18, 16, "v", "arm_lower"],
            [226, 242, 753, 12.5, 12.5, 14, "v", "arm_lower"],
            [236, 243, 753, 9, 9, 16, "", "hand"],
            [255, 244, 752, 8, 8, 20, "", "hand"],
            [272, 245, 752, 7, 7, 20, "", "fingers"],
            [295, 246, 752, 6, 6, 18, "", "fingers"],
            [311, 247, 752, 4, 4, 12, "", "fingers"],
        ],
        "hand": {"thumb": [q + (r,) for q, r in zip(thumb, (7.0, 6.0, 4.5))]},
        "ear": {"base": (753, 168, 28), "tip": (757, 141, 35), "facing": (1.0, -0.45, 0.0), "width": 13, "depth": 5,
                "colors": {"back": "skin", "rim": "skin", "inside": "ear_in", "tip": "skin"},
                "shape": [(0.0, 0.45), (0.2, 0.7), (0.5, 0.95), (0.8, 1.0), (1.0, 0.55)]},
        "face": {
            "by_hand": True, "tusks": False, "paint": True, "paint_all": True, "paint_from": 0.03, "brush": 2.5, "paint_below": 7, "paint_light": 0.03, "paint_gain": 0.8,
            "c_eyes": ((192.5, 276.0), (305.0, 276.0)),  # the eyes' middles on the close-up (px of the 2000 px wide sheet C)
            # pixels of the side sheet: eye (sideways, py, half width, half height), "tusk" places the mouth (its half width / 1.75,
            # py of the line + 1.5), nose (half width, py of the bridge, py of its underside), its tip, the iris
            "eye": (14.7, 147, 7.2, 2.7), "tusk": (6.9, 173.8, 171.1, 1.0), "nose": (7.2, 149, 167), "tip": (695, 165), "pupil": (0.0, 0.0, 2.5),
            "slant": 0.0, "eye_size": 1.0, "lash": 0.7,
            "half": 27, "rows": (126, 196), "step": 4.0, "brow": 2.0, "brow_at": 4.1, "brow_t": 4.7, "brow_fill": True, "cheek": 1.5, "merge": 10,
            "profile": [(126, 704), (136, 701), (144, 703), (152, 700), (160, 696), (164, 694), (168, 697), (172, 702), (180, 704), (188, 705), (196, 708)],
        },
        "under": {"name": "skin", "bones": ["hips", "spine", "chest", "arm_upper", "arm_lower", "leg_upper", "leg_lower"]},
        "bare": [
            {"name": "shorts", "kind": "layer", "on": "trunk", "py": (494, 388), "grow": 0.007, "color": "shorts"},
            {"name": "shorts", "kind": "layer", "on": "leg", "py": (508, 462), "grow": 0.008, "color": "shorts", "mirror": True},
            {"name": "hair", "kind": "cowl", "on": "trunk", "cols": 13, "tip": 8, "color": "hair",
             "levels": [(174, 46, 3), (160, 62, 3.5), (146, 70, 4), (141, 112, 4), (124, 118, 4.5), (119, 180, 5.5), (108, 180, 4.5), (98, 180, 4)]},
        ],
        "gear": [
            # what is worn under every armour
            {"name": "undercloth", "kind": "layer", "on": "trunk", "py": (480, 204), "grow": 0.005, "color": "cloth"},
            {"name": "undercloth", "kind": "band", "lat": (60, 234), "grow": 1.8, "color": "cloth", "mirror": True},
            {"name": "undercloth", "kind": "layer", "on": "leg", "py": (746, 466), "grow": 0.011, "color": "cloth", "mirror": True},
            # --- leather
            {"name": "head_leather", "kind": "carved", "paint": True, "bands": 2, "sheet": "concept-art/referencje/ref_humanoid_gracz_d_skora.jpg", "front": ("top", 0), "side": ("top", 1),
             "py": (84, 196), "back": 815, "colors": ("leather", "leather_light", "leather_dark"), "bones": ("head", "head"),
             "opening": (138, 205, 25), "cols": 10, "tol": 3.0, "margin": 6, "clear": 196},
            {"name": "chest_leather", "kind": "layer", "on": "trunk", "py": (410, 218), "grow": 0.020, "color": "leather", "cap": 0.12},
            {"name": "chest_leather", "kind": "layer", "on": "trunk", "py": (218, 201), "grow": 0.016, "color": "leather_dark"},
            {"name": "chest_leather", "kind": "drape", "py": 404, "grow": 0.023, "arc": (90, 168), "cols": 12, "length": 98, "flare": 0.06, "wave": 0.004,
             "rows": 3, "color": "leather", "fold": "leather_dark"},
            {"name": "chest_leather", "kind": "layer", "on": "trunk", "py": (412, 394), "grow": 0.027, "color": "leather_dark"},
            {"name": "chest_leather", "kind": "plate", "face": "front", "pts": [(-10, 392), (10, 392), (10, 414), (-10, 414)], "out": 13, "thick": 3,
             "color": "iron", "bone": "spine"},
            # shoulder caps: a stiff flap over the shoulder with a darker rolled edge
            {"name": "chest_leather", "kind": "shell", "px": 757, "levels": [(54, 244, 24, 38), (72, 240, 31, 47), (100, 241, 32, 48), (126, 246, 27, 42)],
             "arc": (-12, 192), "thick": 4, "ride": 0.45, "color": "leather_light", "bone": "arm_upper", "mirror": True},
            {"name": "chest_leather", "kind": "shell", "px": 757, "levels": [(121, 245, 30, 45), (132, 248, 28, 43)],
             "arc": (-14, 194), "thick": 4, "ride": 0.45, "color": "leather_dark", "bone": "arm_upper", "mirror": True},
            {"name": "chest_leather", "kind": "band", "lat": (62, 128), "grow": 4.5, "color": "leather", "mirror": True},
            {"name": "chest_leather", "kind": "band", "lat": (112, 130), "grow": 6.0, "color": "leather_dark", "mirror": True},
        ] + strap(292, "chest") + strap(338, "spine") + [
            {"name": "hands_leather", "kind": "band", "lat": (186, 313), "grow": 2.5, "color": "glove", "mirror": True, "cap": 0.6},
            {"name": "hands_leather", "kind": "band", "lat": (186, 232), "grow": (10.0, 5.5), "color": "leather", "mirror": True},
            {"name": "hands_leather", "kind": "band", "lat": (210, 232), "grow": 8.0, "color": "leather_dark", "mirror": True},
            {"name": "hands_leather", "kind": "stick", "pts": [q + (r,) for q, r in zip(thumb, (9.5, 8.5, 7.0))], "color": "glove", "bone": "thumb", "mirror": True},
            {"name": "feet_leather", "kind": "carved", "paint": True, "bands": 2, "sheet": "concept-art/referencje/ref_humanoid_gracz_d_skora.jpg", "front": ("bottom", -1), "side": ("bottom", -2),
             "py": (604, 782), "back": 803, "lat": 55, "colors": ("leather", "leather_dark", "leather_dark"), "bones": ("leg_lower", "foot"), "split": 748, "cols": 8, "tol": 2.5, "margin": 5, "most": 1.9,
             "hem": 6, "mirror": True},
            # --- plate
            {"name": "head_plate", "kind": "carved", "paint": True, "sheet": "concept-art/referencje/ref_humanoid_gracz_d_plyty.jpg", "front": ("top", 0), "side": ("top", 1),
             "py": (84, 200), "back": 816, "colors": ("steel", "steel_light", "steel_dark"), "bones": ("head", "head"),
             "opening": (140, 205, 23), "cols": 10, "tol": 3.6, "margin": 7, "clear": 196},
            *visor("head_plate", "steel_light", 116, 136, 147, 33, (699, 692, 712)),
            {"name": "chest_plate", "kind": "layer", "on": "trunk", "py": (392, 224), "grow": 0.032, "color": "steel", "cap": 0.12},
            {"name": "chest_plate", "kind": "layer", "on": "trunk", "py": (224, 203), "grow": 0.018, "color": "steel_dark"},
            {"name": "chest_plate", "kind": "rod", "pts": [(0, 252, 14, 3.5), (0, 305, 17, 5.5), (0, 380, 15, 3.5)], "color": "steel_light", "bone": "chest"},
            {"name": "chest_plate", "kind": "layer", "on": "trunk", "py": (414, 396), "grow": 0.036, "color": "strap"},
            {"name": "chest_plate", "kind": "plate", "face": "front", "pts": [(-9, 395), (9, 395), (9, 415), (-9, 415)], "out": 16, "thick": 3,
             "color": "iron", "bone": "spine"},
            {"name": "chest_plate", "kind": "layer", "on": "trunk", "py": (436, 412), "grow": 0.038, "color": "steel"},
            {"name": "chest_plate", "kind": "layer", "on": "trunk", "py": (458, 432), "grow": 0.043, "color": "steel_dark"},
            {"name": "chest_plate", "kind": "drape", "py": 452, "grow": 0.047, "arc": (90, 164), "cols": 13, "length": 46, "flare": 0.010, "rows": 1,
             "color": "steel", "fold": "steel_dark"},
            {"name": "chest_plate", "kind": "layer", "on": "trunk", "py": (392, 340), "grow": 0.036, "color": "steel_light"},
            # shoulder plates: a big dome from the neck over the shoulder, a dark rim and two lames down the arm
            {"name": "chest_plate", "kind": "shell", "px": 757, "levels": [(46, 246, 24, 38), (62, 240, 34, 52), (88, 240, 38, 57), (112, 244, 34, 52), (132, 250, 27, 42)],
             "arc": (-28, 208), "thick": 4, "ride": 0.45, "cols": 6, "color": "steel_light", "bone": "arm_upper", "mirror": True},
            {"name": "chest_plate", "kind": "shell", "px": 757, "levels": [(125, 246, 32, 47), (137, 251, 29, 44)],
             "arc": (-30, 210), "thick": 4, "ride": 0.45, "cols": 4, "color": "steel_dark", "bone": "arm_upper", "mirror": True},
            {"name": "chest_plate", "kind": "shell", "px": 757, "levels": [(132, 246, 34, 38), (150, 246, 30, 34)],
             "arc": (-34, 214), "thick": 3, "cols": 5, "color": "steel", "ride": 0.7, "bone": "arm_upper", "mirror": True},
            {"name": "chest_plate", "kind": "shell", "px": 757, "levels": [(146, 245, 30, 34), (162, 245, 27, 30)],
             "arc": (-34, 214), "thick": 3, "cols": 5, "color": "steel_light", "bone": "arm_upper", "mirror": True},
            {"name": "chest_plate", "kind": "band", "lat": (158, 176), "grow": 7.5, "color": "steel_dark", "mirror": True},
            {"name": "hands_plate", "kind": "band", "lat": (184, 242), "grow": (8.5, 5.0), "color": "steel", "mirror": True},
            {"name": "hands_plate", "kind": "band", "lat": (184, 204), "grow": 9.5, "color": "steel_dark", "mirror": True},
            {"name": "hands_plate", "kind": "band", "lat": (224, 313), "grow": 3.2, "color": "steel_light", "mirror": True, "cap": 0.6},
            {"name": "hands_plate", "kind": "stick", "pts": [q + (r,) for q, r in zip(thumb, (10.0, 9.0, 7.5))], "color": "steel", "bone": "thumb", "mirror": True},
            {"name": "feet_plate", "kind": "carved", "paint": True, "sheet": "concept-art/referencje/ref_humanoid_gracz_d_plyty.jpg", "front": ("bottom", -1), "side": ("bottom", -2),
             "py": (556, 782), "back": 803, "lat": 55, "colors": ("steel", "steel_dark", "steel_dark"), "bones": ("leg_lower", "foot"), "split": 748, "cols": 7, "tol": 4.5, "margin": 7, "most": 1.9,
             "hem": 6, "mirror": True},
            # --- robe
            {"name": "head_robe", "kind": "carved", "paint": True, "keep_edge": True, "sheet": "concept-art/referencje/ref_humanoid_gracz_d_szata.jpg", "front": ("top", 0), "side": ("top", 1),
             "py": (80, 266), "back": 824, "colors": ("robe_light", "sand", "robe_dark"), "bones": ("head", "chest"), "split": 205,
             "opening": (124, 205, 25), "cols": 16, "tol": 3.5, "margin": 6, "clear": 196, "hem": 9},
            {"name": "chest_robe", "kind": "layer", "on": "trunk", "py": (480, 214), "grow": 0.019, "color": "robe", "cap": 0.1},
            {"name": "chest_robe", "kind": "band", "lat": (62, 222), "grow": (4.0, 15.0), "hang": 1.6, "color": "robe", "mirror": True},
            {"name": "chest_robe", "kind": "band", "lat": (203, 224), "grow": (15.5, 17.0), "hang": 1.55, "color": "sand", "mirror": True},
            {"name": "chest_robe", "kind": "drape", "py": 406, "grow": 0.022, "arc": (90, 166), "cols": 18, "length": 226, "flare": 0.12, "oval": 0.55, "wave": 0.006,
             "rows": 5, "color": "robe", "fold": "robe_dark", "hem": "sand", "hem_size": 0.09, "edge": "sand"},
            {"name": "chest_robe", "kind": "layer", "on": "trunk", "py": (416, 386), "grow": 0.027, "color": "sand"},
            {"name": "chest_robe", "kind": "plate", "face": "front", "pts": [(-8, 394), (0, 389), (8, 394), (8, 406), (0, 411), (-8, 406)], "out": 13, "thick": 3,
             "color": "bronze", "bone": "spine"},
            {"name": "chest_robe", "kind": "plate", "face": "front", "pts": [(11, 410), (24, 410), (22, 474), (13, 474)], "out": 12, "thick": 2.5,
             "color": "sand_dark", "bone": "hips"},
            {"name": "hands_robe", "kind": "band", "lat": (198, 264), "grow": 2.2, "color": "sand", "mirror": True},
            {"name": "feet_robe", "kind": "carved", "paint": True, "bands": 3, "sheet": "concept-art/referencje/ref_humanoid_gracz_d_szata.jpg", "front": ("bottom", -1), "side": ("bottom", -2),
             "py": (704, 782), "back": 803, "lat": 55, "colors": ("robe", "robe_dark", "robe_dark"), "bones": ("leg_lower", "foot"), "split": 748, "cols": 8, "tol": 2.5, "margin": 5, "most": 1.9,
             "hem": 6, "mirror": True},
        ],
        # The armour's sheets are drawn with the arms lowered: the figure is posed like them and laid over
        # (--posed). The angles are found by trying, in this order.
        "posed": {"paint": {"pose": {"arm_upper": (0, 0, 50), "arm_lower": (0, -10, 0)},  # the sheets' pose, as --posed finds it
                            "pieces": {"leather": ("chest_leather", "hands_leather"), "plate": ("chest_plate", "hands_plate"),
                                       "robe": ("chest_robe", "hands_robe")}},
                  "sheets": {"leather": "concept-art/referencje/ref_humanoid_gracz_a_skora.jpg",
                             "plate": "concept-art/referencje/ref_humanoid_gracz_a_plyty.jpg",
                             "robe": "concept-art/referencje/ref_humanoid_gracz_a_szata.jpg"},
                  # the pieces drawn alone: where each stands on its sheet (row, place in it) and how it is looked at
                  "pieces": {"leather": "concept-art/referencje/ref_humanoid_gracz_d_skora.jpg",
                             "plate": "concept-art/referencje/ref_humanoid_gracz_d_plyty.jpg",
                             "robe": "concept-art/referencje/ref_humanoid_gracz_d_szata.jpg"},
                  "table": [("helmet front", ("top", 0), "front", "head", False), ("helmet side", ("top", 1), "side", "head", False),
                            ("glove back", ("bottom", -4), "hand_back", "hands", True), ("glove side", ("bottom", -3), "hand_side", "hands", True),
                            ("boot side", ("bottom", -2), "side", "feet", True), ("boot front", ("bottom", -1), "front", "feet", True)],
                  "start": {"arm_upper": (0, 0, 50), "arm_lower": (0, -10, 0)},
                  "search": [("arm_upper", 2, range(30, 71, 5)), ("leg_upper", 2, range(-8, 9, 2)),
                             ("arm_upper", 2, range(30, 71, 5))]},
        "sets": {"body": ("b", ["body", "skin", "shorts", "hair"]),
                 "leather": (None, ["body", "undercloth", "head_leather", "chest_leather", "hands_leather", "feet_leather"]),
                 "plate": (None, ["body", "undercloth", "head_plate", "chest_plate", "hands_plate", "feet_plate"]),
                 "robe": (None, ["body", "undercloth", "head_robe", "chest_robe", "hands_robe", "feet_robe"])},
        "cloth": ["chest_leather", "chest_plate", "chest_robe"],
        "anim_set": "plate",
        "speeds": {"run": 5.0, "walk": 1.9},  # CharacterModel.CLIP_SPEED
        "trim": 10.0,
        "slots": {"head": [["head_leather"], ["head_plate"], ["head_robe"]], "chest": [["chest_leather"], ["chest_plate"], ["chest_robe"]],
                  "hands": [["hands_leather"], ["hands_plate"], ["hands_robe"]], "feet": [["feet_leather"], ["feet_plate"], ["feet_robe"]]},
    }


HUMANOIDS = {"goblin": goblin_spec, "player": player_spec}


# ---------------------------------------------------------------------------------------------------------

def trim(o, angle, alike=0.05):
    """Fewer triangles where nobody can tell: neighbours lying in one plane (within `angle` degrees) become one
    face when they belong to the same piece and bone and have nearly the same colour. A straight stretch of
    an arm or a flat side of the trunk loses its inner rings; joints, outlines and colour edges stay.
    Returns (triangles before, after)."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    before = len(bm.faces)
    col = bm.loops.layers.float_color["Col"]
    keys = [bm.faces.layers.int[n] for n in ("piece", "bone")]
    tint = {f: Vector(f.loops[0][col]).to_3d() for f in bm.faces}
    inside = []
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        f, g = e.link_faces
        if all(f[key] == g[key] for key in keys) and max(abs(v) for v in tint[f] - tint[g]) < alike:
            inside.append(e)
    free = set(inside)
    verts = [v for v in bm.verts if all(e in free for e in v.link_edges)]
    bm.normal_update()
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(angle), use_dissolve_boundaries=False, verts=verts, edges=inside)
    for f in bm.faces:  # one colour a face, as everywhere
        mean = sum((Vector(loop[col]) for loop in f.loops), Vector((0, 0, 0, 0))) / len(f.loops)
        for loop in f.loops:
            loop[col] = mean
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    after = len(bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    for p in o.data.polygons:
        p.use_smooth = False
    return before, after


def split(o, pieces, material):
    """One object per piece, named after it: the game shows or hides whole pieces."""
    out = {}
    for index, name in enumerate(pieces):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        tag = bm.faces.layers.int["piece"]
        drop = [f for f in bm.faces if f[tag] != index]
        if len(drop) == len(bm.faces):
            bm.free()
            continue
        bmesh.ops.delete(bm, geom=drop, context="FACES")
        mesh = bpy.data.meshes.new(name.capitalize())
        bm.to_mesh(mesh)
        bm.free()
        mesh.color_attributes.active_color = mesh.color_attributes["Col"]
        mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
        mesh.materials.append(material)
        out[name] = bpy.data.objects.new(name.capitalize(), mesh)
        bpy.context.collection.objects.link(out[name])
    bpy.data.objects.remove(o)
    return out


def tris_of(objects):
    return np.array([[tuple(o.data.vertices[i].co) for i in p.vertices] for o in objects for p in o.data.polygons])


def render(path, rows, head=None):
    """Rows of views like the reference sheet: front, left side, back, game camera, from above; a row is a
    list of objects shown together (a set). With `head` (z limit, centre) only what is above the limit is
    drawn, enlarged: the face decides the look."""
    scene = bpy.context.scene
    size = max(max(o.dimensions) for row in rows for o in row)
    zoom = 2.6 if head else 1.0
    step = size * 1.12
    views = [Matrix.Identity(4), Matrix.Rotation(math.radians(-90), 4, "Z"), Matrix.Rotation(math.radians(180), 4, "Z"),
             Matrix.Rotation(math.radians(35), 4, "X") @ Matrix.Rotation(math.radians(-35), 4, "Z"),
             Matrix.Rotation(math.radians(90), 4, "X")]
    if head:
        views = [views[0], views[1], Matrix.Rotation(math.radians(-40), 4, "Z"), views[3]]
    for r, row in enumerate(rows):
        for v, m in enumerate(views):
            for o in row:
                c = o.copy()
                c.data = o.data.copy()
                bpy.context.collection.objects.link(c)
                centre = Vector((0, 0, size * 0.5))
                if head:
                    part = bmesh.new()
                    part.from_mesh(c.data)
                    bmesh.ops.delete(part, geom=[f for f in part.faces if f.calc_center_median().z < head[0]], context="FACES")
                    part.to_mesh(c.data)
                    part.free()
                    centre = head[1]
                c.hide_render = False
                c.matrix_world = Matrix.Translation(((v - (len(views) - 1) / 2) * step, v * 3.0, -r * step)) @ m @ Matrix.Scale(zoom, 4) @ Matrix.Translation(-centre)
    for row in rows:
        for o in row:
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
    cam.location = (0, -60, -(len(rows) - 1) * step * 0.5)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    scene.render.resolution_x = 2000
    scene.render.resolution_y = int(2000 / len(views) * len(rows))
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = ga.material("Humanoid")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    rows, head, posed_rows = [], None, []
    for name, make in HUMANOIDS.items():
        if ONLY and name not in ONLY:
            continue
        spec = make()
        x0, k = spec["sheet"]
        refs, images = {}, {}
        if not PLAIN:
            for key in "ba":
                if key in spec["sheets"]:
                    refs[key] = animal_ref.Ref(os.path.join(ROOT, spec["sheets"][key]), x0, k, order=("front", "side", "back", "top"),
                                               columns=spec["columns"][key], blank=spec["blank"][key])
            if "c" in spec["sheets"]:
                images["c"] = animal_ref.load_image(os.path.join(ROOT, spec["sheets"]["c"]))
        if COMPARE:
            os.makedirs(COMPARE, exist_ok=True)
        if spec["face"].get("by_hand"):  # built from hand numbers; judged where the close-up's features can be found, not corrected
            builder, found = humanoid(spec, refs, images), {}
            report = judge(builder, spec, refs, os.path.join(COMPARE, name + "_face_diff.png") if COMPARE else None, look=True)[2] if refs else []
        else:
            builder, report, found = fit_face(spec, refs, images, path=os.path.join(COMPARE, name + "_face_diff.png") if COMPARE else None)
        notes = ["face " + line for line in report]
        if spec.get("judge") and refs:
            builder.bm.free()
            builder, report = fit_gear(spec, refs, images, found, path=os.path.join(COMPARE, name + "_gear_diff.png") if COMPARE else None)
            notes += ["gear " + line for line in report]
        builder.notes += notes
        ground = builder.ground
        whole = builder.finish(name.capitalize(), mat)
        for note in builder.notes:
            print("  " + note)
        if spec.get("trim") and not NO_TRIM:
            print("%-10s trim: %d -> %d triangles" % ((name,) + trim(whole, spec["trim"])))
        parts = split(whole, builder.pieces, mat)
        print("%-10s %s" % (name, "  ".join("%s %d" % (n, len(o.data.polygons)) for n, o in parts.items())))
        bpy.ops.object.select_all(action="DESELECT")
        for o in parts.values():
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True,
                                  export_yup=True, export_colors=True, export_normals=True, export_texcoords=False, export_apply=True)
        painting = spec.get("posed", {}).get("paint") and not PLAIN
        if (GAME or painting or (POSED and spec.get("posed"))) and name in humanoid_clips.CLIPS:  # the game's copy: skeleton, clips, every piece on the same armature
            clips = humanoid_clips.CLIPS[name]
            pts = humanoid_rig.joints_of(spec, ground)
            arm = humanoid_rig.rig(name.capitalize(), pts)
            loose = spec.get("loose", {})
            humanoid_rig.attach(arm, parts["body"], ga.BONES, pts)  # alone at first: the feet are set on the ground by the body
            speeds = spec.get("speeds") or ga.game_speeds(name)  # the game's run and walk, model metres a second
            actions = animal_rig.animate(arm, clips, speeds)
            for clip, (slide, high) in humanoid_rig.slip(arm, actions, clips, speeds).items():
                print("%-10s %s at %.2f m/s: toe slides %.1f cm, hangs up to %.1f cm above its place" % (name, clip, speeds[clip], 100 * slide, 100 * high))
            for piece, o in parts.items():
                if piece != "body":
                    humanoid_rig.attach(arm, o, ga.BONES, pts, loose=loose.get("share", 0.0) if piece in loose.get("pieces", []) else 0.0,
                                        cloth=piece in spec.get("cloth", []))
            if CHECK:
                for label, (_, names) in spec["sets"].items():
                    if os.environ.get("CHECK_SETS") and label not in os.environ["CHECK_SETS"].split(","):
                        continue
                    group = [parts[n] for n in names if n in parts]
                    numbers = humanoid_check.measure(arm, group, actions, clips)
                    wrong = humanoid_check.verdict(numbers, clips)
                    print("%-10s %-8s clips: %d of %d pass" % (name, label, sum(1 for w in wrong.values() if not w), len(wrong)))
                    for line in humanoid_check.report(numbers, wrong):
                        print("  CHECK " + line)
            if os.environ.get("KEEP_BLEND"):  # the rigged figure as a file: clips can then be tried without building it again
                bpy.context.scene["sets"] = json.dumps({label: [parts[n].name for n in names if n in parts] for label, (_, names) in spec["sets"].items()})
                bpy.ops.wm.save_as_mainfile(filepath=os.environ["KEEP_BLEND"])
            if os.environ.get("RIG_INFO"):
                for bn in arm.data.bones:
                    print("BONE %-14s head (%.3f %.3f %.3f) tail (%.3f %.3f %.3f) len %.3f" % ((bn.name,) + tuple(bn.head_local) + tuple(bn.tail_local) + (bn.length,)))
            print("%-10s bones: %d  clips: %s" % (name, len(arm.data.bones), ", ".join(
                "%s %.2fs" % (n, a.frame_range[1] / animal_rig.FPS) for n, a in actions.items())))
            if painting:  # the sets' colours from the sheets of the dressed figure, drawn in another pose
                paint = spec["posed"]["paint"]
                for label, sheet in spec["posed"]["sheets"].items():
                    group = [parts[n] for n in spec["sets"][label][1] if n in parts]
                    humanoid_pose.pose(arm, paint["pose"])
                    done, total = humanoid_pose.paint(group, [parts[n].name for n in paint["pieces"][label] if n in parts], os.path.join(ROOT, sheet),
                                                      gain=paint.get("gain", 0.8), far=paint.get("far", 0.45))
                    print("%-10s %-8s colours from the sheet: %d of %d triangles" % (name, label, done, total))
                animal_rig.reset(arm)
                bpy.context.view_layer.update()
            if GAME:
                bpy.ops.object.select_all(action="DESELECT")
                for o in list(parts.values()) + [arm]:
                    o.select_set(True)
                os.makedirs(os.path.abspath(GAME), exist_ok=True)
                bpy.ops.export_scene.gltf(filepath=os.path.join(GAME, name + ".glb"), export_format="GLB", use_selection=True,
                                          export_yup=True, export_colors=True, export_normals=True, export_texcoords=False,
                                          export_apply=False, export_animation_mode="NLA_TRACKS", export_force_sampling=True,
                                          export_animations=True, export_optimize_animation_size=True)
            if POSED and spec.get("posed"):  # sheets drawn in another pose: the figure is posed like them and laid over
                os.makedirs(POSED, exist_ok=True)
                for label, sheet in spec["posed"]["sheets"].items():
                    group = [parts[n] for n in spec["sets"][label][1] if n in parts]
                    drawn = humanoid_pose.figures(os.path.join(ROOT, sheet))
                    angles, _ = humanoid_pose.fit(arm, group, drawn, spec["posed"]["start"], spec["posed"]["search"])
                    humanoid_pose.pose(arm, angles)
                    scores, lines, picture = humanoid_pose.report(humanoid_pose.posed_tris(group), drawn)
                    print("%-10s %-8s posed (%s): %s  mean %.1f%%" % (
                        name, label, ", ".join("%s %s" % (b, "/".join("%g" % v for v in a)) for b, a in angles.items()),
                        "  ".join("%s %.1f%%" % (v, 100 * x) for v, x in scores.items()), 100 * sum(scores.values()) / len(scores)))
                    for line in lines:
                        print("  " + line)
                    animal_ref.save_image(os.path.join(POSED, "%s_%s_posed.png" % (name, label)), picture)
                    dg = bpy.context.evaluated_depsgraph_get()
                    frozen = []
                    for o in group:  # the set as it stands in the drawing's pose, for a sheet to look at
                        c = bpy.data.objects.new(o.name + "_posed", bpy.data.meshes.new_from_object(o.evaluated_get(dg)))
                        bpy.context.collection.objects.link(c)
                        frozen.append(c)
                    posed_rows.append(frozen)
                animal_rig.reset(arm)
                bpy.context.view_layer.update()
                for label, sheet in spec["posed"].get("pieces", {}).items():  # helmet, glove, boot against their own drawings
                    table = [(what, where, look, "%s_%s" % (slot, label), left) for what, where, look, slot, left in spec["posed"]["table"]]
                    found, picture = humanoid_pose.pieces(os.path.join(ROOT, sheet), table,
                                                          lambda n: humanoid_pose.posed_tris([parts[n]]) if n in parts else None)
                    print("%-10s %-8s pieces: mean overlap %.1f%%" % (name, label, 100 * sum(f[1] for f in found) / len(found)))
                    for what, score, drawn, model, quarters in found:
                        print("  %-12s overlap %5.1f%%  width:height drawn %.2f, model %.2f  wider than drawn, top to bottom: %s" % (
                            what, 100 * score, drawn, model, "  ".join("%+3.0f%%" % (100 * q) for q in quarters)))
                    animal_ref.save_image(os.path.join(POSED, "%s_%s_pieces.png" % (name, label)), picture)
            if ANIMS or MOVIE:
                shown = spec["sets"][spec.get("anim_set", "dressed")][1]
                whole = humanoid_rig.joined([parts[n] for n in shown if n in parts], name + "_anim")
                for o in parts.values():
                    o.hide_render = True
            if MOVIE:
                animal_rig.render_movie(MOVIE, whole, arm, actions, clips)
            if ANIMS:
                animal_rig.render_sheet(ANIMS, whole, arm, actions, clips)
                animal_rig.render_sheet(ANIMS.replace(".png", "_front.png"), whole, arm, actions, clips,
                                        view=Matrix.Rotation(math.radians(-35), 4, "Z"))
                for clip, speed in speeds.items():
                    animal_rig.render_travel(ANIMS.replace(".png", "_%s_travel.png" % clip), whole, arm, actions[clip], True, speed)
            if ANIMS or MOVIE:
                bpy.data.objects.remove(whole)
        for label, (key, names) in spec["sets"].items():
            group = [parts[n] for n in names if n in parts]
            rows.append(group)
            tris = tris_of(group)
            size = tris.reshape(-1, 3).max(axis=0) - tris.reshape(-1, 3).min(axis=0)
            print("%-10s %-8s tris: %d  size (m): %.2f x %.2f x %.2f" % (name, label, len(tris), size[0], size[1], size[2]))
            if COMPARE and refs and key:
                ref = refs[key]
                os.makedirs(COMPARE, exist_ok=True)
                views = ("side", "front", "back")
                scores, picture = animal_ref.compare(ref, tris, views)
                lo, hi = ((0, (px - x0) * k, (ground - py) * k) for px, py in spec["head"])
                print("%-10s %-8s overlap: %s  mean %.1f%%  head (side view) %.1f%%" % (
                    name, label, "  ".join("%s %.1f%%" % (v, 100 * x) for v, x in scores.items()), 100 * sum(scores.values()) / len(scores),
                    100 * animal_ref.region(ref, tris, lo, hi)))
                for view, kind, count, at in animal_ref.worst(ref, tris, views=views):
                    print("  worst: %s view, model %s around sheet px %s (%d px)" % (view, kind, at, count))
                animal_ref.save_image(os.path.join(COMPARE, "%s_%s_diff.png" % (name, label)), picture)
        (ax, ay), (bx, by) = spec["head"]
        head = ((ground - by) * k, Vector((0, -0.03, (ground - (ay + by) / 2) * k)))
    if posed_rows:
        for o in bpy.data.objects:  # the T-posed pieces stand in the middle of the frame
            o.hide_render = o.type == "MESH"
        render(os.path.join(POSED, "posed.png"), posed_rows)
    elif HEADS:
        render(HEADS, rows, head=head)
    elif RENDER:
        render(RENDER, rows)


if __name__ == "__main__":
    main()
