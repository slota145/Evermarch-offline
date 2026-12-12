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
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else []
PLAIN = "--plain" in ARGS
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

    def part(self, name):
        if name not in self.pieces:
            self.pieces.append(name)
        self.now = self.pieces.index(name)

    def _tag(self, faces, color, bone, paint=0):
        super()._tag(faces, color, bone, paint)
        for f in faces:
            f[self.piece] = self.now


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


def drape(b, tops, lengths, colors, bone, rows=3, flare=0.0, wave=0.0, lean=0.0, thick=0.007, ring=False):
    """Cloth hanging from a line on the body: tops = [(point, outward direction)] along its upper edge,
    lengths = how far each column hangs (uneven lengths are the ragged hem). Columns swing out and in by
    `wave` (folds, growing towards the hem), flare pushes the hem out (a skirt), lean pulls it in towards the
    legs. A closed shell with an inner side, so it has a back from every view. colors: (ridge, valley)."""
    cols = len(tops)
    outer, inner = [], []
    for i, ((p, d), length) in enumerate(zip(tops, lengths)):
        fold = wave if i % 2 else -wave
        oc, ic = [], []
        for j in range(rows + 1):
            t = j / rows
            q = p + d * ((flare + fold - lean) * t) - Vector((0, 0, length * t))
            oc.append(b.bm.verts.new(q))
            ic.append(b.bm.verts.new(q - d * (thick * (1 - 0.6 * t))))
        outer.append(oc)
        inner.append(ic)
    groups = [[], []]
    for i in range(cols if ring else cols - 1):
        k = (i + 1) % cols
        g = groups[i % 2]
        for j in range(rows):
            g += [b.bm.faces.new((outer[i][j], outer[k][j], outer[k][j + 1])), b.bm.faces.new((outer[i][j], outer[k][j + 1], outer[i][j + 1])),
                  b.bm.faces.new((inner[i][j], inner[k][j + 1], inner[k][j])), b.bm.faces.new((inner[i][j], inner[i][j + 1], inner[k][j + 1]))]
        for j in (0, rows):
            g += [b.bm.faces.new((outer[i][j], inner[i][j], inner[k][j])), b.bm.faces.new((outer[i][j], inner[k][j], outer[k][j]))]
    if not ring:
        for i in (0, cols - 1):
            for j in range(rows):
                groups[0] += [b.bm.faces.new((outer[i][j], outer[i][j + 1], inner[i][j + 1])), b.bm.faces.new((outer[i][j], inner[i][j + 1], inner[i][j]))]
    b._tag(groups[0], colors[0], bone)
    b._tag(groups[1], colors[1], bone)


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
    ref = refs.get("b")
    if not ref:
        return out, "face: hand numbers"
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
    out["eye"] = ((eyes[1]["x"] - eyes[0]["x"]) / 2 * s, zero, sum(g["x1"] - g["x0"] for g in eyes) / 4 * s, sum(g["y1"] - g["y0"] for g in eyes) / 4 * s)
    found.append("eyes")
    low = (box[0], max(g["y1"] for g in eyes) + (eyes[0]["y1"] - eyes[0]["y0"]), box[2], box[3])  # below the eyes
    tusks = pair(img, low, "tusk", 6)
    if tusks:
        out["tusk"] = ((tusks[1]["x"] - tusks[0]["x"]) / 2 * s, up(max(g["y1"] for g in tusks)), up(min(g["y0"] for g in tusks)),
                       sum(g["x1"] - g["x0"] for g in tusks) / 4 * s)
        found.append("tusks")
    nose = [g for g in animal_ref.blobs(img, box, face["rgb"]["nose"], face["tol"]["nose"], 12) if g["x0"] < origin[0] < g["x1"]]
    if nose:
        g = nose[0]
        out["nose"] = ((g["x1"] - g["x0"]) / 2 * s, up(g["y0"]), up(g["y1"]))
        found.append("nose")
    # The nose's tip: the foremost point of the side silhouette between the eyes and the mouth.
    side = ref.views["side"]
    rows = range(int(side.y1 - out["eye"][1] / side.mpp), int(side.y1 - out["tusk"][1] / side.mpp))
    firsts = [(int(np.argmax(ref.mask[y, side.x0:side.x1])) + side.x0, y) for y in rows if ref.mask[y, side.x0:side.x1].any()]
    if firsts:
        x, y = min(firsts)
        out["tip"] = (x / scale, y / scale)
        found.append("nose tip")
    return out, "face: %s read from sheet %s" % (", ".join(found), name)


