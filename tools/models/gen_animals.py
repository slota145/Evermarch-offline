"""Animals T1-T6 built from code (D-299): hare, later deer, boar, wolf, bear, wisent.

blender -b -P tools/models/gen_animals.py -- game/assets/animals [--only hare] [--render sheet.png]
        [--plain] [--compare dir]

Every animal is drawn over its reference sheet (concept-art/referencje/ref_zwierze_*_a.jpg, left side view):
shapes are given in pixels of that view (sheet scaled to 2000 px width) and turned into metres by `Sheet`.
An animal is a set of closed shells (torso, head, ears, legs...), each a loft of rings along a path in the
side plane; left/right parts are mirrored. Flat shaded, colours in the vertex attribute "Col" (linear values,
so the imported glTF material shows them as painted), no UVs, one material. Front looks along -Y, feet on z = 0.

The numbers in the code are only a first guess. With the reference sheet at hand (animal_ref.py, D-307):
1. fit: every ring probes the silhouettes (side: up and down, top / front / back: sideways) and takes its
   radii from them; a probe that lands far from the guess (another body part in the way) is ignored;
2. refine: where the silhouette between two rings is not what the loft gives, a ring is added there;
3. colours: the sheet is reduced to a few flat colours and projected on the faces from the view each face
   looks at; faces that straddle two colours are split;
4. compare: silhouette overlap with the reference per view, printed and drawn (--compare).
--plain builds the first guess alone (hand numbers, hand colours).

Every shell is tagged with the bone it will follow (face layer "bone"), ready for the skeleton step.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animal_ref  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "game/assets/animals"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""
COMPARE = ARGS[ARGS.index("--compare") + 1] if "--compare" in ARGS else ""
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else []
PLAIN = "--plain" in ARGS
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SUN = Vector((-0.45, -0.5, 0.74)).normalized()
BONES = ["root", "spine", "chest", "neck", "head", "ear_l", "ear_r", "tail",
         "front_upper_l", "front_lower_l", "front_foot_l", "front_upper_r", "front_lower_r", "front_foot_r",
         "hind_upper_l", "hind_lower_l", "hind_foot_l", "hind_upper_r", "hind_lower_r", "hind_foot_r"]
# Which reference views may colour a shell (bits of the face layer "paint").
SIDE, TOP, FRONT, BACK = 1, 2, 4, 8
DARK = 16   # the shell may take the sheet's darkest colour (elsewhere it is an eye, an outline, a cast shadow)
SHADE = 32  # faces that do not look up may take fur darker than the main colour (elsewhere it is painted shadow)
VIEW_BITS = {"side": SIDE, "side_far": SIDE, "top": TOP, "front": FRONT, "back": BACK}
VIEW_DIRS = {"side": Vector((1, 0, 0)), "side_far": Vector((-1, 0, 0)), "top": Vector((0, 0, 1)),
             "front": Vector((0, -1, 0)), "back": Vector((0, 1, 0))}


def rgb(h):
    return Vector((int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0))


def linear(c):
    return tuple(max(0.0, min(1.0, v)) ** 2.2 for v in c)


class Sheet:
    """Reference side view -> metres. `x0`: pixel column of the body centre, `ground`: pixel row of the feet."""

    def __init__(self, x0, ground, metres_per_px):
        self.x0, self.ground, self.k = x0, ground, metres_per_px

    def p(self, px, py, lat=0.0):
        """Pixel of the left side view (+ sideways offset in pixels, + = the animal's left) -> Blender point."""
        return Vector((lat * self.k, (px - self.x0) * self.k, (self.ground - py) * self.k))


class Builder:
    def __init__(self, seed):
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.bone = self.bm.faces.layers.int.new("bone")
        self.paint = self.bm.faces.layers.int.new("paint")
        self.base = self.bm.faces.layers.float_vector.new("base")
        self.rng = random.Random(seed)
        self.jobs = []  # (faces, colour function(centre, normal) -> Vector)

    def _ring(self, c, t, hw, rt, rb, n):
        u = Vector((0.0, t.z, -t.y))  # in the side plane, at right angles to the path
        pts = []
        for k in range(n):
            a = 2.0 * math.pi * (k + 0.5) / n
            s = math.sin(a)
            pts.append(c + Vector((hw * math.cos(a), 0, 0)) + u * ((rt if s >= 0 else rb) * s))
        return pts

    def loft(self, path, color, bone, n=8, mirror=False, cap=0.35, paint=0):
        """path: [(centre, half width, radius towards the path's left-hand side, radius to the other side)].
        For a path running forward the left-hand side is up. `mirror` flips the shell to the other side."""
        rings = []
        for i, (c, hw, rt, rb) in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)][0] - path[max(i - 1, 0)][0]).normalized()
            rings.append(self._ring(c, t, hw, rt, rb, n))
        first = (path[0][0] - path[1][0]).normalized() * (cap * max(path[0][2], path[0][3]))
        last = (path[-1][0] - path[-2][0]).normalized() * (cap * max(path[-1][2], path[-1][3]))
        tips = [path[0][0] + first, path[-1][0] + last]
        if mirror:
            rings = [[Vector((-p.x, p.y, p.z)) for p in r] for r in rings]
            tips = [Vector((-p.x, p.y, p.z)) for p in tips]
        vr = [[self.bm.verts.new(p) for p in r] for r in rings]
        vt = [self.bm.verts.new(p) for p in tips]
        faces = []
        for i in range(len(vr) - 1):
            for k in range(n):
                a, b, c, d = vr[i][k], vr[i][(k + 1) % n], vr[i + 1][(k + 1) % n], vr[i + 1][k]
                if (i + k) % 2:
                    faces += [self.bm.faces.new((a, b, c)), self.bm.faces.new((a, c, d))]
                else:
                    faces += [self.bm.faces.new((a, b, d)), self.bm.faces.new((b, c, d))]
        for k in range(n):
            faces.append(self.bm.faces.new((vt[0], vr[0][(k + 1) % n], vr[0][k])))
            faces.append(self.bm.faces.new((vt[1], vr[-1][k], vr[-1][(k + 1) % n])))
        self._tag(faces, color, bone, paint)

    def dome(self, centre, normal, radius, height, color, bone, n=6, mirror=False, squash=1.0):
        """A small bump (eye, nose): ring of n points around `normal`, one point on top."""
        normal = normal.normalized()
        side = normal.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
        up = side.cross(normal)
        pts = [centre + side * (radius * math.cos(2 * math.pi * k / n)) + up * (radius * squash * math.sin(2 * math.pi * k / n))
               for k in range(n)] + [centre + normal * height, centre - normal * (radius * 0.5)]
        if mirror:
            pts = [Vector((-p.x, p.y, p.z)) for p in pts]
        v = [self.bm.verts.new(p) for p in pts]
        faces = []
        for k in range(n):
            faces.append(self.bm.faces.new((v[n], v[k], v[(k + 1) % n])))
            faces.append(self.bm.faces.new((v[n + 1], v[(k + 1) % n], v[k])))
        self._tag(faces, color, bone)

    def ear(self, base, tip, facing, width, depth, colors, bone, mirror=False):
        """A cupped leaf: brown back, dark rim, pink inside, black tip. `facing`: where the opening looks."""
        axis = tip - base
        length = axis.length
        axis.normalize()
        w = axis.cross(facing).normalized()
        d = w.cross(axis).normalized()  # out of the opening
        profile = [(0.0, 0.42), (0.2, 0.8), (0.45, 1.0), (0.7, 0.86), (0.88, 0.52), (1.0, 0.14)]
        rings = []
        for t, f in profile:
            c = base + axis * (length * t) - d * (depth * 0.5 * math.sin(math.pi * t))  # slight backward bow
            ww, dd = width * f, depth * f
            rings.append([c - w * ww, c - d * dd, c + w * ww, c + w * (ww * 0.66) + d * (dd * 0.1),
                          c - d * (dd * 0.35), c - w * (ww * 0.66) + d * (dd * 0.1)])
        ends = [base - axis * (0.02 * length), tip + axis * (0.03 * length)]
        if mirror:
            rings = [[Vector((-p.x, p.y, p.z)) for p in r] for r in rings]
            ends = [Vector((-p.x, p.y, p.z)) for p in ends]
        vr = [[self.bm.verts.new(p) for p in r] for r in rings]
        ve = [self.bm.verts.new(p) for p in ends]
        kinds = ["back", "back", "rim", "inside", "inside", "rim"]
        groups = {}
        for i in range(len(vr) - 1):
            t_mid = (profile[i][0] + profile[i + 1][0]) / 2.0
            for k in range(6):
                a, b, c, dd_ = vr[i][k], vr[i][(k + 1) % 6], vr[i + 1][(k + 1) % 6], vr[i + 1][k]
                kind = kinds[k]
                if t_mid > 0.72 and kind != "inside":
                    kind = "tip"
                elif t_mid > 0.9:
                    kind = "tip"
                groups.setdefault(kind, []).extend([self.bm.faces.new((a, b, c)), self.bm.faces.new((a, c, dd_))])
        for k in range(6):
            groups.setdefault("back", []).append(self.bm.faces.new((ve[0], vr[0][(k + 1) % 6], vr[0][k])))
            groups.setdefault("tip", []).append(self.bm.faces.new((ve[1], vr[-1][k], vr[-1][(k + 1) % 6])))
        for kind, faces in groups.items():
            self._tag(faces, lambda c, n, col=colors[kind]: col, bone)

    def _tag(self, faces, color, bone, paint=0):
        for f in faces:
            f[self.bone] = BONES.index(bone)
            f[self.paint] = paint
        self.jobs.append((faces, color))

    def finish(self, name, material, ref=None):
        bm = self.bm
        # Every shell is closed, so normals can be found per shell.
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        for faces, color in self.jobs:
            for f in faces:
                f[self.base] = color(f.calc_center_median(), f.normal) if callable(color) else color
        if ref:
            project_colors(self, ref)
        for f in bm.faces:
            light = 0.86 + 0.2 * max(0.0, f.normal.dot(SUN)) + 0.06 * f.normal.z
            v = Vector(f[self.base]) * light * (1.0 + self.rng.uniform(-0.045, 0.045))
            for loop in f.loops:
                loop[self.col] = linear(v) + (1.0,)
        lo = 0.0 if ref else min(v.co.z for v in bm.verts)  # fitted feet already stand on the sheet's ground
        for v in bm.verts:
            v.co.z = max(0.0, v.co.z - lo)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        for p in mesh.polygons:
            p.use_smooth = False
        mesh.color_attributes.active_color = mesh.color_attributes["Col"]
        mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
        mesh.materials.append(material)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj


