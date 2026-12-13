"""Animals T1-T6 built from code (D-299): hare, deer, boar, wolf, bear, wisent.

blender -b -P tools/models/gen_animals.py -- game/assets/animals [--only hare] [--render sheet.png]
        [--plain] [--compare dir] [--pack pack.png] [--heads heads.png]

Without --only just the animals already in the game are written (IN_GAME); the others are built by name into
a scratch directory until their pack is wired in (D-311). --pack renders every built animal from the side at
one scale next to a 1.8 m figure. A new four-legged animal is a table for quadruped(); measure its sheet first
with tools/models/animal_propose.py.

Every animal is drawn over its reference sheet (concept-art/referencje/ref_zwierze_*_a.jpg, left side view):
shapes are given in pixels of that view (sheet scaled to 2000 px width) and turned into metres by `Sheet`.
Flat shaded, colours in the vertex attribute "Col" (linear values, so the imported glTF material shows them
as painted), no UVs, one material. Front looks along -Y, feet on z = 0.

The numbers in the code are only a first guess. With the reference sheet at hand (animal_ref.py, D-307, D-308):
1. trunk: rump, chest, neck and head are ONE skin (Builder.skin). fit_trunk walks the path every few pixels
   (densest on the head), cuts the side silhouette across the path and takes the back and belly points from
   it; widths come from the top view, the head's cross-section from the front view. Stations that say
   nothing new within the part's tolerance (head 1.5 px, body 3.5 px) are dropped;
2. legs: a rough fit of segments finds where a leg stands sideways (fit), then each leg is scanned the same
   way as one skin from shoulder or hip to the toes; tidy_leg keeps it smooth and attach seats it in the trunk;
3. eye: an ellipse measured in the side view (size, tilt), pushed out as far as the front view shows;
4. colours: the sheet only says WHERE the kinds of fur are (animal_ref.roles: main, light, warm, shade, dark),
   the colours themselves are the animal's clean palette (`zones`); painted light is not taken for a zone;
5. compare (--compare): silhouette overlap per view, the head on its own, the worst places as sheet pixels
   (to correct the first guess there), and the game-camera view, which the fitting never uses, as a check.
--plain builds the first guess alone (hand numbers, hand colours).

Every face is tagged with the bone it will follow (face layer "bone"), ready for the skeleton step.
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
import animal_clips  # noqa: E402
import horse_tack  # noqa: E402
import ox_tack  # noqa: E402
import animal_rig  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "game/assets/animals"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""
COMPARE = ARGS[ARGS.index("--compare") + 1] if "--compare" in ARGS else ""
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else []
PLAIN = "--plain" in ARGS
PACK = ARGS[ARGS.index("--pack") + 1] if "--pack" in ARGS else ""
HEADS = ARGS[ARGS.index("--heads") + 1] if "--heads" in ARGS else ""
ANIMS = ARGS[ARGS.index("--anims") + 1] if "--anims" in ARGS else ""  # contact sheet of the clips
MOVIE = ARGS[ARGS.index("--movie") + 1] if "--movie" in ARGS else ""  # folder for the clips' frames
TACK = ARGS[ARGS.index("--tack") + 1] if "--tack" in ARGS else ""  # horse: the six tiers side by side (coat + tack)
CHECK = ARGS[ARGS.index("--check") + 1] if "--check" in ARGS else ""  # folder for animal_check.py: numbers and travel strips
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


def muted(pal, amount, keep=("white", "black", "eye", "claw", "horn", "horn_tip", "hoof", "nose")):
    """A palette pulled towards grey: the game's light saturates warm browns well past the sheet (bear, wisent)."""
    out = {}
    for name, c in pal.items():
        grey = (c.x + c.y + c.z) / 3.0
        out[name] = c if name in keep else Vector(tuple(v + (grey - v) * amount for v in c))
    return out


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
        self.calm = 0.0  # faces smaller than this (m2) get less of the random tint
        self.joints = {}  # bone -> [where it starts, where it ends], for the skeleton (animal_rig)

    def _joint(self, bone, start, end):
        if bone in self.joints:
            self.joints[bone][1] = end
        else:
            self.joints[bone] = [start, end]

    def _ring(self, c, t, hw, rt, rb, n):
        u = Vector((0.0, t.z, -t.y))  # in the side plane, at right angles to the path
        pts = []
        for k in range(n):
            a = 2.0 * math.pi * (k + 0.5) / n
            s = math.sin(a)
            pts.append(c + Vector((hw * math.cos(a), 0, 0)) + u * ((rt if s >= 0 else rb) * s))
        return pts

    def loft(self, path, color, bone, n=8, mirror=False, cap=0.35, paint=0, joint=True):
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
        flip = Vector((-1, 1, 1)) if mirror else Vector((1, 1, 1))
        if joint:  # a small part riding on a bone (claws) leaves the bone's own ends alone
            self._joint(bone, path[0][0] * flip, path[-1][0] * flip)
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

    def skin(self, stations, color, n=12, cap=0.3, paint=0, profiles=None, mirror=False, suffix=""):
        """One continuous shell through rings given by their top and bottom points (the animal's back and belly
        lines): stations = [{"T", "B": points in the side plane, "hw": half width, "bone"}]. Each ring has a
        vertex exactly at T and at B, so the side silhouette is the two lines. profiles: {bone: f(v)} gives
        the half width (0..1 of hw) at height v (-1 bottom .. 1 top) instead of an ellipse. A station's "lat"
        moves its ring sideways (a limb); mirror builds it on the other side, suffix is added to the bones."""
        rings = []
        for st in stations:
            c, up = (st["T"] + st["B"]) / 2 + Vector((st.get("lat", 0.0), 0, 0)), (st["T"] - st["B"]) / 2
            shape = (profiles or {}).get(st["bone"])
            pts = []
            for k in range(n):
                a = math.pi / 2 + 2 * math.pi * k / n
                v, w = math.sin(a), math.cos(a)
                if shape and abs(v) < 0.999:
                    w = math.copysign(shape(v), w)
                pts.append(c + up * v + Vector((st["hw"] * w, 0, 0)))
            rings.append(pts)
        mid = [(st["T"] + st["B"]) / 2 + Vector((st.get("lat", 0.0), 0, 0)) for st in stations]
        size = [(st["T"] - st["B"]).length / 2 for st in stations]
        tips = [mid[0] + (mid[0] - mid[1]).normalized() * (cap * size[0]), mid[-1] + (mid[-1] - mid[-2]).normalized() * (cap * size[-1])]
        tips = [Vector((p.x, p.y, max(0.0, p.z))) for p in tips]
        if mirror:
            rings = [[Vector((-p.x, p.y, p.z)) for p in r] for r in rings]
            tips = [Vector((-p.x, p.y, p.z)) for p in tips]
        vr = [[self.bm.verts.new(p) for p in r] for r in rings]
        vt = [self.bm.verts.new(p) for p in tips]
        flip = Vector((-1, 1, 1)) if mirror else Vector((1, 1, 1))
        for i in range(len(vr) - 1):
            bone = stations[i].get("rig", stations[i]["bone"]) + suffix
            self._joint(bone, mid[i] * flip, mid[i + 1] * flip)
            faces = []
            for k in range(n):
                a, b, c, d = vr[i][k], vr[i][(k + 1) % n], vr[i + 1][(k + 1) % n], vr[i + 1][k]
                if (i + k) % 2:
                    faces += [self.bm.faces.new((a, b, c)), self.bm.faces.new((a, c, d))]
                else:
                    faces += [self.bm.faces.new((a, b, d)), self.bm.faces.new((b, c, d))]
            if i == 0:
                faces += [self.bm.faces.new((vt[0], vr[0][(k + 1) % n], vr[0][k])) for k in range(n)]
            if i == len(vr) - 2:
                faces += [self.bm.faces.new((vt[1], vr[-1][k], vr[-1][(k + 1) % n])) for k in range(n)]
            self._tag(faces, color, bone, self._paint(stations[i], paint))

    def dome(self, centre, normal, radius, height, color, bone, n=6, mirror=False, squash=1.0, roll=0.0):
        """A small bump (eye, nose): ring of n points around `normal`, one point on top. squash / roll: the ring
        is an ellipse (short axis = radius * squash) turned by roll radians."""
        normal = normal.normalized()
        side = normal.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
        up = side.cross(normal)
        side, up = side * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - side * math.sin(roll)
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

    def ear(self, base, tip, facing, width, depth, colors, bone, mirror=False, shape=None):
        """A cupped leaf: brown back, dark rim, pink inside, black tip. `facing`: where the opening looks.
        `shape`: (along 0..1, width factor) pairs when the ear is not a leaf (a wolf's triangle)."""
        axis = tip - base
        length = axis.length
        axis.normalize()
        w = axis.cross(facing).normalized()
        d = w.cross(axis).normalized()  # out of the opening
        profile = shape or [(0.0, 0.42), (0.2, 0.8), (0.45, 1.0), (0.7, 0.86), (0.88, 0.52), (1.0, 0.14)]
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
        flip = Vector((-1, 1, 1)) if mirror else Vector((1, 1, 1))
        self._joint(bone, base * flip, tip * flip)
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

    @staticmethod
    def _paint(station, paint):
        """A station's "paint": False = hand colours only, an int = extra bits (SHADE, DARK) for its ring."""
        own = station.get("paint", True)
        if own is False or not paint:
            return 0
        return paint if own is True else paint | own

    def _tag(self, faces, color, bone, paint=0):
        for f in faces:
            f[self.bone] = BONES.index(bone)
            f[self.paint] = paint
        self.jobs.append((faces, color))

    def finish(self, name, material, ref=None, zones=None):
        bm = self.bm
        # Every shell is closed, so normals can be found per shell.
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        for faces, color in self.jobs:
            for f in faces:
                f[self.base] = color(f.calc_center_median(), f.normal) if callable(color) else color
        if ref:
            project_colors(self, ref, zones)
        for f in bm.faces:
            light = 0.86 + 0.2 * max(0.0, f.normal.dot(SUN)) + 0.06 * f.normal.z
            grain = self.rng.uniform(-0.045, 0.045)
            if self.calm:  # small faces (a face's fine grid) would read as noise
                grain *= min(1.0, f.calc_area() / self.calm)
            v = Vector(f[self.base]) * light * (1.0 + grain)
            for loop in f.loops:
                loop[self.col] = linear(v) + (1.0,)
        lo = 0.0 if ref else min(v.co.z for v in bm.verts)  # fitted feet already stand on the sheet's ground
        for v in bm.verts:
            v.co.z = max(0.0, v.co.z - lo)
        self.weights = animal_rig.weights(bm, self.bone, BONES, self.joints) if "hind_upper_l" in self.joints else []  # four-legged only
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


def project_colors(b, ref, zones, passes=3, max_new=1400):
    """Where the colours are comes from the sheet, what they are from `zones`: a face takes the kind of fur
    (animal_ref.ROLES) seen in the view it looks at. zones = {role: colour or list of colours to pick from}."""
    bm = b.bm
    lab = ref.roles()
    k = len(animal_ref.ROLES)
    main, darkest, shade, light, warm = (animal_ref.ROLES.index(r) for r in ("main", "dark", "shade", "light", "warm"))

    def colour(i):
        z = zones[animal_ref.ROLES[i]]
        return b.rng.choice(z) if isinstance(z, list) else z

    added = 0
    for step in range(passes):
        faces = list(bm.faces)
        tris = triangles(bm)
        seen = {}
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
            # The side view first: it is the one the sheet's painter (and the fitting) took most care of.
            order = sorted(VIEW_DIRS, key=lambda nm: -f.normal.dot(VIEW_DIRS[nm]) - (0.5 if nm.startswith("side") else 0.0))
            for name in order:
                if f.normal.dot(VIEW_DIRS[name]) < 0.3:
                    break
                if not (f[b.paint] & VIEW_BITS[name]):
                    continue
                c = counts[name][i].copy()
                # Painted light is not a zone: shadow under the body, highlights and warm glow on the back.
                if not f[b.paint] & SHADE and f.normal.z < 0.3:
                    c[main] += int(c[shade])
                    c[shade] = 0
                for kind, limit in ((light, 0.45), (warm, 0.6)):
                    if f.normal.z > limit:
                        c[main] += int(c[kind])
                        c[kind] = 0
                if not f[b.paint] & DARK:
                    c[darkest] = 0
                total = int(c.sum())
                if total < 6:
                    continue
                best = int(c.argmax())
                seen[f] = best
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
    # A lone face of another kind among its neighbours is the sheet's painted light or noise, not a zone.
    for _ in range(2):
        new = {}
        for f, kind in seen.items():
            around = [seen.get(g) for e in f.edges for g in e.link_faces if g is not f]
            around = [a for a in around if a is not None]
            if len(around) >= 2 and around.count(kind) == 0:
                new[f] = max(set(around), key=around.count)
        seen.update(new)
    for f, kind in seen.items():
        if zones.get(animal_ref.ROLES[kind]) is not None:  # None: that kind of fur keeps its hand colour
            f[b.base] = colour(kind)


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


