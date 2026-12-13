"""Horse tack T1-T6 (D-373), built on the finished horse in Blender (imported by gen_animals.py).

Reference: concept-art/referencje/ref_wierzchowiec_kon_c.jpg (one horse per tier, left to right, top to bottom):
  T1 folded blanket, girth and rope halter with a lead rope
  T2 cream pad, leather saddle with stirrups, bridle and reins
  T3 green cloth, saddle, saddlebags and a bedroll, breast strap
  T4 red cloth with gold trim, saddle with brass, breast collar with a brass medallion
  T5 studded quilted leather barding over neck, chest and rump, steel face plate, blue pad
  T6 steel plate barding with gold edges over neck, chest, rump and face, blue caparison with gold trim

Most pieces are "shells": the horse's own faces in a region, copied and pushed out along the normals, so the
cloth lies on the body whatever its shape, and every copied vertex keeps the weights of the vertex it came
from (it moves with the skin under it). Loose pieces (seat rolls, stirrups, bags, reins) take the weights of
the nearest vertex of the horse. Every tier is one mesh "Tack_T<n>" on the horse's skeleton; the game shows one.
Coordinates: metres, front is -Y, up is +Z, the horse's left is +X.
"""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree


def hexc(h):
    return Vector((int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0))


C = {name: hexc(h) for name, h in {
    "leather": "6b4128", "leather_dark": "4a2c1a", "leather_light": "86532f", "rope": "a8834f", "rope_dark": "7d5f37",
    "blanket": "7a5e44", "blanket2": "66503a", "cream": "cfc19c", "green": "3d6634", "green_trim": "9cb87a",
    "red": "861e1b", "gold": "b8923a", "brass": "b08a3e", "steel": "8f969d", "steel_dark": "60666d",
    "blue": "2c4c8a", "blue_dark": "233d70", "quilt": "74472a", "quilt2": "63391f", "stud": "a3a9ae", "bedroll": "9a8460",
}.items()}

# Where things are on the horse (from the sheet and the skeleton printed by gen_animals.py)
SEAT_Y = 0.10            # middle of the saddle seat
GIRTH_Y = -0.05          # the girth band
HEAD_AXIS = Vector((0.0, -0.826, -0.564))  # poll to nose
NOSEBAND = Vector((0.0, -1.08, 1.66))
HEADSTALL = Vector((0.0, -0.86, 1.92))
BIT = Vector((0.065, -1.10, 1.60))