def triangles(bm):
    return np.array([[tuple(v.co) for v in f.verts] for f in bm.faces], dtype=np.float64)


def project_colors(b, ref, passes=3, max_new=1400):
    """Faces take the reference's flat colour from the view they look at (see the module docstring)."""
    bm = b.bm
    lab = ref.labels()
    k = len(ref.palette)
    pal = [Vector([float(x) for x in c]) for c in ref.palette]
    darkest = min(range(k), key=lambda i: sum(pal[i]))
    share = np.bincount(lab[lab >= 0], minlength=k)
    main = int(share.argmax())
    shade = [i for i in range(k) if i != darkest and sum(pal[i]) < sum(pal[main])]
    # Slightly lighter fur of the same tint is the main colour in the sheet's light: one colour.
    lit = [i for i in range(k) if sum(pal[i]) > sum(pal[main]) and animal_ref.tone_gap(ref.palette[i], ref.palette[main]) < 0.2]
    pal[main] = sum((pal[i] * float(share[i]) for i in lit + [main]), Vector((0, 0, 0))) / float(sum(share[i] for i in lit + [main]))
    print("palette:", " ".join("%02x%02x%02x" % tuple(int(255 * x) for x in c) for c in pal))
    # Hand colours snap to the sheet's palette, so painted and projected faces share the same hues.
    for f in bm.faces:
        if f[b.paint]:
            c = Vector(f[b.base])
            f[b.base] = min((q for i, q in enumerate(pal) if i != darkest or f[b.paint] & DARK), key=lambda q: (q - c).length_squared)
    added = 0
    for step in range(passes):
        faces = list(bm.faces)
        tris = triangles(bm)
        counts = {}
        for name in VIEW_DIRS:
            ids = animal_ref.raster(ref.views[name], tris, lab.shape)
            ok = (ids >= 0) & (lab >= 0)
            c = np.zeros((len(faces), k), dtype=np.int32)
            np.add.at(c, (ids[ok], lab[ok]), 1)
            counts[name] = c
        mixed = []
        for i, f in enumerate(faces):
            if not f[b.paint]:
                continue
            order = sorted(VIEW_DIRS, key=lambda nm: -f.normal.dot(VIEW_DIRS[nm]))
            for name in order:
                if f.normal.dot(VIEW_DIRS[name]) < 0.3:
                    break
                c = counts[name][i]
                total = int(c.sum())
                if not (f[b.paint] & VIEW_BITS[name]) or total < 6:
                    continue
                c = c.copy()
                c[main] += int(c[lit].sum())
                c[lit] = 0
                if not f[b.paint] & SHADE and f.normal.z < 0.3:
                    c[main] += int(c[shade].sum())
                    c[shade] = 0
                if not f[b.paint] & DARK:
                    c[darkest] = 0
                total = int(c.sum())
                if total < 6:
                    continue
                best = int(c.argmax())
                f[b.base] = pal[best]
                if c[best] < 0.7 * total and total > 50:
                    mixed.append(f)
                break
        if step == passes - 1 or not mixed or added >= max_new:
            break
        for f in mixed:  # split in four; the next pass colours the pieces
            if added >= max_new:
                break
            va, vb, vc = f.verts
            ab, bc, ca = (bm.verts.new((p.co + q.co) / 2) for p, q in ((va, vb), (vb, vc), (vc, va)))
            for tri in ((va, ab, ca), (ab, vb, bc), (ca, bc, vc), (ab, bc, ca)):
                bm.faces.new(tri, f)
            bm.faces.remove(f)
            added += 3
        bm.normal_update()