def fit_trunk(rows, ref, sheet, spacing, tolerance):
    """The trunk (rump to nose) as stations for Builder.skin, scanned from the side silhouette.
    rows: [px, py, half width, radius up, radius down, flags, bone, (sideways offset)]: a sparse first guess.
    Limbs are scanned the same way along their own path, from the shoulder or hip to the toes. The path is
    resampled every `spacing[bone]` sheet pixels; each station cuts the silhouette at right angles to the path
    and takes its top and bottom points from it (flags t / b allow it; a cut that lands far from the guess is
    another body part in the way and is replaced by its neighbours' correction). Widths: w = from the top view,
    c = no wider than the outline from behind, x = from the front view around the station's own middle (a
    standing figure; a leg is also moved sideways to sit between its two edges). f = the outline's width seen from the front at that height
    (a neck), h = the hand width holds. Stations that say nothing new within `tolerance[bone]` sheet
    pixels are dropped, so detail stays where the outline has it. Returns (stations, report)."""
    k = sheet.k
    st = []

    def lat(row):
        return row[7] if len(row) > 7 else 0.0

    for a, b in zip(rows, rows[1:]):
        length = math.hypot(a[0] - b[0], a[1] - b[1])
        m = max(1, int(round(length / spacing[a[6]])))
        for j in range(m):
            f = j / m
            st.append({"px": a[0] + (b[0] - a[0]) * f, "py": a[1] + (b[1] - a[1]) * f,
                       "guess": [a[i] + (b[i] - a[i]) * f for i in (2, 3, 4)], "lat": (lat(a) + (lat(b) - lat(a)) * f) * k,
                       "flags": a[5] if j == 0 else "".join(ch for ch in a[5] if ch in b[5]), "bone": a[6], "key": j == 0,
                       "rig": a[8] if len(a) > 8 else a[6]})
    last = rows[-1]
    st.append({"px": last[0], "py": last[1], "guess": [last[2], last[3], last[4]], "lat": lat(last) * k, "flags": last[5],
               "bone": last[6], "key": True})
    cs = [sheet.p(x["px"], x["py"]) for x in st]
    for i, x in enumerate(st):
        t = (cs[min(i + 2, len(cs) - 1)] - cs[max(i - 2, 0)]).normalized()
        x["c"], x["u"] = cs[i], Vector((0.0, t.z, -t.y))

    def corrected(values, guesses):
        """Readings where there are some, elsewhere the guess scaled like the nearest readings."""
        known = [i for i, v in enumerate(values) if v is not None]
        if not known:
            return list(guesses)
        ratio = np.interp(range(len(values)), known, [values[i] / guesses[i] for i in known])
        return [values[i] if values[i] is not None else guesses[i] * ratio[i] for i in range(len(values))]

    def reading(d, guess):
        return d if d is not None and 0.6 * guess <= d <= 1.7 * guess else None

    if ref is None:  # the first guess alone
        for x in st:
            x["flags"] = ""
    up = [reading(ref.first_exit("side", x["c"], x["u"]), x["guess"][1] * k) if "t" in x["flags"] else None for x in st]
    down = [reading(ref.first_exit("side", x["c"], -x["u"]), x["guess"][2] * k) if "b" in x["flags"] else None for x in st]
    wide = []
    for x in st:
        view = "top" if "w" in x["flags"] else "front" if "x" in x["flags"] else None
        at = x["c"] + Vector((x["lat"], 0, 0))  # x: a standing figure, the width is in the front view
        got = [reading(ref.first_exit(view, at, Vector((sign, 0, 0))), x["guess"][0] * k) for sign in (1, -1)] if view else []
        if view == "front" and x["lat"] and any(got):  # a leg: keep it centred between its two edges
            if all(got):
                x["lat"] += (got[0] - got[1]) / 2
            else:  # one edge only (the other leg or cloth is in the way): the width holds, the edge decides
                x["lat"] += (got[0] - x["guess"][0] * k) if got[0] else -(got[1] - x["guess"][0] * k)
                got = []
        got = [g for g in got if g]
        wide.append(sum(got) / len(got) if got else None)
    read = sum(v is not None for v in up + down + wide)
    up = corrected(up, [x["guess"][1] * k for x in st])
    down = corrected(down, [x["guess"][2] * k for x in st])
    wide = corrected(wide, [x["guess"][0] * k for x in st])
    wide = [x["guess"][0] * k if "h" in x["flags"] else w for x, w in zip(st, wide)]  # h: the hand width holds
    for i, x in enumerate(st):
        x["T"], x["B"], x["hw"] = x["c"] + x["u"] * up[i], x["c"] - x["u"] * down[i], wide[i]
        x["T"].z, x["B"].z = max(0.0, x["T"].z), max(0.0, x["B"].z)  # nothing goes below the ground
        if "c" in x["flags"]:
            half = ref.half_width("back", x["c"].z)
            if half:
                x["hw"] = min(x["hw"], half)
        if "f" in x["flags"] and ref:  # the widest thing at its height seen from the front (a neck): that outline's width
            half = ref.half_width("front", x["c"].z)
            if half and 0.6 * x["hw"] <= half <= 1.7 * x["hw"]:
                x["hw"] = half

    def crosses(p, q):
        """Do the cuts of two stations cross inside the body?"""
        def side(a, b, c):
            return (b.y - a.y) * (c.z - a.z) - (b.z - a.z) * (c.y - a.y)
        return side(p["B"], p["T"], q["B"]) * side(p["B"], p["T"], q["T"]) < 0 and side(q["B"], q["T"], p["B"]) * side(q["B"], q["T"], p["T"]) < 0

    i, crossed = 1, 0
    while i < len(st):
        if crosses(st[i - 1], st[i]) and not st[i]["key"]:
            st.pop(i)
            crossed += 1
        else:
            i += 1
    total = len(st)
    changed = True
    while changed:  # drop stations that lie on the line between their neighbours
        changed = False
        i = 1
        while i < len(st) - 1:
            a, x, b = st[i - 1], st[i], st[i + 1]
            tol = tolerance[x["bone"]] * k
            f = (x["c"] - a["c"]).length / max(1e-9, (x["c"] - a["c"]).length + (b["c"] - x["c"]).length)
            flat = all((x[key] - (a[key] + (b[key] - a[key]) * f)).length < tol for key in ("T", "B")) and \
                abs(x["hw"] - (a["hw"] + (b["hw"] - a["hw"]) * f)) < tol and abs(x["lat"] - (a["lat"] + (b["lat"] - a["lat"]) * f)) < tol
            if flat and x["bone"] == a["bone"] and (b["c"] - a["c"]).length < 0.09:
                st.pop(i)
                changed = True
                i += 1  # keep the next one: never thin a whole run at once
            else:
                i += 1
    if ref is None:
        st = [x for x in st if x["key"]]
    report = "trunk: %d readings, %d stations kept of %d (%s), %d crossing cuts removed" % (
        read, len(st), total, ", ".join("%s %d" % (bn, sum(x["bone"] == bn for x in st)) for bn in dict.fromkeys(x["bone"] for x in st)), crossed)
    return st, report


def leg_rows(chain):
    """Fitted segments of a limb (dicts with loft rows) as one path for fit_trunk: a segment that starts at
    the end of the one above does not repeat the joint."""
    rows = []
    for part in chain:
        for r in part["rows"]:
            if rows and math.hypot(r[0] - rows[-1][0], r[1] - rows[-1][1]) < 16:
                if len(rows[-1]) == 8:
                    rows[-1].append(part["name"])  # the joint: from here the skeleton's next bone carries the skin
                continue
            flags = "".join(ch for ch in r[6] if ch in "tb") if part.get("scan", True) else ""
            rows.append([r[0], r[1], r[3], r[4], r[5], flags, part["name"], r[2]])
    return rows


def tidy_leg(stations, sheet, name):
    """A scanned limb must stay one limb: its sideways position and width run smoothly from top to toes, and
    its thickness in the side view changes by a third between neighbouring rings at most (a ring that read
    the outline of another body part would stick out). Returns a line for the report."""
    for key in ("lat", "hw"):
        for _ in range(2):
            old = [x[key] for x in stations]
            for i in range(1, len(stations) - 1):
                stations[i][key] = 0.25 * old[i - 1] + 0.5 * old[i] + 0.25 * old[i + 1]
    fixed = 0
    for order in (range(1, len(stations)), range(len(stations) - 2, -1, -1)):
        for i in order:
            x, prev = stations[i], stations[i - 1 if order.start == 1 else i + 1]
            gap = (x["c"] - prev["c"]).length
            limit = (prev["T"] - prev["B"]).length * 1.33 + 0.5 * gap
            size = (x["T"] - x["B"]).length
            if size > limit:
                mid = (x["T"] + x["B"]) / 2
                x["T"], x["B"] = mid + (x["T"] - mid) * (limit / size), mid + (x["B"] - mid) * (limit / size)
                fixed += 1
    bends = [math.degrees((b["c"] - a["c"]).angle(c["c"] - b["c"])) for a, b, c in zip(stations, stations[1:], stations[2:])
             if (b["c"] - a["c"]).length > 1e-6 and (c["c"] - b["c"]).length > 1e-6]
    return "%s leg: one skin of %d rings, %d rings pulled back to their neighbours' thickness, sharpest bend %.0f deg" % (
        name, len(stations), fixed, max(bends))


def attach(limb, trunk, name):
    """The top of a limb must sit inside the trunk, or the limb hangs beside the body: pull it in.
    Returns a line for the report when it had to."""
    top = limb[0]
    c = (top["T"] + top["B"]) / 2
    near = min(trunk, key=lambda x: ((x["T"] + x["B"]) / 2 - c).length)
    limit = near["hw"] - 0.4 * top["hw"]
    if top["lat"] > limit:
        note = "%s leg: top moved in by %.0f mm to sit inside the trunk" % (name, 1000 * (top["lat"] - limit))
        top["lat"] = limit
        return note
    return ""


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

def scan_legs(b, legs, trunk, ref, sheet, hand=("foot",)):
    """Both pairs of legs as skins: {"front": stations, "hind": stations}. legs: the rough segments (see hare),
    already through fit() when there is a sheet. Segments named in `hand` keep their hand colours."""
    limbs = {}
    for name in ("front", "hind"):
        chain = [part for part in legs if part["name"].startswith(name)]
        limb, _ = fit_trunk(leg_rows(chain), ref, sheet, {part["name"]: 10 for part in chain}, {part["name"]: 2.0 for part in chain})
        b.notes += [n for n in (tidy_leg(limb, sheet, name), attach(limb, trunk, name)) if n]
        for x in limb:
            x["paint"] = not x["bone"].endswith(hand)
        limbs[name] = limb
    return limbs


def measure_eye(b, ref, sheet, eye, lo, hi):
    """The eye read from the sheet inside the side-view box lo..hi (sheet pixels), or the hand guess `eye`.
    The eye leaves the colour map: it is its own geometry."""
    if not ref:
        return eye
    k, f = sheet.k, ref.img.shape[1] / 2000.0
    got = ref.eye(sheet.p(*lo), sheet.p(*hi))
    if not got:
        b.notes.append("eye: not found, hand guess used")
        return eye
    ref.erase("side", got["px"], 1.3 * max(got["ring"], 1.6 * got["a"]) / ref.views["side"].mpp)
    eye = dict(got, px=(got["px"][0] / f, got["px"][1] / f))
    b.notes.append("eye: %.0f x %.0f px, tilt %.0f deg, ring %.0f px, %s" % (
        2 * eye["a"] / k, 2 * eye["b"] / k, math.degrees(eye["tilt"]), eye["ring"] / k,
        "outer edge %.0f px from the middle" % (eye["lat"] / k) if eye["lat"] else "not found in the front view"))
    return eye


def place_eye(b, sheet, eye, trunk, profiles, colors, mirror, glint=4.5):
    """Eye on the skin where the side view shows it, bulging as far as the front view shows, in a pale ring.
    colors: (ring, eye, glint)."""
    k = sheet.k
    centre = sheet.p(eye["px"][0], eye["px"][1])
    skin_at = surface(trunk, profiles, centre)[0]
    reach = eye["lat"] if eye["lat"] and skin_at - 0.004 < eye["lat"] < skin_at + 0.02 else skin_at + 0.007
    out = Vector((1, -0.22, 0.12))
    seat = centre + Vector((skin_at - 0.006, 0, 0))
    bulge = max(0.006, reach - skin_at + 0.004)
    b.dome(seat, out, eye["ring"], 0.006, colors[0], "head", n=8, mirror=mirror, squash=max(0.75, eye["b"] / eye["a"]), roll=eye["tilt"])
    b.dome(seat + Vector((0.003, 0, 0)), out, eye["a"], bulge, colors[1], "head", n=8, mirror=mirror, squash=eye["b"] / eye["a"], roll=eye["tilt"])
    b.dome(seat + Vector((bulge * 0.75, -0.3 * eye["a"], 0.3 * eye["b"])), out, glint * k, glint * k * 0.67, colors[2], "head", n=4, mirror=mirror)


HARE = {
    "back": rgb("a59078"), "back2": rgb("96816a"), "spine": rgb("6a5642"), "flank": rgb("b8a286"),
    "cream": rgb("ebe2d2"), "leg": rgb("bca78a"), "foot": rgb("d3c3a7"), "black": rgb("2b2622"),
    "pink": rgb("dcaa9f"), "pink2": rgb("c48f86"), "rim": rgb("6e5a48"), "eye": rgb("1e1512"),
    "nose": rgb("7a5548"), "white": rgb("f1ede6"), "ochre": rgb("b39468"),
}


def surface(stations, profiles, point):
    """Half width of the trunk's skin at a point of the side plane (0 outside it) and the station's bone."""
    best = None
    for a, b in zip(stations, stations[1:]):
        ca, cb = (a["T"] + a["B"]) / 2, (b["T"] + b["B"]) / 2
        f = (point - ca).dot(cb - ca) / max(1e-12, (cb - ca).length_squared)
        if -0.15 <= f <= 1.15:
            f = min(1.0, max(0.0, f))
            d = (point - (ca + (cb - ca) * f)).length
            if best is None or d < best[0]:
                best = (d, a, b, f)
    if best is None:
        return 0.0, ""
    _, a, b, f = best
    top, bottom, hw = a["T"].lerp(b["T"], f), a["B"].lerp(b["B"], f), a["hw"] + (b["hw"] - a["hw"]) * f
    up = (top - bottom) / 2
    v = (point - (top + bottom) / 2).dot(up) / max(1e-12, up.length_squared)
    if abs(v) >= 1:
        return 0.0, a["bone"]
    shape = (profiles or {}).get(a["bone"])
    return hw * (shape(v) if shape else math.sqrt(1 - v * v)), a["bone"]