# ---------------------------------------------------------------------------------------------------------

def humanoid(spec, refs=None, images=None):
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

    skin = spec["skin"](pal, z, k)
    shapes = spec["shapes"]
    gap = spec.get("joint", 5) * k

    trunk, report = ga.fit_trunk(spec["trunk"], body_ref, sheet, spec["spacing"], spec["tolerance"])
    b.notes.append(report)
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

    # Face: found on the sheets, seated on the skin by rays from the front
    tree = BVHTree.FromBMesh(b.bm)
    feat, note = measure_face(spec, refs, sheet, images)
    b.notes.append("face (px of the side sheet): eye %s  tusk %s  nose %s  tip %s" % tuple(str([round(v / k, 1) for v in feat[key]]) if key != "tip" else str([round(v) for v in feat[key]]) for key in ("eye", "tusk", "nose", "tip")))
    b.notes.append(note)

    def face(x, height, out=0.0):
        hit = tree.ray_cast(Vector((x, -2.0, height)), Vector((0, 1, 0)))[0]
        return (hit or Vector((x, -0.16, height))) + Vector((0, -out * k, 0))

    style = spec["face"]
    lat, ez, a, bh = feat["eye"]
    a, bh = a * style["eye_size"], bh * style["eye_size"]  # the sheet shows the iris, the eye is larger
    nw, n_top, n_low = feat["nose"]
    tx, ty = feat["tip"]
    bridge = x0 + face(0, n_top).y / k
    top_py = ground - n_top / k
    ga.horn(b, {"P": P, "k": k}, [[bridge + 3, top_py, 0, 0.7 * nw / k], [(bridge + tx + 12) / 2, (top_py + ty - 8) / 2, 0, 0.9 * nw / k],
                                  [tx + 13, ty - 8, 0, nw / k], [tx + 5, ty - 3, 0, 0.65 * nw / k], [tx + 0.5, ty, 0, 0.25 * nw / k]], pal["nose"], False, n=6)
    t_lat, t_base, t_tip, t_r = feat["tusk"]
    mouth = t_base - 1.5 * k
    for sign in (1, -1):
        eye = face(sign * lat, ez)
        look = Vector((sign * 0.25, -1.0, 0.05))
        b.dome(eye, look, 1.45 * a, 1.5 * k, pal["skin_dark"], "head", n=7, squash=0.75)  # socket
        b.dome(eye + Vector((0, -1.0 * k, 0)), look, a, 0.4 * a, pal["eye"], "head", n=6, squash=min(0.8, max(0.5, bh / a)), roll=sign * style["slant"])
        b.dome(eye + look.normalized() * (0.35 * a) + Vector((-sign * 0.18 * a, 0, 0)), look, 0.36 * a, 0.25 * a, pal["pupil"], "head", n=5)
        # brow: a heavy ridge slanting down to the nose
        heavy = style["brow"]
        tube(b, rod([(face(sign * 0.25 * lat, ez + 0.75 * bh, 2.0), 0.65 * a * heavy), (face(sign * lat, ez + 2.1 * bh, 4.5), 0.82 * a * heavy),
                     (face(sign * 1.75 * lat, ez + 2.6 * bh, 2.0), 0.6 * a * heavy)], "head"), pal["skin"], n=5, cap=0.5)
        b.dome(face(sign * 1.3 * lat, ez - 3.8 * bh, -1.0), Vector((sign * 0.5, -1, 0.1)), 1.6 * a, 0.32 * a, pal["cheek"], "head", n=6)  # cheekbone
        tube(b, rod([(face(0, mouth, 0.5), 3.4 * k), (face(sign * 0.95 * t_lat, mouth, 0.5), 3.2 * k), (face(sign * 1.7 * t_lat, mouth + 4 * k, 0.0), 2.0 * k)], "head"),
             pal["mouth"], n=4, cap=0.3)
        if style.get("tusks", True):
            tube(b, rod([(face(sign * t_lat, t_base - 2 * k, 2.5), t_r), (face(sign * 1.04 * t_lat, (t_base + t_tip) / 2, 4.0), 0.75 * t_r),
                         (face(sign * 1.06 * t_lat, t_tip, 4.5), 0.25 * t_r)], "head"), pal["tooth"], n=5, cap=0.5, flat=Vector((0, -1, 0)))
    b.dome(face(0, mouth - 14 * k, -2.0), Vector((0, -1, -0.25)), 15 * k, 6 * k, skin, "head", n=6, squash=0.6)  # chin

    # Pieces: the bare body's own cloth, then the gear
    skins = {"trunk": trunk, "leg": leg}
    read = 0
    for piece in spec["bare"] + spec["gear"]:
        b.part(piece["name"])
        kind = piece["kind"]
        both = ((False, "_l"), (True, "_r")) if piece.get("mirror") else ((False, ""),)
        if kind == "layer":
            lo, hi = sorted(z(v) for v in piece["py"])
            for mirror, s in both:
                read += layer(b, skins[piece["on"]], lo, hi, piece["grow"], col(piece["color"]), gear_ref if piece.get("read") else None,
                              flare=piece.get("flare", 0.0), lift=piece.get("lift", 0.0), hw=piece["hw"] * k if "hw" in piece else None,
                              cap=piece.get("cap", 0.05), n=12 if piece["on"] == "trunk" else 10, mirror=mirror, suffix=s,
                              profiles=shapes if piece["on"] == "trunk" else None)
        elif kind == "band":  # over the arm between two sideways distances
            rings = [x for x in arm if piece["lat"][0] * k <= x["c"].x <= piece["lat"][1] * k]
            for mirror, s in both:
                tube(b, rings, col(piece["color"]), s, n=8, mirror=mirror, cap=0.05, grow=piece["grow"] * k)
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
            drape(b, tops, lengths, (col(piece["color"]), col(piece["fold"])), "hips", rows=piece.get("rows", 3), flare=piece.get("flare", 0.0),
                  wave=piece.get("wave", 0.0), lean=piece.get("lean", 0.0), ring=ring)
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
    b.notes.append("gear: %d thicknesses read from the dressed sheet" % read)
    b.notes.append("pieces: " + ", ".join(b.pieces))
    return b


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
            "skin": ("9da44c", B, (372, 368, 420, 388)), "skin_light": ("b3b661", B, (255, 440, 295, 470)), "skin_dark": ("=skin", 0.8),
            "cheek": ("=skin", 1.08), "knee": ("b09a5a", B, (218, 583, 236, 598)), "ear_in": ("c08a66", B, (178, 262, 212, 282)),
            "nose": ("c79370", B, (270, 292, 281, 310)), "mouth": "4a4a2a", "eye": "e2a31c", "pupil": "3a1c0c", "tooth": "e6dcb8", "nail": "b9a769",
            "cloth": ("5d4030", B, (255, 510, 295, 560)), "cloth_dark": ("=cloth", 0.82),
            "leather": ("7a4d32", A, (236, 402, 262, 430)), "leather_dark": ("=leather", 0.78), "leather_light": ("=leather", 1.22),
            "crown": ("8a5a3a", A, (238, 216, 262, 240)), "iron": ("8b8c90", A, (196, 352, 226, 372)), "iron_light": ("=iron", 1.25),
            "iron_dark": ("=iron", 0.68), "red": ("8e3d2e", A, (262, 520, 290, 560)), "red_dark": ("=red", 0.8),
            "skirt": ("6f5238", A, (214, 506, 240, 528)), "skirt_dark": ("=skirt", 0.82), "wrap": ("8e785a", A, (212, 612, 238, 650)),
            "wrap_dark": ("=wrap", 0.78),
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
            "tol": {"eye": 0.22, "tusk": 0.16, "nose": 0.10},
            # hand numbers, used where the sheets give nothing (pixels of the side sheet)
            "eye": (24, 278, 8.5, 5.3), "tusk": (17, 324, 306, 3.8), "nose": (11.5, 272, 312), "tip": (549, 311),
            "slant": -0.35, "brow": 1.0, "eye_size": 1.35,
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
            {"name": "skirt", "kind": "drape", "py": 499, "grow": 0.014, "cols": 20, "length": 46, "ragged": 0.5, "flare": 0.026, "wave": 0.006,
             "color": "skirt", "fold": "skirt_dark"},
            {"name": "skirt", "kind": "drape", "py": 510, "grow": 0.034, "arc": (-90, 30), "cols": 7, "length": 96, "point": 0.5, "ragged": 0.2,
             "wave": 0.006, "lean": 0.05, "rows": 4, "color": "red", "fold": "red_dark"},
            {"name": "skirt", "kind": "drape", "py": 510, "grow": 0.034, "arc": (90, 30), "cols": 7, "length": 92, "point": 0.5, "ragged": 0.2,
             "wave": 0.006, "lean": 0.05, "rows": 4, "color": "red_dark", "fold": "red"},
            {"name": "cap", "kind": "layer", "on": "trunk", "py": (262, 215), "grow": 0.011, "lift": 0.018, "color": "crown", "read": True, "cap": 0.4},
            {"name": "cap", "kind": "layer", "on": "trunk", "py": (264, 247), "grow": 0.019, "color": "iron", "read": True},
            {"name": "cap", "kind": "layer", "on": "trunk", "py": (250, 215), "grow": 0.026, "lift": 0.018, "hw": 8, "color": "iron_light", "cap": 0.4},
            {"name": "cap", "kind": "plate", "face": "side", "pts": [(612, 258), (641, 258), (641, 318), (627, 336), (612, 318)], "out": -2, "thick": 5,
             "color": "leather_dark", "bone": "head", "mirror": True},
            {"name": "pauldrons", "kind": "pauldron", "at": (659, 371, 64), "axis": (0.5, 0, 0.87), "along": 41, "across": 45, "height": 25,
             "colors": ("iron_light", "iron", "iron_light", "iron_dark"), "bone": "arm_upper", "mirror": True},
            {"name": "bracers", "kind": "band", "lat": (135, 182), "grow": 4, "color": "leather_dark", "mirror": True},
            {"name": "bracers", "kind": "band", "lat": (135, 147), "grow": 6.5, "color": "leather_light", "mirror": True},
            {"name": "bracers", "kind": "band", "lat": (169, 182), "grow": 5.5, "color": "leather", "mirror": True},
            {"name": "wraps", "kind": "layer", "on": "leg", "py": (656, 604), "grow": 0.008, "color": "wrap", "read": True, "mirror": True},
            {"name": "wraps", "kind": "layer", "on": "leg", "py": (623, 613), "grow": 0.012, "color": "wrap_dark", "mirror": True},
            {"name": "wraps", "kind": "layer", "on": "leg", "py": (645, 635), "grow": 0.012, "color": "wrap_dark", "mirror": True},
        ],
        # What is worn together: the rows of the preview and the two comparisons with the sheets
        "sets": {"body": ("b", ["body", "loincloth"]), "dressed": ("a", ["body", "belt", "jerkin", "skirt", "cap", "pauldrons", "bracers", "wraps"])},
    }