def frames(rows, sheet):
    """Centre and in-plane normal of every ring of a path given in sheet pixels."""
    cs = [sheet.p(r[0], r[1], r[2]) for r in rows]
    out = []
    for i, c in enumerate(cs):
        t = (cs[min(i + 1, len(cs) - 1)] - cs[max(i - 1, 0)]).normalized()
        out.append((c, Vector((0.0, t.z, -t.y))))
    return out


def probe(part, rows, i, ref, sheet):
    """Row i with its radii (and position) read from the reference silhouettes. A reading that is far from
    the guess is dropped: there another part of the body is in the way."""
    row = list(rows[i])
    px, py, lat, hw, rt, rb, flags = row
    c, u = frames(rows, sheet)[i]
    k, n = sheet.k, part.get("n", 8)
    smax = max(math.sin(2 * math.pi * (j + 0.5) / n) for j in range(n))
    cmax = max(math.cos(2 * math.pi * (j + 0.5) / n) for j in range(n))

    def reach(view, direction):
        return ref.first_exit(view, c, direction)

    def one(d, guess):
        return d if d is not None and 0.6 * guess <= d <= 1.7 * guess else None

    def pair(d1, d2, guess):
        return d1 is not None and d2 is not None and 0.6 * guess <= d1 + d2 <= 1.8 * guess

    up, down = reach("side", u) if "t" in flags else None, reach("side", -u) if "b" in flags else None
    if "t" in flags and "b" in flags:
        if pair(up, down, (rt + rb) * k * smax):
            if part.get("recentre"):  # limbs: the path runs through the middle of the silhouette
                moved = c + u * ((up - down) / 2)
                row[0], row[1] = sheet.x0 + moved.y / k, sheet.ground - moved.z / k
                row[4] = row[5] = (up + down) / 2 / k / smax
            else:
                row[4], row[5] = up / k / smax, down / k / smax
    else:
        if one(up, rt * k * smax):
            row[4] = up / k / smax
        if one(down, rb * k * smax):
            row[5] = down / k / smax
    if "g" in flags:  # stands on the ground
        row[5] = sheet.ground - row[1]
    if "w" in flags:
        view, x = part.get("wview", "top"), Vector((1, 0, 0))
        out, inn = reach(view, x), reach(view, -x)
        if lat == 0:
            got = [d for d in (out, inn) if one(d, hw * k * cmax)]
            if got:
                row[3] = sum(got) / len(got) / k / cmax
        elif pair(out, inn, 2 * hw * k * cmax):
            row[2] = lat + (out - inn) / 2 / k
            row[3] = (out + inn) / 2 / k / cmax
    if "c" in flags:  # no wider than the outline seen from behind
        half = ref.half_width("back", c.z)
        if half:
            row[3] = min(row[3], half / k / cmax)
    # Legs seen from the front or back overlap each other: only the outline as a whole can be trusted.
    if "o" in flags:  # outermost thing at this height: its outer edge is the outline's
        half = ref.half_width(part["wview"], c.z)
        if half and 0.5 * (lat + hw * cmax) <= half / k <= 1.6 * (lat + hw * cmax):
            row[2] = half / k - row[3] * cmax
    if "i" in flags:  # innermost: its inner edge is the gap between the legs
        gap = ref.half_gap(part["wview"], c.z)
        if gap is not None and gap / k < lat:
            row[2] = gap / k + row[3] * cmax
    return row