def hare(seed=1, ref=None):
    """ref: animal_ref.Ref of the sheet, or None for the hand numbers alone."""
    b = Builder(seed)
    s = Sheet(270, 700, 0.00136)  # 0.66 m nose to tail, ears reach 0.7 m
    if ref:
        s.ground = ref.views["side"].y1 * 2000.0 / ref.img.shape[1]
    P, k, pal, rng = s.p, s.k, HARE, b.rng
    b.notes = []

    def fur(c, n):
        """Base coat where the sheet shows nothing (underside) or without a sheet: cream belly, bib and chin,
        dark stripe along the spine, lighter flanks."""
        if n.z < -0.45 or c.z < 0.2 or (c.y < -0.06 and c.z < 0.37 and n.y < -0.25 and abs(c.x) < 0.05):
            return pal["cream"]
        if c.y < -0.2 and c.z < 0.4:
            return pal["cream"]
        if n.z > 0.8 and abs(c.x) < 0.035 and c.y > -0.1:
            return pal["spine"]
        if n.z > 0.35:
            return pal["back"] if rng.random() < 0.6 else pal["back2"]
        return pal["flank"] if c.z < 0.3 else pal["back"]

    # The trunk is one skin from rump to nose. Rows: px, py of the middle in the side view, half width,
    # reach up and down across the path, what may be read from the sheet (t / b: top and bottom line in the
    # side view, w: width in the top view, c: no wider than the outline from behind), bone.
    trunk = [
        [476, 487, 34, 36, 36, "", "spine"], [455, 486, 62, 66, 66, "tc", "spine"], [410, 484, 80, 82, 84, "tc", "spine"],
        [350, 479, 82, 83, 84, "tbwc", "spine"], [290, 481, 74, 74, 76, "tbwc", "spine"], [243, 484, 64, 65, 68, "twc", "chest"],
        [212, 470, 56, 58, 92, "t", "chest"],
        [190, 446, 50, 54, 62, "b", "neck"], [172, 412, 46, 50, 54, "b", "neck"], [158, 386, 50, 54, 56, "b", "neck"],
        [136, 373, 58, 60, 56, "tbw", "head"], [104, 391, 49, 50, 47, "tbw", "head"], [80, 407, 36, 34, 34, "tbw", "head"],
        [64, 417, 23, 22, 22, "tb", "head"]]
    # Limbs: a first guess in segments. Rows: px, py, sideways offset, half width, radius towards the path's
    # left-hand side, radius to the other side, flags: t / b = those radii in the side view, o / i = sideways
    # position from the outline's outer edge / from the gap between the legs in `wview`. After this rough
    # fit each leg is scanned as one skin from the shoulder or hip to the toes (leg_rows, fit_trunk).
    legs = [
        dict(name="front_upper", n=6, recentre=True, wview="front", rows=[
            [220, 500, 40, 24, 30, 30, ""], [230, 558, 41, 21, 24, 24, "tb"], [236, 604, 42, 18, 20, 20, "tbi"]]),
        dict(name="front_lower", n=6, recentre=True, wview="front", rows=[
            [236, 604, 42, 17, 19, 19, ""], [235, 640, 43, 16, 17, 17, "tbi"], [236, 672, 43, 16, 17, 17, "tbi"]]),
        dict(name="front_foot", n=6, wview="front", rows=[
            [226, 684, 44, 24, 16, 16, "tb"], [200, 686, 46, 27, 14, 14, "tb"], [176, 691, 46, 20, 9, 9, "t"]]),
        dict(name="hind_upper", n=8, wview="back", rows=[
            [452, 446, 60, 24, 28, 28, ""], [428, 484, 72, 34, 62, 60, "bo"], [400, 530, 76, 34, 60, 62, "tbo"],
            [374, 568, 76, 25, 32, 34, "tbo"]]),
        dict(name="hind_lower", n=6, recentre=True, wview="back", rows=[
            [378, 558, 78, 22, 27, 27, ""], [414, 604, 82, 18, 21, 21, "tbo"], [446, 644, 84, 16, 18, 18, "tbo"]]),
        dict(name="hind_foot", n=6, wview="back", rows=[
            [424, 666, 86, 21, 18, 18, "tbo"], [380, 680, 88, 26, 17, 17, "tbo"], [346, 690, 88, 20, 10, 10, "t"]]),
    ]
    tail = dict(name="tail", n=6, recentre=True, rows=[[474, 486, 0, 20, 20, 20, ""], [500, 520, 0, 28, 26, 24, "tb"],
                                   [526, 541, 0, 22, 18, 16, "tbw"], [544, 552, 0, 8, 6, 6, ""]])

    shape = {"v": [-1.0, 1.0], "w": [1.0, 1.0]}

    def cheeks(v):
        """Head seen from the front: widest below the eyes, narrow forehead, rounded chin; with a sheet the
        width at every height is the front view's."""
        return (1 - abs(v) ** 4) ** 0.5 * (1.0 - 0.2 * max(0.0, v) - 0.08 * max(0.0, -v)) * float(np.interp(v, shape["v"], shape["w"]))

    profiles = {"head": cheeks}
    stations, report = fit_trunk(trunk, ref, s, {"spine": 22, "chest": 18, "neck": 12, "head": 8},
                                 {"spine": 3.5, "chest": 3.0, "neck": 2.5, "head": 1.5})
    b.notes.append(report)
    b.added_rings = len(stations) - len(trunk)  # where the outline asked for more than the first guess
    eye = {"px": (126, 356), "a": 16 * k, "b": 14 * k, "tilt": 0.0, "ring": 21 * k, "lat": None}
    ear_tip = [222, 160, 70]
    if ref:
        fit(legs + [tail], ref, s)
        f = ref.img.shape[1] / 2000.0
        head = [x for x in stations if x["bone"] == "head"]
        top = max(x["T"].z for x in head)
        # Cross-section of the head: the front view's width at heights across the widest head ring.
        wide = max(head, key=lambda x: x["hw"])
        vs = [i / 5.0 for i in range(-4, 5)]
        got = [ref.half_width("front", (wide["T"].z + wide["B"].z) / 2 + v * (wide["T"].z - wide["B"].z) / 2) for v in vs]
        ws = [min(1.3, max(0.6, g / (wide["hw"] * cheeks(v)))) if g else 1.0 for g, v in zip(got, vs)]
        shape["v"], shape["w"] = vs, ws
        b.notes.append("head cross-section (front view / first guess, chin to crown): " + " ".join("%.2f" % w for w in ws))
        eye = measure_eye(b, ref, s, eye, (60, s.ground - (top - 0.11) / k), (175, s.ground - top / k))
        # Ear tip: the highest point of the side and front silhouettes.
        side, front = ref.views["side"], ref.views["front"]
        tip = np.where(ref.mask[side.y0:side.y0 + 4, side.x0:side.x1])[1]
        spread = np.where(ref.mask[front.y0:front.y0 + 12, front.x0:front.x1])[1]
        ear_tip = [(side.x0 + tip.mean()) / f, side.y0 / f + 3, (spread.max() - spread.min()) / 2 * front.mpp / k - 6]
    limbs = scan_legs(b, legs, stations, ref, s)

    def leg_fur(c, n):
        if c.z < 0.045:
            return pal["foot"]
        return pal["leg"] if c.z < 0.2 else (pal["back"] if c.z > 0.24 else pal["flank"])

    b.skin(stations, fur, n=12, cap=0.25, paint=(SIDE | TOP | FRONT | BACK) if ref else 0, profiles=profiles)

    def path(rows):
        return [(P(r[0], r[1], r[2]), r[3] * k, r[4] * k, r[5] * k) for r in rows]

    b.loft(path(tail["rows"]), lambda c, n: pal["black"] if n.z > 0.15 else pal["white"], "tail", n=6)
    nose = stations[-1]
    b.dome((nose["T"] + nose["B"]) / 2 + Vector((0, -5 * k, 2 * k)), Vector((0, -1, 0.25)), 9 * k, 5 * k, pal["nose"], "head", n=5)
    ear_base = P(188, 342)
    ear_in = surface(stations, profiles, ear_base + Vector((0, 0, -10 * k)))[0]
    ear_lat = min(30 * k, 0.8 * ear_in) if ear_in else 30 * k
    if ear_lat < 30 * k:
        b.notes.append("ear: base moved in by %.0f px to sit inside the head" % (30 - ear_lat / k))
    ear_tip[0], ear_tip[2] = ear_tip[0] - 4, ear_tip[2] + 14
    for mirror in (False, True):
        side = "r" if mirror else "l"
        place_eye(b, s, eye, stations, profiles, (pal["foot"], pal["eye"], pal["white"]), mirror)
        b.ear(ear_base + Vector((ear_lat, 0, 0)), P(*ear_tip), Vector((0.8, -0.6, 0.1)), 50 * k, 20 * k,
              {"back": pal["back"], "rim": pal["rim"], "inside": pal["pink"], "tip": pal["black"]},
              "ear_" + side, mirror=mirror)
        for name, view in (("front", FRONT), ("hind", BACK)):
            b.skin(limbs[name], leg_fur, n=8, cap=0.3, paint=(SIDE | view) if ref else 0, mirror=mirror, suffix="_" + side)
    b.zones = {"main": [pal["back"], pal["back"], pal["back2"]], "light": pal["cream"], "warm": pal["ochre"],
               "shade": pal["spine"], "dark": pal["black"]}
    return b


DEER = {
    "body": rgb("b28a66"), "body2": rgb("a67f5c"), "lit": rgb("be9a72"), "cream": rgb("e0d0b2"), "mane": rgb("6e4a34"),
    "leg": rgb("93633f"), "hoof": rgb("3a302c"), "black": rgb("2a2320"), "eye": rgb("1a1210"), "white": rgb("f1ede6"),
    "antler": rgb("c9b592"), "tine": rgb("e2d6ba"), "ear_in": rgb("c7a08f"), "rim": rgb("7a5238"),
}


def deer(seed=2, ref=None):
    """Red deer stag, 1.14 m at the withers. ref: animal_ref.Ref of the sheet, or None for the hand numbers alone."""
    b = Builder(seed)
    s = Sheet(350, 747, 0.0031)
    if ref:
        s.ground = ref.views["side"].y1 * 2000.0 / ref.img.shape[1]
    P, k, pal, rng = s.p, s.k, DEER, b.rng
    b.notes = []

    def fur(c, n):
        """Base coat where the sheet shows nothing: cream underside and rump, dark mane under the neck."""
        if n.z < -0.5 and c.y > -0.35:
            return pal["cream"]
        if c.y > 0.5 and n.y > 0.5 and 0.7 < c.z < 1.0:
            return pal["cream"]
        if c.y < -0.35 and c.z < 1.05 and n.z < 0.2:
            return pal["mane"]
        return pal["body"] if rng.random() < 0.6 else pal["body2"]

    trunk = [
        [532, 462, 28, 22, 24, "h", "spine"], [505, 465, 68, 52, 60, "th", "spine"], [450, 468, 79, 76, 68, "th", "spine"],
        [400, 468, 77, 76, 66, "tbw", "spine"], [350, 472, 77, 78, 80, "tbw", "spine"], [300, 472, 79, 80, 80, "tbh", "spine"],
        [258, 468, 81, 86, 82, "th", "chest"], [225, 455, 72, 78, 70, "bh", "chest"],
        [205, 410, 56, 52, 62, "tbf", "neck"], [185, 365, 50, 40, 50, "tbf", "neck"], [170, 330, 42, 36, 44, "bf", "neck"],
        [150, 322, 36, 40, 46, "b", "head"], [128, 325, 34, 36, 42, "tbw", "head"], [100, 335, 26, 24, 32, "tbw", "head"],
        [78, 343, 20, 16, 22, "tbw", "head"], [63, 347, 13, 9, 11, "tb", "head"]]
    # A leg runs downwards, so "left of the path" is the front of the leg, "right" its back.
    legs = [
        dict(name="front_upper", n=6, recentre=True, wview="front", rows=[
            [262, 515, 38, 26, 34, 30, ""], [258, 570, 38, 18, 24, 20, "tb"], [255, 628, 38, 12, 15, 15, "tbi"]]),
        dict(name="front_lower", n=6, recentre=True, wview="front", rows=[
            [255, 665, 40, 8, 11, 11, "tbi"], [255, 703, 40, 8, 10, 10, "tbi"]]),
        dict(name="front_foot", n=6, wview="front", rows=[
            [248, 726, 38, 10, 14, 12, "tb"], [242, 744, 38, 12, 19, 14, "t"]]),
        dict(name="hind_upper", n=8, wview="back", rows=[
            [495, 460, 44, 28, 50, 45, ""], [480, 535, 46, 27, 66, 24, "o"], [484, 575, 46, 17, 36, 26, "tbo"]]),
        dict(name="hind_lower", n=6, recentre=True, wview="back", rows=[
            [505, 607, 46, 11, 17, 17, "tbo"], [500, 655, 46, 9, 11, 11, "tbo"], [493, 702, 46, 9, 11, 11, "tbo"]]),
        dict(name="hind_foot", n=6, wview="back", rows=[
            [486, 726, 46, 10, 14, 12, "tb"], [481, 744, 46, 12, 19, 14, "t"]]),
    ]

    def cheeks(v):
        """Long narrow head: flat forehead, cheeks below the middle, narrow jaw."""
        return (1 - abs(v) ** 3) ** 0.5 * (1.0 - 0.12 * max(0.0, v) - 0.3 * max(0.0, -v))

    def barrel(v):
        """Body seen from the front: widest low on the ribs, narrower along the back."""
        return (1 - abs(v) ** 2.2) ** 0.5 * (1.0 - 0.14 * v) / 1.02

    profiles = {"head": cheeks, "spine": barrel, "chest": barrel}
    stations, report = fit_trunk(trunk, ref, s, {"spine": 26, "chest": 20, "neck": 14, "head": 9},
                                 {"spine": 3.5, "chest": 3.0, "neck": 2.5, "head": 1.5})
    b.notes.append(report)
    b.added_rings = len(stations) - len(trunk)
    for x in stations:  # the dark mane is fur, not shadow
        if x["bone"] in ("neck", "chest"):
            x["paint"] = SHADE
    if ref:
        # Faceted light on a plain coat: only clearly greyer fur is the cream, only really dark fur the mane.
        ref.rules.update(light_lum=9.0, light_warm=0.13, warm=9.0, shade=0.62, dark=0.3)
        fit(legs, ref, s)
    eye = measure_eye(b, ref, s, {"px": (129, 313), "a": 7 * k, "b": 5 * k, "tilt": 0.0, "ring": 10 * k, "lat": None},
                      (105, 332), (158, 296))
    limbs = scan_legs(b, legs, stations, ref, s, hand=("foot", "lower"))

    def leg_fur(c, n):
        if c.z < 0.065:
            return pal["hoof"]
        return pal["leg"] if c.z < 0.5 else pal["body"]

    b.skin(stations, fur, n=12, cap=0.25, paint=(SIDE | TOP | FRONT | BACK) if ref else 0, profiles=profiles)
    b.loft([(P(520, 428), 12 * k, 8 * k, 8 * k), (P(532, 452), 15 * k, 10 * k, 10 * k), (P(533, 476), 9 * k, 6 * k, 6 * k),
            (P(531, 488), 3 * k, 2 * k, 2 * k)], lambda c, n: pal["body2"] if n.y > 0.2 or n.z > 0.3 else pal["cream"], "tail", n=6)
    nose = stations[-1]
    b.dome((nose["T"] + nose["B"]) / 2 + Vector((0, -3 * k, 2 * k)), Vector((0, -1, 0.2)), 8 * k, 5 * k, pal["black"], "head", n=6)

    # Antler: main beam and three tines, sheet pixels of the side view + how far out the front view shows them.
    beam = [[152, 286, 17, 14], [157, 258, 36, 13], [180, 238, 78, 12], [206, 220, 108, 11], [236, 188, 124, 10],
            [243, 150, 114, 8.5], [241, 112, 98, 2.5]]
    tines = [[[156, 260, 34, 9], [132, 252, 38, 8.5], [117, 241, 41, 7], [109, 217, 43, 2.5]],
             [[204, 224, 106, 9], [187, 205, 116, 7.5], [177, 180, 122, 2.5]],
             [[238, 186, 124, 9], [263, 163, 122, 7.5], [276, 142, 116, 6], [280, 126, 112, 2.5]],
             [[242, 158, 116, 8.5], [238, 138, 88, 7], [234, 116, 66, 2.5]],
             [[236, 190, 122, 8], [232, 162, 98, 7], [227, 134, 84, 2.5]]]

    def tube(points, color):
        return [(P(x[0], x[1], x[2]), x[3] * k, x[3] * k, x[3] * k) for x in points], color

    ear_base, ear_tip = P(178, 299), P(194, 270, 86)
    ear_in = surface(stations, profiles, ear_base + Vector((0, 0, -8 * k)))[0]
    for mirror in (False, True):
        side = "r" if mirror else "l"
        place_eye(b, s, eye, stations, profiles, (pal["cream"], pal["eye"], pal["white"]), mirror, glint=2.2)
        b.ear(ear_base + Vector((min(26 * k, 0.8 * ear_in) if ear_in else 26 * k, 0, 0)), ear_tip, Vector((0.15, -1, 0.25)), 23 * k, 9 * k,
              {"back": pal["body"], "rim": pal["rim"], "inside": pal["ear_in"], "tip": pal["rim"]}, "ear_" + side, mirror=mirror)
        for points in [beam] + tines:
            path, color = tube(points, lambda c, n: pal["antler"])
            b.loft(path, lambda c, n: pal["tine"] if c.z > 1.72 or n.z > 0.6 else pal["antler"], "head", n=5, mirror=mirror, cap=0.5)
        for name, view in (("front", FRONT), ("hind", BACK)):
            b.skin(limbs[name], leg_fur, n=8, cap=0.3, paint=(SIDE | view) if ref else 0, mirror=mirror, suffix="_" + side)
    b.zones = {"main": [pal["body"], pal["body"], pal["body2"]], "light": pal["cream"], "warm": pal["lit"],
               "shade": pal["mane"], "dark": pal["black"]}
    return b


