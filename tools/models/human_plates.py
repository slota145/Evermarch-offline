"""Armour for the people made by gen_human.py: rigid plates designed as grids and fitted round what they cover (D-382).

A plate is a grid of rays (origin, outward direction). Along every ray its point lies at the plate's own designed
distance, or a gap above the surface the ray meets, whichever is further: so a plate has the shape it was given and
still never cuts into what is under it. The kept cells of the grid become the plate's face; where the plate ends,
a strip turned inward gives it thickness. Every plate hangs on one bone (or on a fixed blend of two), so it stays
rigid when the figure moves. Plates are built for the figure's left side and mirrored.

The skin under a rigid plate is not rigid: it goes with several bones, so in another pose it lies elsewhere under
the plate than in the pose the set was modelled in. A plate that is told what it hangs on (`on` of Smith.fit)
therefore clears the surface in every pose the figure is often seen in (Smith's `poses`), each brought back the
way the plate itself goes from that pose to the modelled one. How far a plate gives way is set per group of
poses: fully where the figure stands still, a little where it moves fast and a cut is not seen.

Coordinates: metres, front is -Y, up is +Z, the figure's left is +X.
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

LOOKS = ["steel", "trim", "leather", "strap", "tabard", "tabard_trim", "glove", "sole", "buckle", "cloth",
         "hide", "hide_rim", "cognac", "hood", "hood_inside", "lace", "boot", "boot_cuff", "mitt", "boot_foot",  # the leather set's (D-396)
         "ivory", "violet", "felt", "sash", "gold", "kid", "shoe", "shoe_top",  # the robe's (D-397)
         "mantle", "cuff", "rope", "gem", "clasp",  # the robe's tiers (D-399)
         "quilt"]  # the plate set's T1-T2 coat (D-400)
FACE, EDGE, INSIDE = 0, 1, 2  # the face layer "rim": a plate's face, the strip where it ends, its inner face


def both(half):
    """Angles round the whole figure from those of its left half (0 = the front .. 180 = the back)."""
    return list(half) + [-a for a in reversed(half[1:-1])]


def ring_rays(a, b, stations, angles, up=(0, 0, 1), matrix=None):
    """Rays square to the line a-b: rows at the shares `stations` of it (a share may be a function of the angle),
    columns at `angles` (degrees; 0 = `up`, 90 = the direction of (b - a) x up). For an arm lying along +X with
    up = +Z that is: 0 up, 90 the front, 180 down, -90 the back. matrix carries the rays to where the limb is."""
    a, b = Vector(a), Vector(b)
    axis = (b - a).normalized()
    up = Vector(up)
    up = (up - axis * up.dot(axis)).normalized()
    side = axis.cross(up)
    rows = []
    for t in stations:
        row = []
        for g in angles:
            share = t(g) if callable(t) else t
            o, d = a + (b - a) * share, up * math.cos(math.radians(g)) + side * math.sin(math.radians(g))
            row.append((matrix @ o, matrix.to_3x3() @ d) if matrix else (o, d))
        rows.append(row)
    return rows


def level_rays(heights, angles, middle=(0.0, 0.0)):
    """Level rays out of the figure's upright axis: rows at `heights` (a height may be a function of the angle),
    columns at `angles` (degrees; 0 = the front, 90 = the figure's left, 180 = the back)."""
    rows = []
    for z in heights:
        row = []
        for g in angles:
            s, c = math.sin(math.radians(g)), math.cos(math.radians(g))
            row.append((Vector((middle[0], middle[1], z(g) if callable(z) else z)), Vector((s, -c, 0.0))))
        rows.append(row)
    return rows


def flat_rays(xs, heights, way=-1.0, start=0.0):
    """Rays straight forward (way -1) or backward (+1) from the plane y = start: rows at `heights` (a height may be
    a function of x), columns at `xs`."""
    return [[(Vector((x, start, z(x) if callable(z) else z)), Vector((0.0, way, 0.0))) for x in xs] for z in heights]


def aim(centre, rows):
    """Rays from one point through designed points (rows of them), and the function (i, j) -> how far along its
    ray each point lies: the `design` of Smith.fit."""
    centre = Vector(centre)
    rays = [[(centre, (Vector(p) - centre).normalized()) for p in row] for row in rows]
    far = [[(Vector(p) - centre).length for p in row] for row in rows]
    return rays, (lambda i, j: far[i][j])


class Grid:
    def __init__(self, pts, dirs):
        self.pts, self.dirs = pts, dirs
        self.rows, self.cols = len(pts), len(pts[0])

    def spot(self, i, j):
        """A point of the grid and the way out of it; fractions lie between the grid's points."""
        i0, j0 = min(int(i), self.rows - 2), min(int(j), self.cols - 2)
        u, v = i - i0, j - j0
        mix = lambda g: (g[i0][j0] * (1 - u) * (1 - v) + g[i0][j0 + 1] * (1 - u) * v + g[i0 + 1][j0] * u * (1 - v) + g[i0 + 1][j0 + 1] * u * v)
        return mix(self.pts), mix(self.dirs).normalized()


class Smith:
    """Builds a set of armour round a figure. weigh(object, bone, other, share) hangs a finished plate on its
    bones; paint(object) colours it by its face layers "look" (an index of LOOKS) and "rim".
    bones: the bones' names; weights(object) -> (points, bones), how a finished piece hangs on them;
    poses: [(swing, [(bones, 4, 4)])], groups of poses the figure is often seen in: how every bone moves from the
    modelled pose to each, and how far (metres) a plate moves out of the way of the surface in those poses."""

    def __init__(self, mat, weigh, paint, bones=(), weights=None, poses=()):
        self.mat, self.weigh, self.paint = mat, weigh, paint
        self.bones, self.weights = list(bones), weights
        self.poses = [(swing, [np.asarray(m, dtype=float) for m in group]) for swing, group in poses]
        self.raw, self.trees, self.swept = {}, {}, {}
        self.trace = bool(os.environ.get("PLATES_TRACE"))  # prints what every fit made
        self.made = {}  # slot -> [(object, whether it has a twin on the right)]

    def cover(self, name, points, faces, weights=None):
        """Names a surface that plates must clear. weights: (points, bones), how its points hang on the bones."""
        self.raw[name] = (list(points), list(faces), weights)
        self.trees[name] = BVHTree.FromPolygons(self.raw[name][0], self.raw[name][1])

    def grow(self, name, base, objects):
        """A surface with finished plates added to it: what lies over them must clear them too."""
        points, faces, hung = list(self.raw[base][0]), list(self.raw[base][1]), self.raw[base][2]
        tables = [hung]
        for o in objects:
            first = len(points)
            points += [tuple(v.co) for v in o.data.vertices]
            faces += [[first + i for i in p.vertices] for p in o.data.polygons]
            if hung is not None:
                tables.append(self.weights(o))
        self.cover(name, points, faces, np.vstack(tables) if hung is not None else None)

    def sweep(self, name, on):
        """The surface `name` in the poses, each as a plate hanging on `on` (a bone, or (bone, other, share)) sees
        it from where it lies in the modelled pose: [(swing, one tree of a group's poses)]."""
        key = (name, on)
        if key not in self.swept:
            points, faces, hung = self.raw[name]
            used = sorted({i for f in faces for i in f})
            place = {i: k for k, i in enumerate(used)}
            p = np.array([tuple(points[i]) + (1.0,) for i in used])
            w = hung[used] / hung[used].sum(axis=1, keepdims=True)
            tris = np.array([[place[i] for i in f] for f in faces if len(f) == 3] +
                            [[place[f[a]], place[f[b]], place[f[c]]] for f in faces if len(f) == 4 for a, b, c in ((0, 1, 2), (0, 2, 3))])
            bone, other, share = (on, None, 0.0) if isinstance(on, str) else on
            self.swept[key] = []
            for swing, group in self.poses:
                all_p, all_f = [], []
                for k, moves in enumerate(group):
                    own = moves[self.bones.index(bone)] * (1.0 - share)
                    if other:
                        own = own + moves[self.bones.index(other)] * share
                    there = np.einsum("nb,bij,nj->ni", w, moves, p)     # the surface in that pose
                    all_p.append((there @ np.linalg.inv(own).T)[:, :3])  # ...taken back as the plate goes back
                    all_f.append(tris + k * len(used))
                self.swept[key].append((swing, BVHTree.FromPolygons(np.concatenate(all_p).tolist(), np.concatenate(all_f).tolist())))
        return self.swept[key]

    @staticmethod
    def _beyond(swept, o, d, got):
        """How far along a ray the swept surfaces end, each looked for no further than its `swing` past `got`
        (where the surface ends in the modelled pose): what lies further is another part of the figure passing by."""
        far = got
        for swing, tree in swept:
            hit = tree.ray_cast(o + d * (got + swing), -d, 2.0 * swing)
            if hit[0] is not None:
                far = max(far, (hit[0] - o).dot(d))
        return far

    def reach(self, o, d, tree="all", far=0.3):
        """How far along a ray the covered surface ends (0: the ray meets nothing)."""
        o, d = Vector(o), Vector(d).normalized()
        hit = self.trees[tree].ray_cast(o + d * far, -d, far)
        return (hit[0] - o).dot(d) if hit[0] is not None else 0.0

    def fit(self, rays, gap=0.012, design=None, cap=None, tree="all", far=0.3, smooth=1, closed=False, upright=False,
            guard=0.03, keep=None, clear=0.004, on=None):
        """The plate's points: along every ray a gap beyond the covered surface, or at design(i, j) if that is
        further, but never beyond cap(i, j). gap may be a function of (i, j); keep(i, j) says which cells the
        plate will have (as for Smith.plate). The covered distances are blurred `smooth` times first (a plate
        does not follow every bump) without sinking under what they were.
        A ray that runs past the end of the covered surface stands where the rays between it and its
        neighbours meet that surface furthest, or else as far out as the nearest ray of its row that meets it.
        A plate is flat between its points and the figure is not: where the surface comes nearer than `clear`
        to a cell between its points, the points move out, the nearer ones more, until it does not (each by
        `guard` at most; what lies more than `guard` beyond where the cell's own rays met the surface is
        something else in the way, not what this plate covers).
        on: what the plate will hang on (a bone, or (bone, other, share)): then it clears the surface in the
        poses of Smith.poses too, as far as that lies within their `swing` of where it is in the modelled pose.
        upright: every column of the grid stands at the distance of its furthest row (a belt)."""
        rows, cols = len(rays), len(rays[0])
        at = [[Vector(o) for o, _d in row] for row in rays]
        way = [[Vector(d).normalized() for _o, d in row] for row in rays]
        cells = [(i, j) for i in range(rows - 1) for j in range(cols if closed else cols - 1) if keep is None or keep(i, j)]

        def between(i, j, u, v):
            """The cell's corners, their shares at (u, v) of it, and the ray there."""
            k = (j + 1) % cols
            corners = ((i, j), (i, k), (i + 1, k), (i + 1, j))
            w = ((1 - u) * (1 - v), (1 - u) * v, u * v, u * (1 - v))
            o = sum((at[a][b] * x for (a, b), x in zip(corners, w)), Vector())
            d = sum((way[a][b] * x for (a, b), x in zip(corners, w)), Vector())
            return corners, w, o, d

        raw = [[self.reach(at[i][j], way[i][j], tree, far) for j in range(cols)] for i in range(rows)]
        missed = sum(1 for row in raw for x in row if x <= 0.0)
        if missed:
            near = {}
            for i, j in cells:
                for u in (0.0, 0.25, 0.5, 0.75, 1.0):
                    for v in (0.0, 0.25, 0.5, 0.75, 1.0):
                        corners, _w, o, d = between(i, j, u, v)
                        mine = [c for c, half in zip(corners, (u <= 0.5 and v <= 0.5, u <= 0.5 and v >= 0.5, u >= 0.5 and v >= 0.5, u >= 0.5 and v <= 0.5))
                                if half and raw[c[0]][c[1]] <= 0.0]
                        got = self.reach(o, d, tree, far) if mine and d.length > 1e-6 else 0.0
                        for c in mine:
                            near[c] = max(near.get(c, 0.0), got)
            for (i, j), x in near.items():
                raw[i][j] = x
            for i in range(rows):
                found = raw[i][:]
                for j in range(cols):
                    if found[j] > 0.0:
                        continue
                    for k in range(1, cols):
                        beside = [found[n % cols] if closed else (found[n] if 0 <= n < cols else 0.0) for n in (j - k, j + k)]
                        beside = [x for x in beside if x > 0.0]
                        if beside:
                            raw[i][j] = sum(beside) / len(beside)
                            break
        still = [row[:] for row in raw]  # where the surface ends in the modelled pose
        swept = self.sweep(tree, on) if on is not None and self.poses else None
        if swept is not None:
            for i in range(rows):
                for j in range(cols):
                    if raw[i][j] > 0.0:
                        raw[i][j] = self._beyond(swept, at[i][j], way[i][j], raw[i][j])
        r = [row[:] for row in raw]
        left = (lambda j: (j - 1) % cols) if closed else (lambda j: max(0, j - 1))
        right = (lambda j: (j + 1) % cols) if closed else (lambda j: min(cols - 1, j + 1))
        for _ in range(smooth):
            new = [[0.0] * cols for _ in range(rows)]
            for i in range(rows):
                for j in range(cols):
                    if r[i][j] <= 0.0:
                        continue
                    beside = [r[i][left(j)], r[i][right(j)], r[max(0, i - 1)][j], r[min(rows - 1, i + 1)][j]]
                    new[i][j] = max(raw[i][j], (2 * r[i][j] + sum(x if x > 0.0 else r[i][j] for x in beside)) / 6)
            r = new
        room = [[gap(i, j) if callable(gap) else gap for j in range(cols)] for i in range(rows)]
        dist = [[0.0] * cols for _ in range(rows)]
        for i in range(rows):
            for j in range(cols):
                d = r[i][j] + room[i][j] if r[i][j] > 0.0 else 0.0
                if design is not None:
                    d = max(d, design(i, j))
                dist[i][j] = min(d, cap(i, j)) if cap is not None else d
        moved = [[0.0] * cols for _ in range(rows)]
        for _ in range(4 if guard else 0):
            pushed = False
            for i, j in cells:
                for u, v in ((0.5, 0.5), (0.0, 0.5), (1.0, 0.5), (0.5, 0.0), (0.5, 1.0), (0.25, 0.25), (0.25, 0.75), (0.75, 0.25), (0.75, 0.75)):
                    corners, w, o, d = between(i, j, u, v)
                    if d.length < 1e-6:
                        continue
                    d.normalize()
                    got = self.reach(o, d, tree, far)
                    if got <= 0.0 or got > sum(still[a][b] * x for (a, b), x in zip(corners, w)) + guard:
                        continue  # nothing there, or something else
                    if swept is not None:
                        got = self._beyond(swept, o, d, got)
                    plate = sum(((at[a][b] + way[a][b] * dist[a][b]) * x for (a, b), x in zip(corners, w)), Vector())
                    short = got + min(clear, sum(room[a][b] * x for (a, b), x in zip(corners, w))) - (plate - o).dot(d)
                    if short <= 1e-5:
                        continue
                    whole = sum(x * x for x in w)
                    for (a, b), x in zip(corners, w):
                        step = min(short * x / whole, guard - moved[a][b], (cap(a, b) - dist[a][b]) if cap is not None else 1.0)
                        if step > 0.0:
                            moved[a][b] += step
                            dist[a][b] += step
                            pushed = True
            if not pushed:
                break
        if upright:
            for j in range(cols):
                furthest = max(dist[i][j] for i in range(rows))
                for i in range(rows):
                    dist[i][j] = furthest
        lost = sum(1 for i in range(rows) for j in range(cols) if dist[i][j] <= 0.0 and (cap is None or cap(i, j) > 0.0))
        if lost:
            print("WARNING fit (%s): %d of %d points found nothing to stand on" % (tree, lost, rows * cols))
        if self.trace:
            print("FIT %s on %s %dx%d, %d rays met nothing; millimetres along the rays | of them moved out to clear the cells | further in other poses:"
                  % (tree, on, rows, cols, missed))
            for i in range(rows):
                print("   " + " ".join("%4.0f" % (1000 * d) for d in dist[i]) + "   | " + " ".join("%2.0f" % (1000 * m) for m in moved[i])
                      + "   | " + " ".join("%2.0f" % (1000 * (a - b)) for a, b in zip(raw[i], still[i])))
        pts = [[at[i][j] + way[i][j] * dist[i][j] for j in range(cols)] for i in range(rows)]
        return Grid(pts, way)

    def plate(self, slot, bone, grid, look="steel", keep=None, closed=False, thick=0.008, rims="all", back=False,
              other=None, share=0.0, pair=False, weights=None):
        """One plate from a grid. look: a name of LOOKS or a function of the cell (i, j). keep(i, j): which cells
        exist. rims: "all", or the sides that get an inward strip where the plate ends ("first" / "last" row,
        "left" / "right" column; holes cut by keep count by the side of the cell they open). back: also the
        inner face (what is seen from both sides: cloth, a standing flange). weights(object) hangs the plate
        itself (one that is not rigid) in place of bone, other and share."""
        pts, dirs = grid.pts, grid.dirs
        rows, cols = grid.rows, grid.cols
        cells = {(i, j) for i in range(rows - 1) for j in range(cols if closed else cols - 1) if keep is None or keep(i, j)}
        bm = bmesh.new()
        lk, rm = bm.faces.layers.int.new("look"), bm.faces.layers.int.new("rim")
        outer, inner = {}, {}

        def vo(i, j):
            j %= cols
            if (i, j) not in outer:
                outer[(i, j)] = bm.verts.new(pts[i][j])
            return outer[(i, j)]

        def vi(i, j):
            j %= cols
            if (i, j) not in inner:
                inner[(i, j)] = bm.verts.new(pts[i][j] - dirs[i][j] * thick)
            return inner[(i, j)]

        def face(verts, way, kind, rim):
            if len({tuple(v.co) for v in verts}) < 3:
                return
            try:
                f = bm.faces.new(verts)
            except ValueError:
                return
            f.normal_update()
            if f.normal.dot(way) < 0:
                f.normal_flip()
            f[lk], f[rm] = LOOKS.index(kind), rim

        for (i, j) in sorted(cells):
            q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            kind = look(i, j) if callable(look) else look
            way = sum((dirs[a][b % cols] for a, b in q), Vector())
            middle = sum((pts[a][b % cols] for a, b in q), Vector()) / 4
            at = [pts[a][b % cols] for a, b in q]
            turn = 1 if ((at[1] + at[3]) - (at[0] + at[2])).dot(way) > 0 else 0  # split along the diagonal that stands further out
            for t in ((turn, turn + 1, turn + 2), (turn, turn + 2, turn + 3)):
                face([vo(*q[c % 4]) for c in t], way, kind, FACE)
                if back:
                    face([vi(*q[c % 4]) for c in t], -way, kind, INSIDE)
            sides = (("first", (i - 1, j)), ("right", (i, (j + 1) % cols if closed else j + 1)), ("last", (i + 1, j)), ("left", (i, (j - 1) % cols if closed else j - 1)))
            for k, (side, beyond) in enumerate(sides):
                if beyond in cells or not (rims == "all" or side in rims):
                    continue
                a, b = q[k], q[(k + 1) % 4]
                edge = (pts[a[0]][a[1] % cols] + pts[b[0]][b[1] % cols]) / 2
                face([vo(*a), vi(*a), vi(*b), vo(*b)], edge - middle, kind, EDGE)
        return self._done(slot, bm, bone, other, share, pair, weights)

    def rivets(self, slot, bone, spots, size=0.012, high=0.005, look="trim", other=None, share=0.0, pair=False, weights=None):
        """Small pyramids at spots [(point, the way out of the plate)]."""
        bm = bmesh.new()
        lk = bm.faces.layers.int.new("look")
        bm.faces.layers.int.new("rim")
        for p, n in spots:
            n = Vector(n).normalized()
            u = n.orthogonal().normalized()
            v = n.cross(u)
            base = [bm.verts.new(Vector(p) + (u * cu + v * cv) * size * 0.5 - n * 0.001) for cu, cv in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
            top = bm.verts.new(Vector(p) + n * high)
            for k in range(4):
                f = bm.faces.new((base[k], base[(k + 1) % 4], top))
                f.normal_update()
                if f.normal.dot(n) < 0:
                    f.normal_flip()
                f[lk] = LOOKS.index(look)
        return self._done(slot, bm, bone, other, share, pair, weights)

    def loose(self, slot, o, look, pair=False):
        """Takes a finished mesh object (hung on its bones already) into the set. look: a name of LOOKS, or a
        function of a face (a bmesh face) -> a name."""
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.normal_update()
        lk = bm.faces.layers.int.get("look") or bm.faces.layers.int.new("look")
        rm = bm.faces.layers.int.get("rim") or bm.faces.layers.int.new("rim")
        for f in bm.faces:
            f[lk], f[rm] = LOOKS.index(look(f) if callable(look) else look), FACE
        bm.to_mesh(o.data)
        bm.free()
        self.paint(o)
        self.made.setdefault(slot, []).append((o, pair))
        return o

    def _done(self, slot, bm, bone, other, share, pair, weights):
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0004)  # rows that end in one point
        me = bpy.data.meshes.new(slot)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(slot, me)
        bpy.context.collection.objects.link(o)
        me.materials.append(self.mat)
        if weights is not None:
            weights(o)
        else:
            self.weigh(o, bone, other, share)
        self.paint(o)
        self.made.setdefault(slot, []).append((o, pair))
        return o

    def finish(self, join):
        """{slot: one object}: every paired plate gets its twin on the right, then a slot's plates are joined."""
        out = {}
        for slot, parts in self.made.items():
            objs = []
            for o, pair in parts:
                objs.append(o)
                if pair:
                    objs.append(mirror(o))
            out[slot] = join(objs, slot)
        return out


def mirror(o):
    """The same piece on the figure's other side, on the other side's bones."""
    twin = o.copy()
    twin.data = o.data.copy()
    bpy.context.collection.objects.link(twin)
    bm = bmesh.new()
    bm.from_mesh(twin.data)
    for v in bm.verts:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(twin.data)
    bm.free()
    names = {g.name: g.name[:-2] + ("_r" if g.name.endswith("_l") else "_l") for g in twin.vertex_groups if g.name.endswith(("_l", "_r"))}
    for g in twin.vertex_groups:
        if g.name in names:
            g.name = "tmp_" + g.name
    for g in twin.vertex_groups:
        if g.name.startswith("tmp_"):
            g.name = names[g.name[4:]]
    return twin