def fit(parts, ref, sheet, tolerance=3.5, max_rings=12):
    """Radii from the silhouettes, then extra rings where the silhouette between two rings differs from
    the straight loft by more than `tolerance` sheet pixels. Returns how many rings were added."""
    added = 0
    start = {id(r): r[2] for part in parts for r in part["rows"]}
    for part in parts:
        rows = part["rows"]
        if not any(r[6] for r in rows):
            continue
        for i in range(len(rows)):
            rows[i][:] = probe(part, rows, i, ref, sheet)
        for _ in range(2):
            new = [rows[0]]
            for a, b in zip(rows, rows[1:]):
                flags = "".join(ch for ch in a[6] if ch in b[6])
                if flags and len(new) + 1 < max_rings and (sheet.p(a[0], a[1]) - sheet.p(b[0], b[1])).length > 0.025:
                    mid = [(a[j] + b[j]) / 2 for j in range(6)] + [flags]
                    got = probe(part, new + [mid, b], len(new), ref, sheet)
                    if max(abs(got[j] - mid[j]) for j in (0, 1, 2, 3, 4, 5)) > tolerance:
                        new.append(got)
                        added += 1
                new.append(b)
            rows[:] = new
        for i in range(len(rows)):
            rows[i][:] = probe(part, rows, i, ref, sheet)
    # A leg moves sideways as a whole: rings that could not be read follow the ones that could.
    chains = {}
    for part in parts:
        if part.get("wview", "top") != "top":
            chains.setdefault(part["name"].split("_")[0], []).append(part)
    for chain in chains.values():
        moves = [r[2] - start[id(r)] for part in chain for r in part["rows"] if id(r) in start and abs(r[2] - start[id(r)]) > 1e-6]
        if moves:
            shift = sum(moves) / len(moves)
            for part in chain:
                for r in part["rows"]:
                    if id(r) not in start or abs(r[2] - start[id(r)]) <= 1e-6:
                        r[2] += shift
    return added


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.95
    attr = m.node_tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    m.node_tree.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    return m