def quadruped(spec, ref=None):
    """An animal from a table (boar, wolf, bear, wisent): the steps hare and deer do by hand, in one place.
    spec: sheet (x0, ground, metres per px), pal, paint (False: colours only from the fur rules, for coats whose
    sheet shows painted light rather than zones), trunk and legs (rows as in hare), spacing / tolerance per bone,
    profiles {bone: f(v)}, rules (animal_ref.Ref.rules), fur(b, pal) -> base colour function, leg_fur likewise,
    shade (bones whose dark fur is a zone, not shadow), hand (leg segments with hand colours), eye {guess, box,
    colors, glint, front: (sideways, height) px in the front view for eyes that look forward}, nose {r, color, at, normal}, tail {rows, color}, ear {base, tip, side, front, facing, width,
    depth, colors}, extras(b, ctx, mirror) for tusks and horns, zones."""
    b = Builder(spec.get("seed", 1))
    s = Sheet(*spec["sheet"])
    if ref:
        s.ground = ref.views["side"].y1 * 2000.0 / ref.img.shape[1]
        ref.rules.update(spec.get("rules", {}))
    P, k, pal = s.p, s.k, spec["pal"]
    b.notes = []
    profiles = spec.get("profiles", {})
    stations, report = fit_trunk(spec["trunk"], ref, s, spec["spacing"], spec["tolerance"])
    b.notes.append(report)
    b.added_rings = len(stations) - len(spec["trunk"])
    for x in stations:
        if x["bone"] in spec.get("shade", ()):
            x["paint"] = SHADE
        if x["bone"] in spec.get("hand_bones", ()):  # a face is drawn by rules: the sheet's zones come out ragged
            x["paint"] = False
    legs = spec["legs"]
    if ref:
        fit(legs, ref, s)
    e = spec["eye"]
    eye = measure_eye(b, ref, s, dict(e["guess"], a=e["guess"]["a"] * k, b=e["guess"]["b"] * k, ring=e["guess"]["ring"] * k, tilt=0.0, lat=None),
                      e["box"][0], e["box"][1])
    limbs = scan_legs(b, legs, stations, ref, s, hand=spec.get("hand", ("foot",)))
    zoned = bool(ref) and spec.get("paint", True)
    b.skin(stations, spec["fur"](b, pal), n=12, cap=0.25, paint=(SIDE | TOP | FRONT | BACK) if zoned else 0, profiles=profiles)
    # Tail: scanned along its own path like a limb.
    t = spec.get("tail")
    if t:
        tail, _ = fit_trunk([r[:6] + ["tail"] for r in t["rows"]], ref, s, {"tail": 14}, {"tail": 2.0})
        b.skin(tail, t["color"](b, pal), n=t.get("n", 6), cap=0.4)
    n = spec.get("nose")
    if n:
        tip = stations[-1]
        b.dome((tip["T"] + tip["B"]) / 2 + Vector((0, n["at"][0] * k, n["at"][1] * k)), Vector(n.get("normal", (0, -1, 0.2))), n["r"] * k,
               n.get("h", 0.55 * n["r"]) * k, pal[n["color"]], "head", n=6, squash=n.get("squash", 1.0))
    # Ear: the tip is the highest point of its box in the side view (px, py) and in the front view (sideways).
    ear = spec.get("ear")
    if ear:
        tip = list(ear["tip"])
        if ref and ear.get("front"):
            # The front view gives height and sideways offset (the ear stands clear of a mane there); the side view,
            # where the ear is clear of everything else (a box given), gives how far forward.
            (l0, fy0), (l1, fy1) = ear["front"]
            front = animal_ref.top_point(ref, "front", Vector((l0 * k, 0, (s.ground - fy0) * k)), Vector((l1 * k, 0, (s.ground - fy1) * k)))
            side = True
            if ear.get("side"):
                (sx0, sy0), (sx1, sy1) = ear["side"]
                side = animal_ref.top_point(ref, "side", P(sx0, sy0), P(sx1, sy1))
                if side:
                    tip[0], tip[1] = s.x0 + side[1] / k, s.ground - side[2] / k
            if front:
                tip[1], tip[2] = s.ground - front[2] / k, front[0] / k
            b.notes.append("ear tip: px %.0f, py %.0f, %.0f px from the middle (%s)" % (
                tip[0], tip[1], tip[2], "measured" if side and front else "partly hand guess"))
        base = P(ear["base"][0], ear["base"][1])
        inside = surface(stations, profiles, base + Vector((0, 0, -6 * k)))[0]
        base_lat = min(ear["base"][2] * k, 0.85 * inside) if inside else ear["base"][2] * k
    ctx = {"P": P, "k": k, "pal": pal, "sheet": s, "stations": stations, "profiles": profiles, "ref": ref}
    c = spec.get("crest")
    if c:
        b.notes.append(crest(b, ctx, c["under"], c["width"], [pal[x] for x in c["colors"]], c.get("step", 12)))
        for offset in c.get("beside", ()):  # lower blades left and right of the middle one
            for sign in (1, -1):
                crest(b, ctx, c["under"], c["width"] * 0.8, [pal[x] for x in c["colors"]][::-1], c.get("step", 12),
                      offset=sign * offset, scale=0.7, lean=0.45)
    for mirror in (False, True):
        side_name = "r" if mirror else "l"
        if isinstance(e.get("brow"), str):
            e = dict(e, brow=pal[e["brow"]])
        if not (e.get("front") and front_eye(b, s, e, tuple(pal[c] for c in e["colors"]), mirror, e.get("glint", 2.5))):
            place_eye(b, s, eye, stations, profiles, tuple(pal[c] for c in e["colors"]), mirror, glint=e.get("glint", 2.5))
        if ear:
            b.ear(base + Vector((base_lat, 0, 0)), P(*tip), Vector(ear["facing"]), ear["width"] * k, ear["depth"] * k,
                  {key: pal[c] for key, c in ear["colors"].items()}, "ear_" + side_name, mirror=mirror, shape=ear.get("shape"))
        if spec.get("extras"):
            spec["extras"](b, ctx, mirror)
        for name, view in (("front", FRONT), ("hind", BACK)):
            b.skin(limbs[name], spec["leg_fur"](b, pal), n=8, cap=0.3, paint=(SIDE | view) if zoned else 0, mirror=mirror, suffix="_" + side_name)
    b.zones = {role: ([pal[c] for c in v] if isinstance(v, list) else (pal[v] if v else None)) for role, v in spec["zones"].items()}
    return b


def front_eye(b, sheet, eye, colors, mirror, glint):
    """An eye that looks forward (wolf, bear). The side view gives how far along the head it is and how high,
    eye["front"] how far from the middle (sheet pixels, read in the front view); that point lies inside the
    skin, so the eye is put where its line of sight (eye["look"]) leaves the skin. The skin is hit once, before
    any eye exists, and the result reused for the mirrored eye."""
    from mathutils.bvhtree import BVHTree
    k = sheet.k
    out = Vector(eye.get("look", (0.55, -0.8, 0.2))).normalized()
    if not hasattr(b, "eye_seat"):
        target = sheet.p(eye["guess"]["px"][0], eye["guess"]["px"][1], eye["front"])
        b.eye_seat = BVHTree.FromBMesh(b.bm).ray_cast(target + out, -out)[0]
    hit = b.eye_seat
    if hit is None:
        return False
    a, bb = eye["guess"]["a"] * k, eye["guess"]["b"] * k
    tilt = math.radians(eye.get("tilt", 0.0))
    seat = hit - out * 0.004
    b.dome(seat, out, eye["guess"]["ring"] * k, 0.005, colors[0], "head", n=8, mirror=mirror, squash=max(0.7, bb / a), roll=tilt)
    b.dome(seat + out * 0.003, out, a, 0.007, colors[1], "head", n=8, mirror=mirror, squash=bb / a, roll=tilt)
    b.dome(seat + out * 0.008 + Vector((-0.25 * a, 0, 0.3 * bb)), out, glint * k, glint * k * 0.6, colors[2], "head", n=4, mirror=mirror)
    if eye.get("brow") is not None:  # a pale patch above the eye, the same on both sides
        size = eye["guess"]["ring"] * k
        b.dome(seat + Vector((0.2 * size, 0, 1.45 * size)) - out * 0.002, (out + Vector((0, 0, 0.5))).normalized(), 0.95 * size, 0.006,
               eye["brow"], "head", n=6, mirror=mirror, squash=0.6, roll=tilt)
    return True


def tuft(b, base, direction, length, width, color, bone="neck", mirror=False):
    """A lock of fur: a broad three-sided wedge from a point on the skin (shaggy ruffs, beards). It is drawn
    wider than asked: thin ones read as thorns."""
    width *= 1.7
    d = direction.normalized()
    side = d.cross(Vector((0, 0, 1)))
    side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
    up = side.cross(d)
    pts = [base - d * (0.25 * length) + side * width, base - d * (0.25 * length) - side * (0.5 * width) + up * (0.87 * width),
           base - d * (0.25 * length) - side * (0.5 * width) - up * (0.87 * width), base + d * length]
    if mirror:
        pts = [Vector((-q.x, q.y, q.z)) for q in pts]
    v = [b.bm.verts.new(q) for q in pts]
    faces = [b.bm.faces.new(t) for t in ((v[0], v[1], v[3]), (v[1], v[2], v[3]), (v[2], v[0], v[3]), (v[0], v[2], v[1]))]
    b._tag(faces, color, bone)


def tufts(b, ctx, rows, color, mirror, bone="neck"):
    """Locks of fur on the trunk's side: rows of [px, py, length, width, (dx, dy, dz)] in sheet pixels; each
    starts on the skin at that point of the side view."""
    P, k = ctx["P"], ctx["k"]
    for px, py, length, width, d in rows:
        at = P(px, py)
        lat = surface(ctx["stations"], ctx["profiles"], at)[0]
        tuft(b, at + Vector((max(0.0, lat - 0.25 * width * k), 0, 0)), Vector(d), length * k, width * k, color, bone, mirror)


def crest(b, ctx, under, width, colors, step=12, offset=0.0, scale=1.0, lean=0.0):
    """A mane standing along the back: a thin blade from a hand line under it ([px, py, height] points, sheet
    pixels) up to the side silhouette, read every `step` px, so its jagged edge is the sheet's. Without a
    sheet the hand heights are used. The trunk rows under it keep a hand top (no `t` flag).
    offset / scale / lean: a second, lower blade beside the first (px sideways, height factor, tip pushed
    outwards by that share of the height) makes the mane bushy from above."""
    P, k, ref = ctx["P"], ctx["k"], ctx["ref"]
    pts = []
    for (x0, y0, h0), (x1, y1, h1) in zip(under, under[1:]):
        count = max(1, int(round(abs(x1 - x0) / step)))
        for i in range(count):
            t = i / count
            pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, h0 + (h1 - h0) * t))
    pts.append(tuple(under[-1]))
    read = 0
    rows = []
    for i, (px, py, h) in enumerate(pts):
        got = ref.first_exit("side", P(px, py + 3), Vector((0, 0, 1)), limit=3 * max(h, 10) * k) if ref else None
        if got:
            read += 1
            h = got / k - 3
        elif i % 2:
            h *= 0.6  # no sheet: a plain zigzag
        if i in (0, len(pts) - 1):
            h = min(h, 2.0)
        h *= scale
        base = P(px + (step / 2 if offset else 0), py + 4 + abs(offset) * 0.35, offset)
        rows.append((base + Vector((width * k, 0, 0)), base + Vector((-width * k, 0, 0)),
                     P(px + (step / 2 if offset else 0), py - h, offset + lean * h * (1 if offset >= 0 else -1))))
    vr = [[b.bm.verts.new(p) for p in r] for r in rows]
    faces = [[] for _ in colors]
    for i in range(len(vr) - 1):
        for a, c in ((0, 2), (2, 1), (1, 0)):  # left side, right side, underside: a closed shell
            faces[i % len(colors)] += [b.bm.faces.new((vr[i][a], vr[i][c], vr[i + 1][c])), b.bm.faces.new((vr[i][a], vr[i + 1][c], vr[i + 1][a]))]
    faces[0] += [b.bm.faces.new(vr[0]), b.bm.faces.new(vr[-1])]
    for group, color in zip(faces, colors):
        b._tag(group, color, "spine")
    return "crest: %d of %d heights read from the sheet" % (read, len(pts))


def horn(b, ctx, points, color, mirror, n=5, bone="head"):
    """A tusk, horn, antler branch or claw: a tube through [px, py, sideways, radius] points (sheet pixels).
    bone: what it rides on; a leg part ("front_lower") gets its side from `mirror`."""
    P, k = ctx["P"], ctx["k"]
    if bone != "head":
        bone += "_r" if mirror else "_l"
    b.loft([(P(x[0], x[1], x[2]), x[3] * k, x[3] * k, x[3] * k) for x in points], color, bone, n=n, mirror=mirror, cap=0.5, joint=bone == "head")


def barrel(v):
    """Body seen from the front: widest low on the ribs, narrower along the back."""
    return (1 - abs(v) ** 2.2) ** 0.5 * (1.0 - 0.14 * v) / 1.02