class Tack:
    def __init__(self, src, light):
        """src: the finished horse (mesh object with vertex groups), light(colour, normal) -> linear RGB."""
        self.src = src
        self.light = light
        me = src.data
        names = {g.index: g.name for g in src.vertex_groups}
        self.main = [names[max(v.groups, key=lambda g: g.weight).group] if v.groups else "" for v in me.vertices]
        col = me.color_attributes["Col"].data
        hair = set()
        for p in me.polygons:  # the mane, forelock and tail: dark faces high up (bay base coat)
            c = Vector(col[p.loop_start].color[:3])
            if 0.2126 * c.x + 0.7152 * c.y + 0.0722 * c.z < 0.045 and p.center.z > 0.6:
                hair.add(p.index)
        self.hair = hair
        self.co = [v.co.copy() for v in me.vertices]
        self.no = [v.normal.copy() for v in me.vertices]
        self.kd = KDTree(len(me.vertices))
        for i, v in enumerate(me.vertices):
            if v.groups:
                self.kd.insert(v.co, i)
        self.kd.balance()
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.source = {}  # new vertex -> the horse vertex whose weights it takes

    # ---- building blocks ------------------------------------------------------------------------------
    def _face(self, verts, color, normal_hint=None):
        try:
            f = self.bm.faces.new(verts)
        except ValueError:
            return None
        f.normal_update()
        if normal_hint is not None and f.normal.dot(normal_hint) < 0:
            f.normal_flip()
        c = self.light(color, f.normal)
        for loop in f.loops:
            loop[self.col] = tuple(c) + (1.0,)
        return f

    def _vert(self, p, src=None):
        v = self.bm.verts.new(p)
        self.source[v] = src if src is not None else self.kd.find(p)[1]
        return v

    def shell(self, pick, offset, color, trim=None, rim=True, skip_hair=True, lip=0.03):
        """The horse's faces where pick(centre, normal, bone) holds, pushed out by offset (m, or f(point)).
        color(centre, normal) -> colour; `trim`: the colour of a hem `lip` metres wide round the region's edge."""
        me = self.src.data
        faces = [p for p in me.polygons if not (skip_hair and p.index in self.hair) and pick(p.center, p.normal, self.main[p.vertices[0]])]
        if not faces:
            return []
        edge_count = {}
        for p in faces:
            for e in p.edge_keys:
                edge_count[e] = edge_count.get(e, 0) + 1
        border = {e for e, n in edge_count.items() if n == 1}
        new, low = {}, {}

        def top(i):
            if i not in new:
                d = offset(self.co[i]) if callable(offset) else offset
                new[i] = self._vert(self.co[i] + self.no[i] * d, i)
            return new[i]

        def under(i):
            if i not in low:
                low[i] = self._vert(self.co[i] + self.no[i] * 0.004, i)
            return low[i]

        out = []
        for p in faces:
            c = color(p.center, p.normal) if callable(color) else color
            f = self._face([top(i) for i in p.vertices], c, p.normal)
            if f:
                out.append(f)
        edge_col = trim if trim is not None else C["leather_dark"] * 0.8
        for p in faces:
            for a, b in p.edge_keys:
                if (a, b) not in border:
                    continue
                mid = (self.co[a] + self.co[b]) / 2 - p.center
                if rim:  # the cloth's thickness along its edge
                    self._face([top(a), top(b), under(b), under(a)], edge_col, mid)
                if trim is not None and lip:  # a hem: a band running round the edge, a little past it
                    n = p.normal
                    away = (mid - n * mid.dot(n)).normalized() * lip
                    la, lb = self._vert(top(a).co + away, a), self._vert(top(b).co + away, b)
                    self._face([top(a), top(b), lb, la], trim, n)
                    self._face([top(a), la, lb, top(b)], trim * 0.6, -n)
        return out

    def box(self, centre, size, color, rot=None, src=None):
        """A box (size = full x, y, z), turned by the 3x3 matrix rot."""
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        corners = [Vector((x, y, z)) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
        if rot is not None:
            corners = [rot @ c for c in corners]
        vs = [self._vert(centre + c, src) for c in corners]
        for idx in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            q = [vs[i] for i in idx]
            mid = sum((v.co for v in q), Vector()) / 4 - centre
            self._face(q, color, mid)

    def tube(self, points, radius, color, n=5, cap=True):
        """A rope or strap along points."""
        rings = []
        for i, p in enumerate(points):
            t = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            a = t.orthogonal().normalized()
            b = t.cross(a).normalized()
            rings.append([self._vert(p + (a * math.cos(2 * math.pi * k / n) + b * math.sin(2 * math.pi * k / n)) * radius)
                          for k in range(n)])
        for i in range(len(rings) - 1):
            for k in range(n):
                q = [rings[i][k], rings[i][(k + 1) % n], rings[i + 1][(k + 1) % n], rings[i + 1][k]]
                self._face(q, color, sum((v.co for v in q), Vector()) / 4 - (points[i] + points[i + 1]) / 2)
        if cap:
            for r, p, d in ((rings[0], points[0], points[0] - points[1]), (rings[-1], points[-1], points[-1] - points[-2])):
                self._face(list(r), color, d)

    def cylinder(self, a, b, radius, color, n=8, spiral=None):
        """A closed cylinder from a to b; spiral: colour of every other side (a rolled blanket)."""
        t = (b - a).normalized()
        u = t.orthogonal().normalized()
        w = t.cross(u)
        ra = [self._vert(a + (u * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * radius) for k in range(n)]
        rb = [self._vert(b + (u * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * radius) for k in range(n)]
        for k in range(n):
            q = [ra[k], ra[(k + 1) % n], rb[(k + 1) % n], rb[k]]
            self._face(q, spiral if spiral is not None and k % 2 else color, sum((v.co for v in q), Vector()) / 4 - (a + b) / 2)
        self._face(ra, spiral if spiral is not None else color, a - b)
        self._face(rb, spiral if spiral is not None else color, b - a)

    def stud(self, p, normal, size, color):
        """A small four-sided pyramid standing on the surface."""
        u = normal.orthogonal().normalized() * size
        w = normal.cross(u).normalized() * size
        base = [self._vert(p + d) for d in (u, w, -u, -w)]
        tip = self._vert(p + normal * size * 0.9)
        for k in range(4):
            self._face([base[k], base[(k + 1) % 4], tip], color, normal)

    # ---- measuring the horse ------------------------------------------------------------------------
    def surface(self, y, z, side=1):
        """The body's outermost vertex near (y, z) on one side: its point and normal."""
        best = None
        for reach in (0.06, 0.1, 0.16):
            for i, p in enumerate(self.co):
                if abs(p.y - y) < reach and abs(p.z - z) < reach and p.x * side > 0 and \
                        self.main[i] in ("root", "spine", "chest", "neck", "front_upper_l", "front_upper_r", "hind_upper_l", "hind_upper_r"):
                    if best is None or abs(p.x) > abs(self.co[best].x):
                        best = i
            if best is not None:
                break
        return self.co[best].copy(), self.no[best].copy()

    def top_z(self, y):
        """Height of the back at y (the middle line)."""
        for reach, wide in ((0.05, 0.06), (0.08, 0.12), (0.12, 0.2)):  # sparse rings (the ox): look further along and aside
            near = [p.z for i, p in enumerate(self.co) if abs(p.y - y) < reach and abs(p.x) < wide and self.main[i] in ("root", "spine", "chest")]
            if near:
                return max(near)
        raise ValueError("no back at y=%.2f" % y)

    def finish(self, name, material, arm):
        bm = self.bm
        mesh = bpy.data.meshes.new(name)
        order = list(bm.verts)
        bm.verts.index_update()
        bm.to_mesh(mesh)
        bm.free()
        for p in mesh.polygons:
            p.use_smooth = False
        mesh.color_attributes.active_color = mesh.color_attributes["Col"]
        mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
        mesh.materials.append(material)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        groups = {}
        src_groups = {g.index: g.name for g in self.src.vertex_groups}
        for i, v in enumerate(order):
            for g in self.src.data.vertices[self.source[v]].groups:
                gname = src_groups[g.group]
                if gname not in groups:
                    groups[gname] = obj.vertex_groups.new(name=gname)
                groups[gname].add([i], g.weight, "REPLACE")
        obj.parent = arm
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        return obj


TRUNK = ("root", "spine", "chest")


def _seat(t, seat, rim, steel_cantle=False):
    """The saddle itself: a solid over the back, its cross-section an arch; low in the middle, the pommel up
    at the front and the cantle higher at the back."""
    n, ys = 9, [SEAT_Y + 0.19 * (k / 6.0 - 0.5) * 2 for k in range(7)]
    rings = []
    for k, y in enumerate(ys):
        u = (y - SEAT_Y) / 0.19
        back = t.top_z(y)
        rise = 0.05 + (0.06 * max(0.0, -u - 0.4) / 0.6 if u < 0 else 0.11 * max(0.0, u - 0.4) / 0.6)
        wide = 0.19 - 0.03 * abs(u)
        ring = []
        for j in range(n):  # from the left flank over the top to the right flank
            a = math.pi * (0.1 + 0.8 * j / (n - 1))
            ring.append(Vector((wide * math.cos(a), y, back - 0.05 + (rise + 0.05) * math.sin(a))))
        rings.append([t._vert(p) for p in ring])
    for k in range(len(rings) - 1):
        for j in range(n - 1):
            q = [rings[k][j], rings[k][j + 1], rings[k + 1][j + 1], rings[k + 1][j]]
            mid = sum((v.co for v in q), Vector()) / 4
            out = Vector((mid.x, 0, mid.z - t.top_z(mid.y) + 0.05))
            edge = k in (0, len(rings) - 2) and steel_cantle
            t._face(q, (C["steel"] if (steel_cantle and k == len(rings) - 2) else seat) if edge else (seat if 0 < k < len(rings) - 2 else rim), out)
    for ring, d in ((rings[0], Vector((0, -1, 0))), (rings[-1], Vector((0, 1, 0)))):
        t._face(list(ring), rim, d)


def _saddle(t, pad_color, pad_trim=None, seat=C["leather"], flap=C["leather_light"], fittings=None, steel_cantle=False):
    """Pad under a leather saddle with side flaps, stirrup leathers and stirrups."""
    back = t.top_z(SEAT_Y)
    t.shell(lambda c, n, b: b in TRUNK and -0.16 < c.y < 0.38 and c.z > back - 0.30, 0.014, pad_color, trim=pad_trim or pad_color * 0.82, lip=0.025)
    _seat(t, seat, seat * 0.72, steel_cantle)
    t.shell(lambda c, n, b: b in TRUNK and -0.02 < c.y < 0.22 and back - 0.32 < c.z < back - 0.06 and abs(n.x) > 0.45, 0.03, flap,
            trim=seat * 0.7, lip=0.012)
    for side in (1, -1):  # stirrup leather and the stirrup hanging at the girth
        p, n = t.surface(SEAT_Y - 0.02, back - 0.22, side)
        x = p.x + side * 0.05
        t.box(Vector((x, SEAT_Y - 0.02, back - 0.40)), (0.012, 0.035, 0.40), seat * 0.85)
        if fittings is not None:
            t.stud(Vector((x + side * 0.008, SEAT_Y - 0.02, back - 0.22)), Vector((side, 0, 0)), 0.018, fittings)
        z = back - 0.66
        steel = C["steel_dark"]
        t.box(Vector((x, SEAT_Y - 0.02, z)), (0.03, 0.11, 0.02), steel)
        for dy in (-0.05, 0.05):
            t.box(Vector((x, SEAT_Y - 0.02 + dy, z + 0.045)), (0.03, 0.016, 0.09), steel)


def _girth(t, color):
    back = t.top_z(GIRTH_Y)
    t.shell(lambda c, n, b: b in TRUNK and abs(c.y - GIRTH_Y) < 0.04 and c.z < back - 0.30, 0.012, color, rim=True)


def _head_band(t, at, half, color, offset=0.012):
    """A strap around the head: the head's faces within `half` of the plane through `at` across the head."""
    t.shell(lambda c, n, b: b == "head" and abs((c - at).dot(HEAD_AXIS)) < half, offset, color)


def _bridle(t, strap, metal, reins=True):
    _head_band(t, NOSEBAND, 0.022, strap)
    _head_band(t, HEADSTALL, 0.022, strap)
    for side in (1, -1):
        bit = Vector((BIT.x * side, BIT.y, BIT.z))
        t.box(bit, (0.02, 0.045, 0.045), metal)
        if reins:  # from the bit, sagging, back to the pommel
            pommel = Vector((0.07 * side, SEAT_Y - 0.17, t.top_z(SEAT_Y - 0.17) + 0.06))
            pts = []
            for k in range(9):
                u = k / 8
                p = bit.lerp(pommel, u)
                p.z -= 0.32 * math.sin(math.pi * u) * (1 - 0.3 * u)
                p.x = side * (0.09 + 0.12 * math.sin(math.pi * u * 0.9))
                pts.append(p)
            t.tube(pts, 0.01, strap, n=4)


def _breast(t, color, medallion=None):
    """A breast strap from the saddle round the front of the chest."""
    back = t.top_z(GIRTH_Y)

    def line(y):
        return back - 0.40 + 0.22 * min(1.0, max(0.0, (y + 0.55) / 0.45))
    t.shell(lambda c, n, b: b in ("chest", "neck", "spine") and c.y < GIRTH_Y and abs(c.z - line(c.y)) < 0.035, 0.016, color)
    if medallion is not None:
        front = min((p for i, p in enumerate(t.co) if abs(p.x) < 0.12 and abs(p.z - line(-0.6)) < 0.08 and t.main[i] in ("chest", "neck")),
                    key=lambda p: p.y).copy()
        front.x = 0.0
        t.cylinder(front + Vector((0, -0.012, 0)), front + Vector((0, -0.035, 0)), 0.055, medallion, n=8)


def _panel(t, top_z, bottom_z, y0, y1, color, trim, hem=0.06, steps=7, side_trim=True):
    """A hanging cloth on both sides (saddle cloth, caparison): its top on the body at top_z, hanging straight
    down to bottom_z clear of the barrel, with a hem along the bottom and up the ends."""
    ys = [y0 + (y1 - y0) * k / (steps - 1) for k in range(steps)]
    if side_trim:
        ys = [y0, y0 + hem * 0.7] + ys[1:-1] + [y1 - hem * 0.7, y1]
    for side in (1, -1):
        cols = []
        for y in ys:
            wide = max(t.surface(y, z, side)[0].x * side for z in (top_z - 0.02, (top_z + bottom_z) / 2, bottom_z + 0.1))
            p, _ = t.surface(y, top_z, side)
            src = t.kd.find(p)[1]
            x = side * (wide + 0.03)
            pts = [Vector((p.x + side * 0.02, y, top_z)), Vector((x, y, top_z - 0.08)), Vector((x + side * 0.01, y, bottom_z + hem)),
                   Vector((x + side * 0.012, y, bottom_z))]
            cols.append([t._vert(q, src) for q in pts])
        out = Vector((side, 0, 0))
        for k in range(len(cols) - 1):
            end = side_trim and k in (0, len(cols) - 2)
            for r in range(3):
                c = trim if (end or r == 2) else color
                q = [cols[k][r], cols[k + 1][r], cols[k + 1][r + 1], cols[k][r + 1]]
                t._face(q, c, out)
                t._face(list(reversed(q)), c * 0.6, -out)  # the inside, seen under the belly


def tack(src, light, tier, material, arm):
    """The tack of one tier as a mesh on the horse's skeleton."""
    t = Tack(src, light)
    back = t.top_z(SEAT_Y)
    if tier == 1:
        t.shell(lambda c, n, b: b in TRUNK and -0.16 < c.y < 0.30 and c.z > back - 0.30, 0.016, C["blanket"], trim=C["blanket2"], lip=0.02)
        t.shell(lambda c, n, b: b in TRUNK and -0.10 < c.y < 0.24 and c.z > back - 0.20, 0.036, C["blanket2"], trim=C["blanket"] * 0.85, lip=0.015)
        _girth(t, C["leather_dark"])
        _head_band(t, NOSEBAND, 0.02, C["rope"], 0.016)
        _head_band(t, HEADSTALL, 0.02, C["rope"], 0.016)
        chin = Vector((0, NOSEBAND.y + 0.04, NOSEBAND.z - 0.10))  # the lead rope: from the chin, round onto the neck
        pts = [chin, chin + Vector((0.03, 0.10, -0.12)), Vector((0.12, -0.80, 1.28)), Vector((0.16, -0.58, 1.22)),
               Vector((0.15, -0.42, 1.42)), Vector((0.06, -0.38, 1.62))]
        t.tube(pts, 0.014, C["rope"], n=5)
    elif tier == 2:
        _saddle(t, C["cream"])
        _girth(t, C["leather_dark"])
        _bridle(t, C["leather"], C["steel"])
    elif tier == 3:
        _panel(t, back - 0.24, back - 0.74, -0.10, 0.34, C["green"], C["green_trim"])
        _saddle(t, C["green"], C["green_trim"], fittings=C["steel"])
        _girth(t, C["leather_dark"])
        _bridle(t, C["leather"], C["steel"])
        _breast(t, C["leather"])
        for side in (1, -1):  # saddlebags behind the saddle, a bedroll across the back
            p, n = t.surface(0.44, back - 0.18, side)
            t.box(Vector((p.x + side * 0.065, 0.44, back - 0.22)), (0.10, 0.22, 0.24), C["leather_light"])
            t.box(Vector((p.x + side * 0.12, 0.44, back - 0.16)), (0.012, 0.18, 0.12), C["leather"])
        roll = t.top_z(0.40) + 0.035
        t.cylinder(Vector((0.26, 0.40, roll)), Vector((-0.26, 0.40, roll)), 0.07, C["bedroll"], spiral=C["cream"])
    elif tier == 4:
        _panel(t, back - 0.24, back - 0.80, -0.12, 0.32, C["red"], C["gold"])
        _saddle(t, C["red"], C["gold"], fittings=C["brass"])
        _girth(t, C["leather_dark"])
        _bridle(t, C["leather"], C["brass"])
        _breast(t, C["leather"], medallion=C["brass"])
    elif tier == 5:
        def quilt(c, n):  # diamonds of quilting
            u, v = math.floor((c.y + c.z) / 0.11), math.floor((c.y - c.z) / 0.11)
            return C["quilt"] if (u + v) % 2 else C["quilt2"]
        pieces = [
            t.shell(lambda c, n, b: b in ("neck", "chest") and -0.80 < c.y < -0.25 and c.z > 1.0, 0.03, quilt, trim=C["leather_dark"], lip=0.02),
            t.shell(lambda c, n, b: b in ("chest", "spine") and -0.25 <= c.y < -0.14 and 0.95 < c.z < back - 0.12, 0.03, quilt,
                    trim=C["leather_dark"], lip=0.02),
            t.shell(lambda c, n, b: b in ("root", "spine") and c.y > 0.38 and c.z > 0.98, 0.03, quilt, trim=C["leather_dark"], lip=0.02),
        ]
        for faces in pieces:  # steel studs on the quilting
            taken = []
            for f in faces:
                c = f.calc_center_median()
                if all((c - q).length > 0.13 for q in taken) and f.normal.z > -0.3:
                    taken.append(c)
                    t.stud(c, f.normal, 0.018, C["stud"])
        _saddle(t, C["blue"], C["cream"], fittings=C["steel"], steel_cantle=True)
        _girth(t, C["leather_dark"])
        _bridle(t, C["leather"], C["steel"])
        t.shell(lambda c, n, b: b == "head" and c.y < -0.88 and n.z > -0.2 and abs(c.x) < 0.07, 0.022, C["steel"], trim=C["steel_dark"], lip=0.015)
    elif tier == 6:
        gold = C["gold"]
        t.shell(lambda c, n, b: b in ("neck", "chest") and -0.80 < c.y < -0.30 and c.z > 1.18 and n.z > -0.2, 0.035, C["steel"], trim=gold, lip=0.025)
        t.shell(lambda c, n, b: b in ("chest", "neck", "spine") and c.y < -0.16 and 0.92 < c.z < 1.16 and n.y < 0.2, 0.045, C["steel"], trim=gold,
                lip=0.025)
        t.shell(lambda c, n, b: b in ("root", "spine") and c.y > 0.44 and c.z > 1.14, 0.035, C["steel"], trim=gold, lip=0.025)
        t.shell(lambda c, n, b: b == "head" and c.y < -0.84 and n.z > -0.25 and abs(c.x) < 0.08, 0.022, C["steel"], trim=gold, lip=0.015)
        _panel(t, back - 0.30, 0.74, -0.34, 0.70, C["blue"], gold, steps=9)
        _saddle(t, C["blue"], gold, fittings=gold, steel_cantle=True)
        _girth(t, C["leather_dark"])
        _bridle(t, C["leather"], gold)
    return t.finish("Tack_T%d" % tier, material, arm)