# ---------------------------------------------------------------------------------------------------------
# T1 hare (concept-art/referencje/ref_zwierze_t1_zajac_a.jpg / _b.jpg)

HARE = {
    "back": rgb("a59078"), "back2": rgb("96816a"), "spine": rgb("6a5642"), "flank": rgb("b8a286"),
    "cream": rgb("ebe2d2"), "leg": rgb("bca78a"), "foot": rgb("d3c3a7"), "black": rgb("2b2622"),
    "pink": rgb("dcaa9f"), "pink2": rgb("c48f86"), "rim": rgb("6e5a48"), "eye": rgb("1e1512"),
    "nose": rgb("7a5548"), "white": rgb("f1ede6"),
}


def hare(seed=1, ref=None):
    """ref: animal_ref.Ref of the sheet, or None for the hand numbers alone."""
    b = Builder(seed)
    s = Sheet(270, 700, 0.00136)  # 0.66 m nose to tail, ears reach 0.7 m
    if ref:
        s.ground = ref.views["side"].y1 * 2000.0 / ref.img.shape[1]
    P, k, pal, rng = s.p, s.k, HARE, b.rng

    def fur(c, n):
        """Torso: dark spine stripe, grey-brown back, lighter flanks, cream belly and bib."""
        if n.z < -0.45 or c.z < 0.2 or (c.y < -0.06 and c.z < 0.37 and n.y < -0.25 and abs(c.x) < 0.05):
            return pal["cream"]
        if n.z > 0.8 and abs(c.x) < 0.035 or (n.z > 0.5 and abs(c.x) < 0.07 and rng.random() < 0.45):
            return pal["spine"]
        if n.z > 0.35:
            return pal["back"] if rng.random() < 0.6 else pal["back2"]
        return pal["flank"] if c.z < 0.3 else pal["back"]

    def face(c, n):
        """Head: cream chin, muzzle and cheeks low at the front, darker bridge of the nose."""
        if n.z < -0.4 or (c.y < -0.2 and c.z < 0.4):
            return pal["cream"]
        if n.z > 0.75 and abs(c.x) < 0.025:
            return pal["back2"]
        return pal["back"] if n.z > 0.2 else pal["flank"]

    # Rows: px, py of the ring's centre in the side view, sideways offset, half width, radius towards the
    # path's left-hand side (up for a path running forward), radius to the other side, what to probe:
    # t / b = those two radii in the side view, w = the width in the part's `wview`, g = stands on the ground,
    # o / i = sideways position from the outline's outer edge / from the gap between the legs in `wview`.
    body = [
        dict(name="torso", bone="spine", n=10, color=fur, paint=SIDE | TOP | BACK, rows=[
            [476, 487, 0, 34, 36, 36, ""], [455, 486, 0, 62, 66, 66, "tc"], [410, 484, 0, 80, 82, 84, "tc"],
            [350, 479, 0, 82, 83, 84, "twc"], [290, 481, 0, 74, 74, 76, "tbwc"], [243, 484, 0, 64, 65, 68, "twc"],
            [205, 474, 0, 56, 59, 68, "t"]]),
        dict(name="neck", bone="neck", n=10, cap=0.1, color=fur, paint=SIDE | TOP | FRONT, rows=[
            [215, 470, 0, 54, 56, 66, "b"], [186, 446, 0, 50, 52, 64, "b"], [166, 414, 0, 46, 46, 54, "b"],
            [152, 388, 0, 40, 40, 44, ""]]),
        dict(name="head", bone="head", n=10, cap=0.3, color=face, paint=SIDE | TOP | FRONT, rows=[
            [202, 376, 0, 36, 34, 38, ""], [172, 368, 0, 57, 56, 58, "b"], [136, 373, 0, 59, 66, 58, "tbw"],
            [104, 391, 0, 49, 50, 47, "tbw"], [80, 407, 0, 36, 34, 34, "tbw"], [64, 417, 0, 23, 22, 22, "tb"]]),
        dict(name="tail", bone="tail", n=6, paint=0,  # too small to project: black on top, white underneath
            
             color=lambda c, n: pal["black"] if n.z > 0.15 else pal["white"], rows=[
            [474, 486, 0, 20, 20, 20, ""], [500, 510, 0, 28, 26, 24, "tb"], [524, 530, 0, 22, 18, 16, "tbw"],
            [540, 542, 0, 8, 6, 6, ""]]),
    ]
    legs = [
        # Front leg: shoulder inside the chest, straight leg, round paw forward.
        dict(name="front_upper", n=6, recentre=True, color=pal["leg"], wview="front", paint=SIDE | FRONT, rows=[
            [220, 500, 40, 24, 30, 30, ""], [230, 558, 41, 21, 24, 24, "tb"], [236, 604, 42, 18, 20, 20, "tbi"]]),
        dict(name="front_lower", n=6, recentre=True, color=pal["leg"], wview="front", paint=SIDE | FRONT, rows=[
            [236, 590, 42, 17, 19, 19, "tbi"], [235, 640, 43, 16, 17, 17, "tbi"], [233, 676, 43, 16, 17, 17, "tbi"]]),
        dict(name="front_foot", n=6, recentre=True, color=pal["foot"], wview="front", paint=SIDE | FRONT, rows=[
            [242, 680, 43, 16, 16, 19, ""], [214, 680, 44, 21, 18, 19, "tg"], [188, 685, 44, 21, 14, 14, "tg"],
            [172, 690, 44, 15, 9, 9, ""]]),
        # Hind leg folded in a Z: big thigh, shin back down to the hock, long foot forward.
        dict(name="hind_upper", n=8, wview="back", paint=SIDE | BACK,
             color=lambda c, n: pal["back"] if c.z > 0.24 else pal["flank"], rows=[
            [452, 446, 60, 24, 28, 28, ""], [428, 484, 72, 34, 62, 60, "bo"], [400, 530, 76, 34, 60, 62, "tbo"],
            [374, 568, 76, 25, 32, 34, "tbo"]]),
        dict(name="hind_lower", n=6, recentre=True, color=pal["leg"], wview="back", paint=SIDE | BACK, rows=[
            [378, 558, 78, 22, 27, 27, ""], [414, 604, 82, 18, 21, 21, "tbo"], [448, 642, 84, 16, 18, 18, "tbo"]]),
        dict(name="hind_foot", n=6, recentre=True, color=pal["foot"], wview="back", paint=SIDE | BACK, rows=[
            [460, 646, 84, 15, 16, 16, ""], [424, 664, 86, 19, 18, 18, "tbo"], [380, 678, 88, 21, 17, 19, "tgo"],
            [344, 688, 88, 16, 10, 10, ""]]),
    ]
    eye, eye_r = [126, 356], 16.0
    ear_tip = [222, 160, 70]
    if ref:
        b.added_rings = fit(body + legs, ref, s)
        head = body[2]["rows"]
        lo, hi = P(head[-1][0], head[2][1] + 30), P(head[1][0], head[2][1] - head[2][4])
        blob = ref.dark_blob("side", lo, hi)
        if blob:
            f = ref.img.shape[1] / 2000.0
            eye, eye_r = [blob[0][0] / f, blob[0][1] / f], max(11.0, min(22.0, blob[1] / k))
            ref.erase("side", blob[0], 2.2 * blob[1] / ref.views["side"].mpp)
        # Ear tip: the highest point of the side and front silhouettes.
        side, front = ref.views["side"], ref.views["front"]
        f = ref.img.shape[1] / 2000.0
        top = np.where(ref.mask[side.y0:side.y0 + 4, side.x0:side.x1])[1]
        spread = np.where(ref.mask[front.y0:front.y0 + 12, front.x0:front.x1])[1]
        ear_tip = [(side.x0 + top.mean()) / f, side.y0 / f + 3, (spread.max() - spread.min()) / 2 * front.mpp / k - 6]

    def path(rows, flip=1):
        return [(P(r[0], r[1], r[2]), r[3] * k, r[4] * k, r[5] * k) for r in rows]

    for part in body:
        b.loft(path(part["rows"]), part["color"], part["bone"], n=part["n"], cap=part.get("cap", 0.35),
               paint=part["paint"] if ref else 0)
    nose = body[2]["rows"][-1]
    b.dome(P(nose[0] - 6, nose[1] - 2), Vector((0, -1, 0.25)), 9 * k, 5 * k, pal["nose"], "head", n=5)
    head_w = max(r[3] for r in body[2]["rows"])
    for mirror in (False, True):
        side = "r" if mirror else "l"
        # Eye on the side of the head, in a pale ring.
        out = Vector((1, -0.25, 0.15))
        b.dome(P(eye[0], eye[1], head_w * 0.9), out, eye_r * 1.3 * k, 4 * k, pal["foot"], "head", n=7, mirror=mirror, squash=0.85)
        b.dome(P(eye[0], eye[1], head_w * 0.93), out, eye_r * k, eye_r * 0.6 * k, pal["eye"], "head", n=7, mirror=mirror, squash=0.92)
        b.dome(P(eye[0] - 5, eye[1] - 5, head_w * 0.93 + eye_r * 0.45), out, 4.5 * k, 3 * k, pal["white"], "head", n=4, mirror=mirror)
        b.ear(P(184, 322, 24), P(*ear_tip), Vector((0.68, -0.73, 0.1)), 44 * k, 20 * k,
              {"back": pal["back"], "rim": pal["rim"], "inside": pal["pink"], "tip": pal["black"]},
              "ear_" + side, mirror=mirror)
        for part in legs:
            b.loft(path(part["rows"]), part["color"], part["name"] + "_" + side, n=part["n"], mirror=mirror,
                   paint=part["paint"] if ref else 0)
    return b