BOAR = {
    "body": rgb("6f5544"), "body2": rgb("654c3d"), "light": rgb("9c8c7c"), "dark": rgb("3f302a"), "mane": rgb("47352d"),
    "leg": rgb("3f302a"), "hoof": rgb("2c2522"), "snout": rgb("b98a86"), "tusk": rgb("e6dcc0"), "eye": rgb("1a1210"),
    "white": rgb("f1ede6"), "ear_in": rgb("4a3832"), "black": rgb("2a2320"),
}


def boar_spec():
    def fur(b, pal):
        def color(c, n):
            if n.z > 0.75 and abs(c.x) < 0.06 and c.y < 0.35:
                return pal["mane"]
            if n.z < -0.6:
                return pal["dark"]
            px, py = 330 + c.y / 0.0029, 617 - c.z / 0.0029
            if 190 < px < 255 and 425 < py < 490 and abs(n.x) > 0.35:  # the pale beard on the cheek
                return pal["light"]
            return pal["body"] if b.rng.random() < 0.6 else pal["body2"]
        return color

    def leg_fur(b, pal):
        return lambda c, n: pal["hoof"] if c.z < 0.045 else pal["leg"]

    def extras(b, ctx, mirror):
        pal = ctx["pal"]
        horn(b, ctx, [[128, 460, 34, 8.5], [130, 446, 46, 8], [126, 428, 54, 6], [120, 412, 56, 3.5], [116, 402, 54, 1.2]], pal["tusk"], mirror)

    return dict(
        seed=3, sheet=(330, 617, 0.0029), pal=BOAR, fur=fur, leg_fur=leg_fur, extras=extras,
        trunk=[
            [552, 425, 32, 30, 45, "", "spine"], [525, 430, 70, 78, 70, "t", "spine"], [480, 415, 78, 85, 85, "tw", "spine"],
            [440, 412, 80, 87, 88, "tbw", "spine"], [400, 412, 84, 102, 95, "bw", "spine"], [350, 400, 86, 98, 105, "bw", "spine"],
            [300, 395, 88, 95, 110, "w", "chest"], [255, 400, 80, 94, 95, "b", "chest"],
            [215, 405, 68, 85, 80, "b", "neck"],
            [180, 412, 58, 75, 72, "b", "head"], [150, 425, 48, 50, 60, "tbw", "head"], [120, 442, 36, 32, 45, "tbw", "head"],
            [90, 458, 26, 20, 28, "tb", "head"], [68, 468, 20, 14, 18, "tb", "head"]],
        legs=[
            dict(name="front_upper", n=6, recentre=True, wview="front", rows=[
                [300, 480, 43, 26, 34, 34, ""], [298, 530, 43, 22, 23, 23, "tb"]]),
            dict(name="front_lower", n=6, recentre=True, wview="front", rows=[
                [297, 565, 42, 16, 16, 16, "tbi"], [292, 590, 43, 17, 17, 17, "tbi"]]),
            dict(name="front_foot", n=6, wview="front", rows=[[288, 609, 43, 19, 24, 16, "t"]]),
            dict(name="hind_upper", n=8, wview="back", rows=[
                [505, 440, 44, 30, 50, 45, ""], [500, 495, 46, 30, 45, 40, "o"], [512, 530, 45, 22, 26, 26, "tbo"]]),
            dict(name="hind_lower", n=6, recentre=True, wview="back", rows=[
                [518, 565, 44, 16, 17, 17, "tbo"], [513, 590, 44, 17, 17, 17, "tbo"]]),
            dict(name="hind_foot", n=6, wview="back", rows=[[507, 609, 44, 19, 24, 16, "t"]]),
        ],
        spacing={"spine": 24, "chest": 18, "neck": 14, "head": 9}, tolerance={"spine": 3.5, "chest": 3.0, "neck": 2.5, "head": 1.5},
        profiles={"spine": barrel, "chest": barrel,
                  "head": muzzle},
        shade=("spine", "chest", "neck", "head"), hand=("foot", "lower"),
        eye=dict(guess={"px": (168, 395), "a": 6, "b": 4.5, "ring": 8}, box=((140, 412), (195, 378)), colors=("dark", "eye", "white"), glint=1.8),
        nose=dict(r=15, h=4, color="snout", at=(-3, 0), normal=(0, -1, 0.1), squash=0.85),
        tail=dict(rows=[[553, 422, 6, 7, 7, ""], [567, 462, 5, 6, 6, "tb"], [577, 500, 7, 8, 8, "tb"], [586, 538, 3, 3, 3, ""]],
                  color=lambda b, pal: (lambda c, n: pal["dark"] if c.z < 0.4 else pal["body2"])),
        crest=dict(under=[[165, 350, 8], [200, 325, 25], [260, 305, 35], [320, 300, 30], [380, 306, 18], [425, 316, 4]],
                   width=24, colors=("mane", "dark"), beside=(15,)),
        rules={"light_warm": 9.0, "warm": 9.0, "light_lum": 9.0, "shade": 0.72, "dark": 0.3},
        ear=dict(base=(222, 362, 50), tip=(205, 303, 78), front=((50, 280), (105, 360)),
                 facing=(0.55, -0.8, 0.2), width=30, depth=13, colors={"back": "body2", "rim": "dark", "inside": "ear_in", "tip": "body2"}),
        zones={"main": ["body", "body", "body2"], "light": "light", "warm": "body", "shade": "mane", "dark": "black"},
    )


def boar(seed=3, ref=None):
    return quadruped(boar_spec(), ref)


WOLF = {
    "body": rgb("7f7c76"), "body2": rgb("75726d"), "light": rgb("d3c9b6"), "tan": rgb("9a8f80"), "dark": rgb("4b4a4b"),
    "leg": rgb("c9bfac"), "paw": rgb("d6ccba"), "black": rgb("26221f"), "amber": rgb("b9782c"), "white": rgb("f1ede6"),
    "ear_in": rgb("cdbfa9"), "eye": rgb("1a1210"),
}


def muzzle(v):
    """Head seen from the front: flat forehead, narrower jaw."""
    return (1 - abs(v) ** 3) ** 0.5 * (1.0 - 0.1 * max(0.0, v) - 0.2 * max(0.0, -v))


def wolf_spec():
    def fur(b, pal):
        def color(c, n):
            if n.z > 0.6 and c.y > -0.36:  # the dark back starts behind the ears; the muzzle's top stays grey
                return pal["dark"]
            px, py = on_sheet((340, 653, 0.0024), c)
            if px < 185:  # the face: cream cheeks and muzzle sides under the eye line, tan bridge of the nose
                if px < 122 and n.z > 0.5:
                    return pal["tan"]
                if py > 316 and n.z < 0.5:
                    return pal["light"]
                return pal["body"] if b.rng.random() < 0.6 else pal["body2"]
            if n.z < -0.5 or (n.y < -0.5 and 0.35 < c.z < 0.72 and c.y > -0.5):  # belly and bib
                return pal["light"]
            return pal["body"] if b.rng.random() < 0.6 else pal["body2"]
        return color

    def leg_fur(b, pal):
        return lambda c, n: pal["paw"] if c.z < 0.06 else (pal["leg"] if c.z < 0.38 else pal["tan"])

    def tail_fur(b, pal):
        return lambda c, n: pal["black"] if c.z < 0.3 else (pal["dark"] if n.y > 0.0 or n.z > 0.3 else pal["tan"])

    def extras(b, ctx, mirror):
        pal = ctx["pal"]
        # The ruff: pale locks under the cheek, grey ones down the neck and along its top.
        # Short broad locks lying along the coat (they point back and down, barely outwards), not thorns.
        tufts(b, ctx, [[152, 340, 15, 10, (0.3, 0.6, -0.6)], [160, 362, 16, 11, (0.3, 0.5, -0.75)], [168, 386, 16, 11, (0.25, 0.45, -0.85)]],
              pal["light"], mirror, "head")
        tufts(b, ctx, [[192, 404, 17, 12, (0.2, 0.4, -0.9)], [208, 434, 17, 12, (0.15, 0.3, -0.95)], [228, 458, 16, 11, (0.1, 0.2, -1.0)]],
              pal["tan"], mirror)
        tufts(b, ctx, [[215, 310, 16, 11, (0.25, 0.9, 0.05)], [250, 326, 16, 11, (0.25, 0.9, 0.0)], [285, 342, 15, 10, (0.25, 0.9, -0.05)],
                       [205, 348, 16, 11, (0.3, 0.8, -0.4)], [240, 375, 16, 11, (0.3, 0.8, -0.45)]], pal["body2"], mirror)

    return dict(
        seed=4, sheet=(340, 653, 0.0024), pal=WOLF, fur=fur, leg_fur=leg_fur, extras=extras,
        trunk=[
            [548, 395, 20, 18, 25, "", "spine"], [520, 400, 60, 45, 55, "t", "spine"], [480, 400, 70, 68, 70, "tw", "spine"],
            [440, 397, 70, 66, 64, "tbw", "spine"], [400, 398, 64, 66, 68, "tbw", "spine"], [360, 405, 66, 72, 76, "tbw", "spine"],
            [320, 408, 70, 80, 80, "tbw", "spine"], [285, 405, 74, 88, 85, "tw", "chest"], [250, 395, 74, 95, 92, "tb", "chest"],
            [205, 355, 66, 75, 90, "tbf", "neck"], [170, 325, 66, 67, 70, "bh", "neck"],
            [140, 315, 58, 53, 48, "bh", "head"], [115, 322, 32, 26, 36, "tbw", "head"], [90, 332, 22, 18, 24, "tbw", "head"],
            [70, 338, 17, 13, 15, "tb", "head"], [60, 340, 10, 8, 8, "", "head"]],
        legs=[
            dict(name="front_upper", n=6, recentre=True, wview="front", rows=[
                [268, 470, 40, 24, 30, 30, ""], [264, 520, 40, 18, 19, 19, "tb"]]),
            dict(name="front_lower", n=6, recentre=True, wview="front", rows=[
                [262, 565, 40, 16, 16, 16, "tbi"], [260, 605, 41, 15, 15, 15, "tbi"]]),
            dict(name="front_foot", n=6, wview="front", rows=[[240, 641, 45, 20, 38, 16, "t"]]),
            dict(name="hind_upper", n=8, wview="back", rows=[
                [478, 440, 40, 24, 48, 42, ""], [482, 495, 42, 21, 40, 36, "o"], [505, 535, 43, 17, 24, 24, "tbo"]]),
            dict(name="hind_lower", n=6, recentre=True, wview="back", rows=[
                [522, 568, 42, 15, 16, 16, "tbo"], [522, 605, 42, 14, 15, 15, "tbo"]]),
            dict(name="hind_foot", n=6, wview="back", rows=[[500, 641, 45, 20, 38, 16, "t"]]),
        ],
        spacing={"spine": 24, "chest": 18, "neck": 14, "head": 9}, tolerance={"spine": 3.5, "chest": 3.0, "neck": 2.5, "head": 1.5},
        profiles={"spine": barrel, "chest": barrel, "head": muzzle},
        shade=("spine", "chest", "neck"), hand=("foot", "lower", "upper"), hand_bones=("head",),
        rules={"light_warm": 9.0, "light_lum": 1.22, "warm": 9.0, "shade": 0.74, "dark": 0.3},
        eye=dict(guess={"px": (131, 308), "a": 8, "b": 5, "ring": 10.5}, box=((115, 318), (150, 296)), colors=("black", "amber", "white"),
                 glint=1.5, front=23, tilt=-14, brow="light"),
        nose=dict(r=9, h=5, color="black", at=(-2, 2), normal=(0, -1, 0.25)),
        tail=dict(rows=[[545, 390, 14, 14, 14, ""], [565, 440, 20, 22, 22, "tb"], [585, 490, 24, 26, 26, "tb"], [605, 530, 22, 24, 24, "tb"],
                        [628, 560, 6, 6, 6, ""]], color=tail_fur),
        ear=dict(base=(176, 280, 40), tip=(157, 234, 46), side=((135, 225), (200, 268)), front=((20, 225), (70, 290)),
                 facing=(0.55, -0.8, 0.15), width=23, depth=12, shape=[(0.0, 1.0), (0.25, 0.95), (0.5, 0.72), (0.78, 0.4), (1.0, 0.07)], colors={"back": "body2", "rim": "dark", "inside": "ear_in", "tip": "dark"}),
        # The grey coat and its dark back come from the fur rules (an even stripe); the sheet adds cream and tan.
        zones={"main": None, "light": "light", "warm": "tan", "shade": None, "dark": "black"},
    )


def wolf(seed=4, ref=None):
    return quadruped(wolf_spec(), ref)


BEAR = {
    "body": rgb("875a38"), "body2": rgb("7a5032"), "top": rgb("946740"), "light": rgb("c39a6c"), "dark": rgb("4c3226"),
    "leg": rgb("553828"), "claw": rgb("ddd0b4"), "black": rgb("2a2320"), "eye": rgb("1a1210"), "white": rgb("f1ede6"),
    "ear_in": rgb("5a3c2c"), "body3": rgb("6e482d"),
}
BEAR = muted(BEAR, 0.3)
BEAR_SHEET = (290, 587, 0.0044)


def on_sheet(sheet, c):
    """A world point -> side-view sheet pixels (px, py): lets a colour rule speak in the sheet's coordinates."""
    return sheet[0] + c.y / sheet[2], sheet[1] - c.z / sheet[2]