HUMANOIDS = {"goblin": goblin_spec}


# ---------------------------------------------------------------------------------------------------------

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
    rows, head = [], None
    for name, make in HUMANOIDS.items():
        if ONLY and name not in ONLY:
            continue
        spec = make()
        x0, k = spec["sheet"]
        refs, images = {}, {}
        if not PLAIN:
            for key in "ba":
                refs[key] = animal_ref.Ref(os.path.join(ROOT, spec["sheets"][key]), x0, k, order=("front", "side", "back", "top"),
                                           columns=spec["columns"][key], blank=spec["blank"][key])
            if "c" in spec["sheets"]:
                images["c"] = animal_ref.load_image(os.path.join(ROOT, spec["sheets"]["c"]))
        builder = humanoid(spec, refs, images)
        ground = builder.ground
        whole = builder.finish(name.capitalize(), mat)
        for note in builder.notes:
            print("  " + note)
        parts = split(whole, builder.pieces, mat)
        print("%-10s %s" % (name, "  ".join("%s %d" % (n, len(o.data.polygons)) for n, o in parts.items())))
        bpy.ops.object.select_all(action="DESELECT")
        for o in parts.values():
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True,
                                  export_yup=True, export_colors=True, export_normals=True, export_texcoords=False, export_apply=True)
        for label, (key, names) in spec["sets"].items():
            group = [parts[n] for n in names if n in parts]
            rows.append(group)
            tris = tris_of(group)
            size = tris.reshape(-1, 3).max(axis=0) - tris.reshape(-1, 3).min(axis=0)
            print("%-10s %-8s tris: %d  size (m): %.2f x %.2f x %.2f" % (name, label, len(tris), size[0], size[1], size[2]))
            if COMPARE and refs:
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
    if HEADS:
        render(HEADS, rows, head=head)
    elif RENDER:
        render(RENDER, rows)


if __name__ == "__main__":
    main()