ANIMALS = {"hare": (hare, "concept-art/referencje/ref_zwierze_t1_zajac_a.jpg", 270, 0.00136)}


def render(path, objects):
    """Five views of each animal in a row like the reference: left side, front, back, top, game camera."""
    scene = bpy.context.scene
    size = max(max(o.dimensions) for o in objects)
    step = size * 1.25
    rows = []
    for r, o in enumerate(objects):
        views = [Matrix.Rotation(math.radians(-90), 4, "Z"), Matrix.Identity(4), Matrix.Rotation(math.radians(180), 4, "Z"),
                 Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Rotation(math.radians(-90), 4, "Z"),
                 Matrix.Rotation(math.radians(55), 4, "X") @ Matrix.Rotation(math.radians(-50), 4, "Z")]
        for v, m in enumerate(views):
            c = o if v == 0 else o.copy()
            if v:
                bpy.context.collection.objects.link(c)
            lift = size * 0.3 if v == 3 else 0.0
            c.matrix_world = Matrix.Translation(((v - 2) * step, v * 0.01, -r * step + lift)) @ m
        rows.append(r)
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.42, 0.42, 0.42, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 2.6
    sun.rotation_euler = (math.radians(55), 0, math.radians(-35))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = step * 5.1
    cam.location = (0, -20, size * 0.5 - (len(objects) - 1) * step * 0.5)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    scene.render.resolution_x = 2000
    scene.render.resolution_y = int(2000 / 5.1 * 1.1 * len(objects))
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def build(name, mat, fitted, label=None):
    make, sheet, x0, k = ANIMALS[name]
    ref = animal_ref.Ref(os.path.join(ROOT, sheet), x0, k) if fitted else None
    builder = make(ref=ref)
    o = builder.finish(label or name.capitalize(), mat, ref)
    tris = np.array([[tuple(o.data.vertices[i].co) for i in p.vertices] for p in o.data.polygons])
    print("%-12s tris: %d  size (m): %.2f x %.2f x %.2f%s" % (
        o.name, len(tris), o.dimensions.x, o.dimensions.y, o.dimensions.z,
        "  rings added: %d" % builder.added_rings if fitted else ""))
    return o, tris


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material("Animal")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    objects = []
    for name in ANIMALS:
        if ONLY and name not in ONLY:
            continue
        o, tris = build(name, mat, not PLAIN)
        objects.append(o)
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True,
                                  export_yup=True, export_colors=True, export_normals=True, export_texcoords=False,
                                  export_apply=True)
        if COMPARE:  # first guess against the fitted model, both against the reference
            make, sheet, x0, k = ANIMALS[name]
            ref = animal_ref.Ref(os.path.join(ROOT, sheet), x0, k)
            os.makedirs(COMPARE, exist_ok=True)
            old = os.path.join(COMPARE, name + "_old.glb")  # an earlier model to compare with, if put there
            if os.path.exists(old):
                before = set(bpy.data.objects)
                bpy.ops.import_scene.gltf(filepath=old)
                plain = [o_ for o_ in bpy.data.objects if o_ not in before and o_.type == "MESH"][0]
                plain.name = name.capitalize() + "_old"
                plain.data.materials.clear()  # same preview material as the new model
                plain.data.materials.append(mat)
                attr = plain.data.color_attributes[0]
                attr.name = "Col"
                w = plain.matrix_world
                plain_tris = np.array([[tuple(w @ plain.data.vertices[i].co) for i in p.vertices] for p in plain.data.polygons])
                print("%-12s tris: %d" % (plain.name, len(plain_tris)))
            else:
                plain, plain_tris = build(name, mat, False, name.capitalize() + "_plain")
            objects.insert(len(objects) - 1, plain)
            for label, t in (("plain", plain_tris), ("fitted", tris)):
                scores, picture = animal_ref.compare(ref, t)
                animal_ref.save_image(os.path.join(COMPARE, "%s_%s_diff.png" % (name, label)), picture)
                print("%-7s overlap: %s  mean %.1f%%" % (label, "  ".join("%s %.1f%%" % (v, 100 * x) for v, x in scores.items()),
                                                         100 * sum(scores.values()) / len(scores)))
    if RENDER:
        render(RENDER, objects)


if __name__ == "__main__":
    main()