def bear_spec():
    def fur(b, pal):
        def color(c, n):
            px, py = on_sheet(BEAR_SHEET, c)
            if px < 98 and py > 362:
                return pal["light"]  # muzzle
            if n.z > 0.55:
                return pal["top"]
            if n.z < -0.5:
                return pal["body3"]
            return b.rng.choice((pal["body"], pal["body"], pal["body"], pal["body2"], pal["body2"], pal["body3"]))
        return color

    def leg_fur(b, pal):
        # Upper legs wear the body's colours, so they read as part of it and not as blocks hung under it.
        return lambda c, n: pal["dark"] if c.z < 0.12 else (pal["leg"] if c.z < 0.36 else (pal["body"] if b.rng.random() < 0.6 else pal["body2"]))

    def extras(b, ctx, mirror):
        pal = ctx["pal"]
        for foot, bone in ((214, "front_lower"), (414, "hind_lower")):  # front and hind paw: where the toes end
            for lat in (42, 58, 74):
                horn(b, ctx, [[foot + 8, 572, lat, 5.5], [foot - 6, 577, lat, 4], [foot - 17, 585, lat, 0.8]], pal["claw"], mirror, n=4, bone=bone)

    return dict(
        seed=5, sheet=BEAR_SHEET, pal=BEAR, paint=False, fur=fur, leg_fur=leg_fur, extras=extras,
        trunk=[
            [522, 395, 30, 30, 40, "", "spine"], [495, 395, 80, 70, 75, "t", "spine"], [455, 405, 100, 90, 90, "tw", "spine"],
            [410, 405, 106, 100, 95, "tbw", "spine"], [375, 408, 96, 95, 94, "tbw", "spine"], [340, 408, 94, 93, 92, "tbw", "spine"],
            [305, 405, 92, 95, 90, "tbw", "spine"], [270, 398, 104, 105, 95, "tw", "chest"], [235, 390, 104, 95, 90, "tb", "chest"],
            [200, 385, 95, 75, 80, "tb", "neck"], [165, 385, 80, 55, 58, "b", "neck"],
            [135, 385, 66, 50, 50, "b", "head"], [105, 390, 46, 38, 40, "tbw", "head"], [80, 395, 32, 28, 30, "tbw", "head"],
            [62, 398, 24, 18, 20, "tb", "head"], [54, 398, 14, 10, 10, "", "head"]],
        legs=[
            dict(name="front_upper", n=8, recentre=True, wview="front", rows=[
                [276, 405, 50, 36, 52, 52, ""], [272, 470, 58, 44, 48, 48, ""], [266, 510, 60, 36, 36, 36, "tb"]]),
            dict(name="front_lower", n=8, recentre=True, wview="front", rows=[
                [262, 535, 60, 33, 31, 31, "tbi"], [255, 556, 60, 33, 31, 31, "tbi"]]),
            dict(name="front_foot", n=8, wview="front", rows=[[232, 575, 58, 36, 40, 26, "t"]]),
            dict(name="hind_upper", n=8, wview="back", rows=[
                [448, 385, 52, 36, 60, 55, ""], [450, 440, 60, 44, 60, 55, ""], [452, 490, 62, 40, 45, 45, "o"], [458, 525, 62, 34, 34, 34, "tbo"]]),
            dict(name="hind_lower", n=8, recentre=True, wview="back", rows=[[456, 550, 62, 33, 33, 33, "tbo"]]),
            dict(name="hind_foot", n=8, wview="back", rows=[[432, 575, 60, 36, 40, 26, "t"]]),
        ],
        spacing={"spine": 26, "chest": 20, "neck": 16, "head": 10}, tolerance={"spine": 3.5, "chest": 3.0, "neck": 2.5, "head": 1.5},
        profiles={"spine": barrel, "chest": barrel, "head": muzzle},
        shade=(), hand=("foot", "lower", "upper"),
        rules={"light_warm": 9.0, "light_lum": 9.0, "warm": 9.0, "shade": 0.7, "dark": 0.3},
        eye=dict(guess={"px": (100, 375), "a": 5.5, "b": 5, "ring": 8.5}, box=((85, 386), (118, 360)), colors=("dark", "eye", "white"),
                 glint=1.5, front=20, look=(0.22, -0.95, 0.2)),
        nose=dict(r=12, h=6, color="black", at=(-2, 3), normal=(0, -1, 0.25)),
        tail=dict(rows=[[518, 385, 10, 10, 10, ""], [528, 400, 8, 9, 9, ""], [533, 415, 3, 3, 3, ""]],
                  color=lambda b, pal: (lambda c, n: pal["body2"])),
        ear=dict(base=(162, 354, 50), tip=(150, 322, 53), front=((35, 312), (75, 350)),
                 facing=(0.35, -0.9, 0.15), width=33, depth=15, colors={"back": "body2", "rim": "dark", "inside": "ear_in", "tip": "body2"}),
        zones={"main": ["body", "body", "body2"], "light": "light", "warm": "top", "shade": "dark", "dark": "black"},
    )


def bear(seed=5, ref=None):
    return quadruped(bear_spec(), ref)


WISENT = {
    "body": rgb("86583a"), "body2": rgb("7a4f33"), "top": rgb("8f6440"), "top2": rgb("a67748"), "mane": rgb("634230"), "dark": rgb("4a3024"), "face": rgb("402a20"),
    "leg": rgb("4a3024"), "hoof": rgb("3a3432"), "horn": rgb("8d867b"), "horn_tip": rgb("cfc6b3"), "nose": rgb("6a5c56"),
    "black": rgb("2a2320"), "eye": rgb("1a1210"), "white": rgb("f1ede6"), "light": rgb("a3703f"),
}
WISENT = muted(WISENT, 0.3)
WISENT_SHEET = (350, 658, 0.0043)


def wisent_spec():
    def fur(b, pal):
        def color(c, n):
            px, py = on_sheet(WISENT_SHEET, c)
            if px < 215:  # face, then the head's shag, then the neck's: three steps instead of one hard edge
                return pal["face"] if px < 140 else (pal["dark"] if px < 180 else pal["mane"])
            if n.z < -0.4 or (px < 300 and py > 440):
                return pal["dark"]  # belly, brisket and beard
            if n.z > 0.45 and px < 420:
                return pal["top2"] if b.rng.random() < 0.3 else pal["top"]  # the hump catches the light, in flecks
            return pal["body"] if b.rng.random() < 0.6 else pal["body2"]
        return color

    def leg_fur(b, pal):
        return lambda c, n: pal["hoof"] if c.z < 0.07 else (pal["leg"] if c.z < 0.72 else (pal["body"] if b.rng.random() < 0.6 else pal["body2"]))

    def extras(b, ctx, mirror):
        pal = ctx["pal"]
        horn(b, ctx, [[150, 346, 55, 11.5], [150, 342, 80, 11], [147, 328, 96, 9], [143, 312, 98, 7.5]], pal["horn"], mirror, n=6)
        horn(b, ctx, [[143, 312, 98, 7.5], [138, 294, 93, 5], [132, 276, 84, 1.2]], pal["horn_tip"], mirror, n=6)
        P, k = ctx["P"], ctx["k"]
        if not mirror:  # beard and forelock sit on the middle line
            tuft(b, P(122, 476), Vector((0, 0.1, -1)), 44 * k, 16 * k, pal["face"], "head")
            tuft(b, P(140, 492), Vector((0, 0.3, -1)), 34 * k, 14 * k, pal["dark"], "head")
            tuft(b, P(104, 468), Vector((0, -0.1, -1)), 28 * k, 12 * k, pal["dark"], "head")
        for lat in (14, 26):  # the beard is a clump: locks beside the middle ones too
            tuft(b, P(124 + lat * 0.4, 474, lat), Vector((0.15, 0.15, -1)), (40 - lat * 0.5) * k, 13 * k, pal["face"] if lat < 20 else pal["dark"],
                 "head", mirror)
        if not mirror:
            tuft(b, P(132, 304), Vector((0, -0.6, 1)), 20 * k, 20 * k, pal["dark"], "head")
        tufts(b, ctx, [[205, 440, 28, 12, (0.5, 0.2, -0.8)], [222, 485, 26, 12, (0.3, 0.0, -1)], [252, 505, 28, 12, (0.2, 0.1, -1)],
                       [282, 520, 26, 11, (0.2, 0.0, -1)], [180, 455, 26, 11, (0.5, 0.0, -0.9)]], pal["dark"], mirror)

    return dict(
        seed=6, sheet=WISENT_SHEET, pal=WISENT, paint=False, fur=fur, leg_fur=leg_fur, extras=extras,
        trunk=[
            [600, 380, 25, 50, 55, "", "spine"], [575, 385, 78, 75, 90, "t", "spine"], [535, 390, 88, 90, 88, "tw", "spine"],
            [495, 392, 86, 96, 96, "tbw", "spine"], [455, 395, 90, 104, 104, "tbw", "spine"], [410, 392, 100, 112, 115, "tbw", "spine"],
            [365, 385, 100, 128, 120, "tbw", "spine"], [320, 385, 105, 145, 130, "tw", "chest"], [275, 390, 108, 145, 140, "tb", "chest"],
            [230, 395, 100, 130, 125, "tb", "neck"], [190, 400, 90, 112, 105, "tb", "neck"],
            [150, 395, 72, 95, 95, "b", "head"], [115, 410, 58, 85, 100, "b", "head"], [85, 430, 40, 42, 45, "tb", "head"],
            [66, 440, 28, 22, 24, "tb", "head"], [58, 442, 16, 12, 12, "", "head"]],
        legs=[
            dict(name="front_upper", n=8, recentre=True, wview="front", rows=[
                [310, 455, 40, 26, 40, 40, ""], [305, 520, 46, 24, 36, 36, ""], [302, 560, 45, 20, 24, 24, "tb"]]),
            dict(name="front_lower", n=6, recentre=True, wview="front", rows=[
                [297, 600, 43, 15, 16, 16, "tbi"], [290, 625, 44, 15, 17, 17, "tbi"]]),
            dict(name="front_foot", n=6, wview="front", rows=[[276, 646, 45, 19, 36, 16, "t"]]),
            dict(name="hind_upper", n=8, wview="back", rows=[
                [555, 385, 40, 28, 55, 45, ""], [560, 450, 46, 27, 55, 45, ""], [568, 500, 46, 23, 36, 34, "o"], [582, 540, 46, 19, 26, 24, "tbo"]]),
            dict(name="hind_lower", n=6, recentre=True, wview="back", rows=[
                [585, 580, 44, 15, 17, 17, "tbo"], [580, 615, 44, 15, 17, 17, "tbo"]]),
            dict(name="hind_foot", n=6, wview="back", rows=[[562, 646, 46, 19, 36, 16, "t"]]),
        ],
        spacing={"spine": 26, "chest": 20, "neck": 16, "head": 10}, tolerance={"spine": 3.5, "chest": 3.0, "neck": 2.5, "head": 1.5},
        profiles={"spine": barrel, "chest": barrel, "head": muzzle},
        shade=(), hand=("foot", "lower", "upper"),
        rules={"light_warm": 9.0, "light_lum": 9.0, "warm": 9.0, "shade": 0.62, "dark": 0.25},
        eye=dict(guess={"px": (126, 378), "a": 6, "b": 5, "ring": 9}, box=((108, 392), (146, 364)), colors=("black", "eye", "white"), glint=1.6),
        nose=dict(r=15, h=6, color="nose", at=(-2, 2), normal=(0, -1, 0.1)),
        tail=dict(rows=[[603, 335, 8, 8, 8, ""], [620, 400, 7, 8, 8, "tb"], [630, 450, 8, 9, 9, "tb"], [640, 495, 12, 14, 14, "tb"],
                        [648, 535, 4, 4, 4, ""]], color=lambda b, pal: (lambda c, n: pal["dark"])),
        ear=dict(base=(166, 366, 62), tip=(182, 360, 96), facing=(0.1, -0.9, -0.3), width=17, depth=8,
                 colors={"back": "dark", "rim": "face", "inside": "face", "tip": "dark"}),
        zones={"main": ["body", "body", "body2"], "light": "light", "warm": "top", "shade": "dark", "dark": "black"},
    )


def wisent(seed=6, ref=None):
    return quadruped(wisent_spec(), ref)


HORSE = {
    "body": rgb("9c5c37"), "body2": rgb("a8693f"), "top": rgb("b07448"), "shade": rgb("7a4428"), "mane": rgb("34302c"), "mane2": rgb("46413b"),
    "leg": rgb("3a332d"), "hoof": rgb("5c554e"), "nose": rgb("4f4540"), "white": rgb("f0ece6"), "eye": rgb("1a1210"), "black": rgb("231f1c"),
    "light": rgb("b8794b"), "ear_in": rgb("6e3f27"),
}
HORSE = muted(HORSE, 0.1)
HORSE_SHEET = (340, 696, 0.0044)


def _coat(body, body2, top, shade, mane, mane2, leg, nose, light, ear_in, hoof="5c554e"):
    pal = dict(HORSE)
    pal.update({k: rgb(v) for k, v in dict(body=body, body2=body2, top=top, shade=shade, mane=mane, mane2=mane2, leg=leg,
                                           nose=nose, light=light, ear_in=ear_in, hoof=hoof).items()})
    return muted(pal, 0.1)


# Coats by tier (ref_wierzchowiec_kon_c.jpg): the bay above is T1. The same mesh is built again in each palette.
HORSE_COATS = {
    "chestnut": _coat("a64d2a", "b25834", "bd643b", "7c341b", "9a4424", "ad532d", "8a3c20", "5e3426", "c97a4c", "6e2e1a"),
    "dun": _coat("c9a46c", "d2ae76", "dab882", "9e7b48", "2e2a26", "403a33", "2f2925", "4a4038", "e2c48e", "8e6a3c"),
    "black": _coat("2a2724", "33302c", "3d3935", "1e1c1a", "1c1a18", "2a2724", "232120", "2c2826", "4a453f", "3a3330"),
    "dapple": _coat("a9aaa7", "8c8d8a", "bdbebb", "727370", "3a3a3a", "4c4c4a", "5e5f5d", "4a4846", "c8c9c5", "6e6868"),
    "white": _coat("d6d4ce", "ccc9c2", "e0ded8", "aeaaa2", "cfccc5", "bab6ae", "c4c0b8", "776e6a", "e6e4de", "a89088", "6a645e"),
}


HORSE_CREST = [[150, 244, 4], [165, 250, 10], [200, 266, 18], [240, 289, 20], [280, 312, 16], [312, 330, 3]]


def _crest_line(px):
    """Height (sheet py) of the top of the horse's neck at px, from the crest's hand line."""
    pts = HORSE_CREST
    for (x0, y0, _), (x1, y1, _) in zip(pts, pts[1:]):
        if x0 <= px <= x1:
            return y0 + (y1 - y0) * (px - x0) / (x1 - x0)
    return pts[0][1] if px < pts[0][0] else pts[-1][1]


def horse_spec(pal=None):
    """The riding horse (D-373): the bay coat by default; tiers change the coat (HORSE_COATS) and the tack in the game."""
    def fur(b, pal):
        def color(c, n):
            px, py = on_sheet(HORSE_SHEET, c)
            if px < 84:
                return pal["nose"]  # dark muzzle
            if 100 < px < 118 and 250 < py < 278 and abs(c.x) < 0.03 and n.y < -0.3:
                return pal["white"]  # the star on the forehead
            if 150 < px < 318 and n.z > 0.2 and py < _crest_line(px) + 22:
                return pal["mane"] if b.rng.random() < 0.6 else pal["mane2"]  # the mane's roots cover the top of the neck
            if n.z < -0.45 and px > 250:
                return pal["shade"]  # belly
            if n.z > 0.5 and 330 < px < 560:
                return pal["top"] if b.rng.random() < 0.4 else pal["body2"]  # the back catches the light
            return pal["body"] if b.rng.random() < 0.6 else pal["body2"]
        return color

    def leg_fur(b, pal):
        return lambda c, n: pal["hoof"] if c.z < 0.085 else (pal["leg"] if c.z < 0.58 else (pal["body"] if b.rng.random() < 0.6 else pal["body2"]))

    def extras(b, ctx, mirror):
        pal, P, k = ctx["pal"], ctx["P"], ctx["k"]
        if mirror:
            return
        # The mane falls on the left side of the neck in big locks; the forelock hangs between the ears.
        tufts(b, ctx, [[180, 252, 58, 17, (0.6, 0.1, -0.8)], [198, 262, 70, 19, (0.6, 0.15, -0.8)], [218, 274, 76, 20, (0.6, 0.2, -0.8)],
                       [238, 287, 78, 20, (0.6, 0.25, -0.78)], [258, 300, 74, 19, (0.6, 0.3, -0.78)], [278, 313, 60, 17, (0.55, 0.35, -0.78)],
                       [298, 324, 40, 14, (0.5, 0.4, -0.8)]], pal["mane"], False)
        tufts(b, ctx, [[208, 266, 52, 14, (0.5, 0.2, -0.85)], [248, 292, 56, 14, (0.5, 0.25, -0.85)], [288, 318, 40, 12, (0.45, 0.35, -0.85)]],
              pal["mane2"], False)
        tuft(b, P(150, 232), Vector((0, -0.55, -1)), 36 * k, 14 * k, pal["mane"], "head")

    return dict(
        seed=7, sheet=HORSE_SHEET, pal=pal or HORSE, paint=False, fur=fur, leg_fur=leg_fur, extras=extras,
        trunk=[
            [566, 402, 40, 40, 40, "", "spine"], [545, 405, 62, 60, 62, "t", "spine"], [505, 412, 80, 78, 80, "tbw", "spine"],
            [465, 410, 82, 79, 79, "tbw", "spine"], [425, 412, 78, 75, 75, "tbw", "spine"], [385, 420, 80, 77, 80, "tbw", "spine"],
            [345, 423, 78, 80, 81, "tbw", "spine"], [305, 415, 76, 90, 90, "tbw", "chest"], [265, 405, 70, 95, 95, "b", "chest"],
            [235, 362, 42, 42, 40, "b", "neck"], [210, 310, 36, 36, 36, "b", "neck"], [185, 268, 34, 32, 36, "b", "neck"],
            [160, 262, 32, 30, 40, "tb", "head"], [130, 285, 30, 28, 36, "tb", "head"], [102, 308, 26, 24, 32, "tb", "head"],
            [82, 326, 22, 18, 26, "tb", "head"], [68, 338, 14, 12, 14, "", "head"]],
        legs=[
            dict(name="front_upper", n=8, recentre=True, wview="front", rows=[
                [270, 470, 40, 30, 38, 38, ""], [271, 520, 39, 22, 24, 24, ""], [272, 560, 38, 17, 17, 17, "tb"]]),
            dict(name="front_lower", n=6, recentre=True, wview="front", rows=[
                [274, 600, 37, 12, 13, 13, "tbi"], [275, 640, 37, 13, 14, 14, "tbi"]]),
            dict(name="front_foot", n=6, wview="front", rows=[[271, 664, 38, 16, 17, 15, "t"], [263, 692, 38, 22, 28, 18, "t"]]),
            dict(name="hind_upper", n=8, wview="back", rows=[
                [515, 425, 40, 40, 60, 50, ""], [508, 480, 42, 30, 40, 36, ""], [522, 525, 40, 20, 24, 24, "o"], [532, 560, 39, 16, 18, 18, "tbo"]]),
            dict(name="hind_lower", n=6, recentre=True, wview="back", rows=[
                [534, 600, 38, 12, 13, 13, "tbo"], [533, 640, 38, 13, 14, 14, "tbo"]]),
            dict(name="hind_foot", n=6, wview="back", rows=[[528, 664, 39, 16, 17, 15, "t"], [518, 692, 39, 22, 28, 18, "t"]]),
        ],
        spacing={"spine": 26, "chest": 20, "neck": 14, "head": 10}, tolerance={"spine": 3.5, "chest": 3.0, "neck": 2.5, "head": 1.5},
        profiles={"spine": barrel, "chest": barrel, "head": muzzle},
        shade=(), hand=("foot", "lower", "upper"),
        rules={"light_warm": 9.0, "light_lum": 9.0, "warm": 9.0, "shade": 0.62, "dark": 0.25},
        eye=dict(guess={"px": (125, 279), "a": 7, "b": 6, "ring": 9}, box=((110, 292), (142, 266)), colors=("black", "eye", "white"), glint=1.6),
        nose=dict(r=9, h=3, color="nose", at=(-2, 0), normal=(0, -1, 0.15)),
        tail=dict(rows=[[560, 354, 10, 10, 10, ""], [582, 382, 14, 16, 16, "tb"], [596, 425, 17, 20, 20, "tb"], [604, 475, 18, 21, 21, "tb"],
                        [608, 530, 16, 19, 19, "tb"], [614, 580, 11, 12, 12, "tb"], [622, 608, 3, 4, 4, ""]], color=lambda b, pal: (lambda c, n: pal["mane"] if b.rng.random() < 0.7 else pal["mane2"])),
        crest=dict(under=HORSE_CREST, width=26, colors=("mane", "mane2"), beside=(14,)),
        ear=dict(base=(152, 240, 22), tip=(137, 203, 30), facing=(0.2, -0.95, 0.1), width=14, depth=7,
                 colors={"back": "body2", "rim": "shade", "inside": "ear_in", "tip": "body2"}),
        zones={"main": ["body", "body", "body2"], "light": "light", "warm": "top", "shade": "shade", "dark": "black"},
    )


def horse(seed=7, ref=None):
    return quadruped(horse_spec(), ref)


OX = {
    "body": rgb("b46c42"), "body2": rgb("a6623e"), "top": rgb("c27e52"), "shade": rgb("7e4e36"), "light": rgb("c9a888"),
    "muzzle": rgb("cdb08f"), "nose": rgb("4e423d"), "leg": rgb("5a3f31"), "hock": rgb("b8987a"), "hoof": rgb("4a413c"),
    "horn": rgb("ddcfb4"), "horn_tip": rgb("5a504a"), "switch": rgb("3e2a20"), "ear_in": rgb("c98f6c"),
    "white": rgb("f0ece6"), "eye": rgb("1a1210"), "black": rgb("231f1c"),
}
OX = muted(OX, 0.1)
OX_SHEET = (310, 621, 0.0044)


def ox_spec(pal=None):
    """The pack ox (mount, D-378): red-brown by default; tiers change the coat (OX_COATS) and the tack in the game."""
    def fur(b, pal):
        def color(c, n):
            px, py = on_sheet(OX_SHEET, c)
            if px < 80:
                return pal["muzzle"]  # pale muzzle around the dark nose
            if n.z < -0.5 and px > 300:
                return pal["light"]  # cream belly
            if px > 215 and px < 300 and py > 455:
                return pal["light"] if py > 480 or b.rng.random() < 0.5 else pal["shade"]  # brisket and dewlap
            if 150 < px < 300 and py < 470 and b.rng.random() < min(1.0, (300 - px) / 70.0):
                return pal["shade"]  # the dark neck fading out over the shoulders
            if n.z > 0.55 and 290 < px < 540:
                return pal["top"] if b.rng.random() < 0.4 else pal["body"]  # the back catches the light
            return pal["body"] if b.rng.random() < 0.6 else pal["body2"]
        return color

    def leg_fur(b, pal):
        def color(c, n):
            if c.z < 0.06:
                return pal["hoof"]
            if c.z < 0.5:
                return pal["hock"] if c.y > 0 and n.y > 0.3 else pal["leg"]  # pale backs of the hind cannons
            return pal["body"] if b.rng.random() < 0.6 else pal["body2"]
        return color

    def extras(b, ctx, mirror):
        pal, P, k = ctx["pal"], ctx["P"], ctx["k"]
        # Long horns: sideways out of the poll, a little forward, then up (front and top views of ref_wierzchowiec_wol_a).
        horn(b, ctx, [[138, 312, 26, 20], [136, 311, 55, 18], [129, 307, 80, 15], [119, 297, 100, 12], [108, 283, 112, 9]], pal["horn"], mirror, n=7)
        horn(b, ctx, [[108, 283, 112, 9], [98, 266, 118, 5.5], [93, 255, 120, 1.5]], pal["horn_tip"], mirror, n=6)
        if not mirror:  # the curly forelock between the horns
            tuft(b, P(114, 322), Vector((0, -0.9, -0.4)), 14 * k, 14 * k, pal["body2"], "head")

    return dict(
        seed=8, sheet=OX_SHEET, pal=pal or OX, paint=False, fur=fur, leg_fur=leg_fur, extras=extras,
        trunk=[
            [543, 398, 30, 28, 56, "", "spine"], [530, 385, 48, 52, 88, "t", "spine"], [489, 414, 72, 92, 92, "tbw", "spine"],
            [452, 412, 78, 90, 90, "tbw", "spine"], [415, 414, 80, 88, 90, "tbw", "spine"], [378, 415, 85, 88, 90, "tbw", "spine"],
            [342, 415, 86, 89, 88, "tbw", "spine"], [305, 410, 80, 94, 92, "tbw", "chest"], [268, 412, 80, 102, 100, "tb", "chest"],
            [233, 410, 72, 102, 104, "tb", "neck"], [195, 398, 68, 98, 90, "b", "neck"], [162, 372, 58, 80, 62, "b", "neck"],
            [140, 364, 46, 68, 60, "b", "head"], [115, 378, 36, 52, 52, "tb", "head"], [90, 400, 31, 33, 32, "tb", "head"],
            [68, 406, 27, 17, 17, "tb", "head"], [57, 407, 15, 10, 10, "", "head"]],
        legs=[
            dict(name="front_upper", n=8, recentre=True, wview="front", rows=[
                [262, 470, 38, 30, 38, 38, ""], [262, 520, 37, 22, 26, 26, ""], [265, 545, 36, 19, 20, 20, "tb"]]),
            dict(name="front_lower", n=6, recentre=True, wview="front", rows=[
                [266, 570, 36, 15, 17, 17, "tbi"], [263, 594, 36, 15, 17, 17, "tbi"]]),
            dict(name="front_foot", n=6, wview="front", rows=[[260, 604, 37, 17, 18, 16, "t"], [255, 618, 37, 20, 24, 18, "t"]]),
            dict(name="hind_upper", n=8, wview="back", rows=[
                [505, 430, 39, 40, 55, 50, ""], [500, 480, 40, 30, 40, 36, ""], [508, 528, 39, 22, 25, 24, "o"], [510, 553, 39, 18, 20, 20, "tbo"]]),
            dict(name="hind_lower", n=6, recentre=True, wview="back", rows=[
                [508, 573, 39, 15, 16, 16, "tbo"], [502, 594, 39, 15, 16, 16, "tbo"]]),
            dict(name="hind_foot", n=6, wview="back", rows=[[497, 604, 40, 17, 18, 16, "t"], [491, 618, 40, 20, 24, 18, "t"]]),
        ],
        spacing={"spine": 26, "chest": 20, "neck": 16, "head": 10}, tolerance={"spine": 3.5, "chest": 3.0, "neck": 2.5, "head": 1.5},
        profiles={"spine": barrel, "chest": barrel, "head": muzzle},
        shade=(), hand=("foot", "lower", "upper"),
        rules={"light_warm": 9.0, "light_lum": 9.0, "warm": 9.0, "shade": 0.62, "dark": 0.25},
        eye=dict(guess={"px": (110, 356), "a": 6, "b": 5, "ring": 8}, box=((98, 368), (124, 344)), colors=("black", "eye", "white"), glint=1.6),
        nose=dict(r=13, h=5, color="nose", at=(-1, 0), normal=(0, -1, 0.1)),
        tail=dict(rows=[[541, 337, 8, 8, 8, ""], [551, 384, 6, 7, 7, "tb"], [554, 440, 6, 7, 7, "tb"], [556, 482, 10, 12, 12, "tb"],
                        [560, 515, 12, 14, 14, "tb"], [564, 538, 3, 4, 4, ""]],
                  color=lambda b, pal: (lambda c, n: pal["switch"] if c.z < (OX_SHEET[1] - 478) * OX_SHEET[2] else pal["body2"])),
        ear=dict(base=(158, 342, 40), tip=(162, 338, 88), facing=(0.0, -0.95, 0.2), width=17, depth=7,
                 colors={"back": "body2", "rim": "shade", "inside": "ear_in", "tip": "body2"}),
        zones={"main": ["body", "body", "body2"], "light": "light", "warm": "top", "shade": "shade", "dark": "black"},
    )


def _ox_coat(body, body2, top, shade, light, muzzle, nose, leg, hock, ear_in, switch):
    pal = dict(OX)
    pal.update({k: rgb(v) for k, v in dict(body=body, body2=body2, top=top, shade=shade, light=light, muzzle=muzzle, nose=nose, leg=leg,
                                           hock=hock, ear_in=ear_in, switch=switch).items()})
    return muted(pal, 0.1)


# Coats by tier (ref_wierzchowiec_wol_c.jpg): the red-brown above is T1. The same mesh in each palette.
OX_COATS = {
    "tan": _ox_coat("c49a6a", "b58a5e", "d0a878", "9a7550", "dcc6a4", "e0ccb0", "4e423d", "7a5a40", "cbb08c", "d2a582", "5a4030"),
    "white": _ox_coat("e1d4bc", "d6c8ae", "ebe0ca", "c8b89c", "efe6d4", "f0e8da", "6a5a52", "b8a68c", "e6dcc8", "e4b8a0", "c0ae92"),
    "grey": _ox_coat("8e867c", "807870", "9e968c", "5e5852", "b0aaa0", "c8c0b4", "3a3634", "3e3834", "7a746c", "a08a80", "2e2a28"),
    "black": _ox_coat("332e2b", "2b2725", "3e3835", "2a2522", "4a423c", "c9a59a", "5a4a48", "232020", "3a3432", "5a4440", "1c1a19"),
    "cream": _ox_coat("e0dcd2", "d6d1c6", "eae6dc", "dcc48e", "ece8de", "e8b8a8", "8a6a62", "c2b6a8", "e2dccf", "e8b49c", "d2c8b4"),
}


def ox(seed=8, ref=None):
    return quadruped(ox_spec(), ref)


# name: (builder, reference sheet, x0 and metres per pixel of its side view, head box in sheet pixels for the report)
ANIMALS = {"hare": (hare, "concept-art/referencje/ref_zwierze_t1_zajac_a.jpg", 270, 0.00136, ((63, 478), (210, 303))),
           "deer": (deer, "concept-art/referencje/ref_zwierze_t2_jelen_a.jpg", 350, 0.0031, ((55, 385), (200, 268))),
           "boar": (boar, "concept-art/referencje/ref_zwierze_t3_dzik_a.jpg", 330, 0.0029, ((55, 500), (250, 290))),
           "wolf": (wolf, "concept-art/referencje/ref_zwierze_t4_wilk_a.jpg", 340, 0.0024, ((55, 370), (200, 230))),
           "bear": (bear, "concept-art/referencje/ref_zwierze_t5_niedzwiedz_a.jpg", 290, 0.0044, ((50, 450), (200, 300))),
           "wisent": (wisent, "concept-art/referencje/ref_zwierze_t6_zubr_a.jpg", 350, 0.0043, ((55, 520), (200, 265))),
           "horse": (horse, "concept-art/referencje/ref_wierzchowiec_kon_a.jpg", 340, 0.0044, ((55, 365), (190, 200))),
           "ox": (ox, "concept-art/referencje/ref_wierzchowiec_wol_a.jpg", 310, 0.0044, ((50, 440), (175, 250)))}
# Animals that are in the game: a run without --only writes only these (a new one waits here until wired in).
IN_GAME = ("hare", "deer", "boar", "wolf", "bear", "wisent", "horse", "ox")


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


def render_heads(path, objects):
    """Close-ups of each head (left side, front, three quarters), one animal per row: the full sheet is too
    small to judge a face. The head is the report box of ANIMALS (sheet pixels of the side view)."""
    scene = bpy.context.scene
    step = 1.0
    for r, o in enumerate(objects):
        name = o.name.lower().split("_")[0]
        _, _, x0, k, box = ANIMALS[name]
        ground = GROUND[name]
        (ax, ay), (bx, by) = box
        centre = Vector((0, ((ax + bx) / 2 - x0) * k, (ground - (ay + by) / 2) * k))
        zoom = 0.62 / (max(abs(bx - ax), abs(by - ay)) * k * 1.25)
        views = [Matrix.Rotation(math.radians(-90), 4, "Z"), Matrix.Identity(4), Matrix.Rotation(math.radians(-40), 4, "Z"),
                 Matrix.Rotation(math.radians(35), 4, "X") @ Matrix.Rotation(math.radians(-25), 4, "Z")]
        for v, m in enumerate(views):
            c = o.copy()
            c.data = o.data.copy()
            bpy.context.collection.objects.link(c)
            cut = bmesh.new()  # only the head and neck: a whole animal at this zoom would cover its neighbours
            cut.from_mesh(c.data)
            limit = (max(ax, bx) - x0) * k + 0.25 * abs(bx - ax) * k
            bmesh.ops.delete(cut, geom=[f for f in cut.faces if f.calc_center_median().y > limit], context="FACES")
            cut.to_mesh(c.data)
            cut.free()
            c.matrix_world = (Matrix.Translation(((v - 1.5) * step, v * 3.0, -r * step)) @ m @ Matrix.Scale(zoom, 4)
                              @ Matrix.Translation(-centre))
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
    cam.data.ortho_scale = step * 4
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
    scene.render.resolution_y = 500 * len(objects)
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def render_pack(path, objects):
    """All animals from the side at one scale next to a 1.8 m figure: proportions of the pack at a glance."""
    scene = bpy.context.scene
    bm = bmesh.new()
    for size, at in (((0.42, 0.24, 0.85), 0.425), ((0.5, 0.26, 0.6), 1.15), ((0.24, 0.24, 0.3), 1.65)):  # legs, torso, head
        geom = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        for v in geom:
            v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2] + at))
    col = bm.loops.layers.color.new("Col")
    for f in bm.faces:
        for loop in f.loops:
            loop[col] = (0.2, 0.2, 0.22, 1.0)
    mesh = bpy.data.meshes.new("Person")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(objects[0].data.materials[0])
    person = bpy.data.objects.new("Person", mesh)
    bpy.context.collection.objects.link(person)
    x = 0.0
    person.location = (0.4, 0, 0)
    x = 1.1
    for o in objects:
        o.matrix_world = Matrix.Translation((x + o.dimensions.y / 2, 0, 0)) @ Matrix.Rotation(math.radians(-90), 4, "Z")
        x += o.dimensions.y + 0.35
    top = max([1.9] + [o.dimensions.z for o in objects]) + 0.15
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
    cam.data.ortho_scale = x + 0.2
    cam.location = (x / 2, -30, top / 2)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    scene.render.resolution_x = 2400
    scene.render.resolution_y = int(2400 * (top + 0.1) / (x + 0.2))
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


GROUND = {}  # name -> ground line of the side view (sheet px), as measured on the sheet


def build(name, mat, fitted, label=None):
    make, sheet, x0, k, _ = ANIMALS[name]
    ref = animal_ref.Ref(os.path.join(ROOT, sheet), x0, k) if fitted else None
    builder = make(ref=ref)
    o = builder.finish(label or name.capitalize(), mat, ref, getattr(builder, "zones", None))
    for note in getattr(builder, "notes", []):
        print("  " + note)
    if ref:
        GROUND[name] = ref.views["side"].y1 * 2000.0 / ref.img.shape[1]
    tris = np.array([[tuple(o.data.vertices[i].co) for i in p.vertices] for p in o.data.polygons])
    print("%-12s tris: %d  size (m): %.2f x %.2f x %.2f%s" % (
        o.name, len(tris), o.dimensions.x, o.dimensions.y, o.dimensions.z,
        "  rings added: %d" % builder.added_rings if fitted else ""))
    BUILT[name] = builder
    return o, tris, ref


# Mounts are no monsters: their speeds come from the rider (player move_speed 5.5 x the item's ride_speed).
MOUNT_SPEEDS = {"horse": {"run": 9.6, "walk": 3.5}, "ox": {"run": 6.4, "walk": 2.8}}


def game_speeds(name):
    """How fast the animal moves in the game, in the MODEL's metres a second: {"run": .., "walk": ..}.
    From game/data: combat.json (speed; wandering is 0.45 of it, see MonsterManager._idle) over the model's
    scale in visuals.json."""
    import json
    if name in MOUNT_SPEEDS:
        return dict(MOUNT_SPEEDS[name])
    with open(os.path.join(ROOT, "game/data/combat.json")) as fh:
        monsters = [m for m in json.load(fh)["monsters"] if m.get("shape") == name]
    with open(os.path.join(ROOT, "game/data/visuals.json")) as fh:
        scale = float(json.load(fh)["monster_models"].get(name, {}).get("scale", 1.0))
    if not monsters:
        return {}
    speed = float(monsters[0]["speed"])
    return {"run": speed / scale, "walk": 0.45 * speed / scale}


# Mounts: name -> (spec(palette), coats by tier T2..T6, tack module with tack(src, light, tier, material, arm)).
MOUNTS = {"horse": (horse_spec, HORSE_COATS, horse_tack), "ox": (ox_spec, OX_COATS, ox_tack)}

BUILT = {}  # name -> its Builder (joints and weights for the skeleton)


def mount_dress(name, o, arm, mat):
    """A mount's coats (<Name>_<coat>: the same mesh in another palette) and tack (Tack_T1..T6), all on its
    skeleton; the game shows one coat and one tack by the mount's tier (visuals.json mount_models)."""
    spec, coats, tack_maker = MOUNTS[name]
    made = []
    make, sheet, x0, k, _ = ANIMALS[name]
    ref = animal_ref.Ref(os.path.join(ROOT, sheet), x0, k)
    for coat, pal in coats.items():
        b = quadruped(spec(pal), ref)
        other = b.finish("Coat_tmp", mat, ref, getattr(b, "zones", None))
        c = o.copy()
        c.data = o.data.copy()
        c.name = c.data.name = o.name + "_" + coat
        bpy.context.collection.objects.link(c)
        src, dst = other.data.color_attributes["Col"].data, c.data.color_attributes["Col"].data
        if len(src) != len(dst):
            raise RuntimeError("coat %s: the mesh came out different (%d / %d corners)" % (coat, len(src), len(dst)))
        for a, d in zip(src, dst):
            d.color = a.color
        mesh = other.data
        bpy.data.objects.remove(other)
        bpy.data.meshes.remove(mesh)
        made.append(c)

    def light(color, n):
        return linear(color * (0.86 + 0.2 * max(0.0, n.dot(SUN)) + 0.06 * n.z))
    for tier in range(1, 7):
        t = tack_maker.tack(o, light, tier, mat, arm)
        print("  %s: %d tris" % (t.name, sum(len(p.vertices) - 2 for p in t.data.polygons)))
        made.append(t)
    if TACK:
        tack_sheet(TACK, o, made)
    return made


def tack_sheet(path, horse, dressed):
    """The six tiers in two rows like ref_wierzchowiec_kon_c.jpg: coat T1..T6 with its tack."""
    coats = [horse] + [c for c in dressed if c.name.startswith(horse.name + "_")]
    tacks = [c for c in dressed if c.name.startswith("Tack_")]
    scene = bpy.context.scene
    shown = []
    scene.frame_set(0)
    for i, (coat, tack) in enumerate(zip(coats, tacks)):
        dx, dz = (i % 3) * 3.0, -(i // 3) * 2.6
        for src in (coat, tack):
            m = bpy.data.meshes.new_from_object(src.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            c = bpy.data.objects.new(src.name + "_shot", m)
            c.matrix_world = Matrix.Translation((dx, 0, dz)) @ Matrix.Rotation(math.radians(-90), 4, "Z")
            bpy.context.collection.objects.link(c)
            shown.append(c)
    hidden = [ob for ob in bpy.context.scene.objects if ob not in shown and ob.type == "MESH"]
    for ob in hidden:
        ob.hide_render = True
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
    cam.data.ortho_scale = 9.4
    cam.location = (3.0, -20, -0.2)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 2400, 1500
    scene.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)
    for ob in shown:
        bpy.data.objects.remove(ob)
    for ob in hidden:
        ob.hide_render = False
    bpy.data.objects.remove(sun)
    bpy.data.objects.remove(cam)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material("Animal")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    objects = []
    for name in ANIMALS:
        if (ONLY and name not in ONLY) or (not ONLY and name not in IN_GAME):
            continue
        o, tris, fitted_ref = build(name, mat, not PLAIN)
        objects.append(o)
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        clips = animal_clips.CLIPS.get(name)
        if clips:  # skeleton and clips (D-314); the others stand still until theirs are made
            animal_rig.BEND = animal_clips.BEND[name]
            skin = BUILT[name].weights
            if name in animal_clips.SOFT_NECK:
                skin = animal_rig.soften(o.data, skin, ("chest", "neck", "head"), animal_clips.SOFT_NECK[name])
            for leg in ("front", "hind") if name in animal_clips.SOFT_LEGS else ():
                for side in "lr":
                    skin = animal_rig.soften(o.data, skin, tuple("%s_%s_%s" % (leg, part, side) for part in ("upper", "lower")), animal_clips.SOFT_LEGS[name])
            arm = animal_rig.rig(o, BUILT[name].joints, skin)
            animal_rig.SOLES = animal_rig.soles(o, arm, animal_clips.SOLE_PIN[name]) if name in animal_clips.SOLE_PIN else {}
            actions = animal_rig.animate(arm, clips, game_speeds(name))
            if name in MOUNTS:
                tiers = mount_dress(name, o, arm, mat)
                for c in tiers:
                    c.select_set(True)
            arm.select_set(True)
            print("%-12s bones: %d  clips: %s" % (o.name, len(arm.data.bones), ", ".join(
                "%s %.2fs" % (n, a.frame_range[1] / animal_rig.FPS) for n, a in actions.items())))
        bpy.context.scene.render.fps = animal_rig.FPS  # the exporter turns frames into seconds with the scene's rate (24 by default)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True,
                                  export_yup=True, export_colors=True, export_normals=True, export_texcoords=False,
                                  export_apply=not clips, export_animation_mode="NLA_TRACKS", export_force_sampling=True,
                                  export_animations=bool(clips), export_optimize_animation_size=True)
        if clips and CHECK:
            import json
            os.makedirs(CHECK, exist_ok=True)
            data = {"name": name, "length": o.dimensions.y, "clips": animal_rig.measure(o, arm, actions, clips)}
            speeds = game_speeds(name)
            for clip, speed in speeds.items():
                if clip in actions:
                    data["clips"][clip]["speed"] = speed
                    animal_rig.render_travel(os.path.join(CHECK, "%s_%s_travel.png" % (name, clip)), o, arm, actions[clip],
                                             clips[clip].get("loop", False), speed)
            with open(os.path.join(CHECK, name + ".json"), "w") as fh:
                json.dump(data, fh)
            return
        if clips and (ANIMS or MOVIE):
            if ANIMS:
                animal_rig.render_sheet(ANIMS, o, arm, actions, clips)
                animal_rig.render_sheet(ANIMS.replace(".png", "_game.png"), o, arm, actions, clips, view=animal_rig.GAME_VIEW)
            else:
                animal_rig.render_movie(MOVIE, o, arm, actions, clips)
            return
        if COMPARE:  # first guess against the fitted model, both against the reference
            make, sheet, x0, k, head = ANIMALS[name]
            ref = animal_ref.Ref(os.path.join(ROOT, sheet), x0, k)
            ground = ref.views["side"].y1 * 2000.0 / ref.img.shape[1]
            lo, hi = ((0, (px - x0) * k, (ground - py) * k) for px, py in head)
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
                plain, plain_tris, _ = build(name, mat, False, name.capitalize() + "_plain")
            objects.insert(len(objects) - 1, plain)
            tint = np.array([(0.64, 0.56, 0.47), (0.93, 0.9, 0.84), (0.8, 0.55, 0.25), (0.35, 0.28, 0.22), (0.05, 0.05, 0.05), (0.93, 0.93, 0.93)])
            animal_ref.save_image(os.path.join(COMPARE, name + "_roles.png"), tint[(fitted_ref or ref).roles()])  # the zones as the tool sees them
            for label, t in (("plain", plain_tris), ("fitted", tris)):
                scores, picture = animal_ref.compare(ref, t)
                turn = animal_ref.game_view(ref, t)
                print("%-7s head (side view): %.1f%%   game camera view (not used for fitting): %.1f%% at turn %d, pitch %d" % (
                    label, 100 * animal_ref.region(ref, t, lo, hi), 100 * turn[0], turn[1], turn[2]))
                if label == "fitted":
                    for view, kind, count, at in animal_ref.worst(ref, t):
                        print("  worst: %s view, model %s around sheet px %s (%d px)" % (view, kind, at, count))
                animal_ref.save_image(os.path.join(COMPARE, "%s_%s_diff.png" % (name, label)), picture)
                print("%-7s overlap: %s  mean %.1f%%" % (label, "  ".join("%s %.1f%%" % (v, 100 * x) for v, x in scores.items()),
                                                         100 * sum(scores.values()) / len(scores)))
    if HEADS:
        render_heads(HEADS, objects)
    elif PACK:
        render_pack(PACK, objects)
    elif RENDER:
        render(RENDER, objects)


if __name__ == "__main__":
    main()
