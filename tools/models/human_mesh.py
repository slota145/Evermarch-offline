"""Building blocks of the people made by gen_human.py (D-382).

A figure is first "clay": closed shapes (lofts of cross-sections, ellipsoids) laid into each other and fused
into one dense skin (voxel remesh), in the pose its reference sheet is drawn in. The game's meshes are cut out of
that skin and collapsed to their triangle budgets. Everything is modelled in the sheet's pose; `to_rest` takes it
back to the armature's T-pose so that the armature, posed like the sheet, shows exactly what was modelled.

Coordinates: metres, front is -Y, up is +Z, the figure's left is +X.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


def hexc(h):
    """A colour as it is stored in the vertices: linear (the game takes them as they are)."""
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return Vector([x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c])


def curve(keys):
    """A smooth function through keys [(t, value or tuple)] (held before the first and after the last key);
    no overshoot between two keys of the same value."""
    keys = sorted((float(t), tuple(v) if isinstance(v, (tuple, list)) else (float(v),)) for t, v in keys)
    ts = [k[0] for k in keys]
    vs = np.array([k[1] for k in keys], dtype=float)
    n = len(ts)
    m = np.zeros_like(vs)
    for i in range(n):
        if 0 < i < n - 1:
            d0, d1 = (vs[i] - vs[i - 1]) / (ts[i] - ts[i - 1]), (vs[i + 1] - vs[i]) / (ts[i + 1] - ts[i])
            m[i] = np.where(d0 * d1 > 0, 2 * d0 * d1 / (d0 + d1 + 1e-12), 0.0)  # harmonic mean: monotone between keys
        elif n > 1:
            j = 1 if i == 0 else n - 1
            m[i] = (vs[j] - vs[j - 1]) / (ts[j] - ts[j - 1])
    single = vs.shape[1] == 1

    def f(t):
        if t <= ts[0]:
            out = vs[0]
        elif t >= ts[-1]:
            out = vs[-1]
        else:
            i = max(j for j in range(n - 1) if ts[j] <= t)
            h = ts[i + 1] - ts[i]
            u = (t - ts[i]) / h
            out = ((2 * u ** 3 - 3 * u ** 2 + 1) * vs[i] + (u ** 3 - 2 * u ** 2 + u) * h * m[i]
                   + (-2 * u ** 3 + 3 * u ** 2) * vs[i + 1] + (u ** 3 - u ** 2) * h * m[i + 1])
        return float(out[0]) if single else out
    return f


def section(c, u, v, a_out, a_in, b_front, b_back, power=2.0, n=40):
    """Points of a cross-section round c: a superellipse with its own half size in each of the four directions
    (+u, -u, +v, -v). power 2 = an ellipse, more = boxier."""
    out = []
    for k in range(n):
        ang = 2 * math.pi * k / n
        cx, sy = math.cos(ang), math.sin(ang)
        x = (a_out if cx >= 0 else a_in) * math.copysign(abs(cx) ** (2.0 / power), cx)
        y = (b_front if sy >= 0 else b_back) * math.copysign(abs(sy) ** (2.0 / power), sy)
        out.append(c + u * x + v * y)
    return out


class Clay:
    """Closed shapes that become one skin. While `both` is set, what is laid (the figure's left side, x > 0)
    is also laid mirrored on the right."""

    def __init__(self):
        self.bm = bmesh.new()
        self.both = False

    def rings(self, rings, matrix=None):
        """A closed tube through rings of points (all of one length), capped flat at both ends."""
        m = matrix or Matrix.Identity(4)
        for mirror in ((False, True) if self.both else (False,)):
            pts = [[m @ p for p in ring] for ring in rings]
            if mirror:
                pts = [[Vector((-p.x, p.y, p.z)) for p in ring] for ring in pts]
            vs = [[self.bm.verts.new(p) for p in ring] for ring in pts]
            n = len(vs[0])
            flip = self._handed([v.co for v in vs[0]], vs[1][0].co - vs[0][0].co) < 0
            for a, b in zip(vs[:-1], vs[1:]):
                for k in range(n):
                    q = [a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]]
                    self.bm.faces.new(q[::-1] if flip else q)
            self.bm.faces.new(vs[0] if flip else vs[0][::-1])
            self.bm.faces.new(vs[-1][::-1] if flip else vs[-1])

    @staticmethod
    def _handed(ring, along):
        c = sum(ring, Vector()) / len(ring)
        normal = sum(((ring[k] - c).cross(ring[(k + 1) % len(ring)] - c) for k in range(len(ring))), Vector())
        return normal.dot(along)

    def loft(self, stations, u=(1, 0, 0), v=(0, -1, 0), n=40, step=0.008, caps=(0.0, 0.0), matrix=None):
        """A shape through cross-sections, all parallel to the plane of u and v.
        stations: [(centre, a_out, a_in, b_front, b_back[, power])]: half sizes toward +u, -u, +v, -v; smooth in
        between. caps: how far the ends are rounded off beyond the first and the last station (0 = cut flat)."""
        u, v = Vector(u).normalized(), Vector(v).normalized()
        cs = [Vector(s[0]) for s in stations]
        ts = [0.0]
        for a, b in zip(cs[:-1], cs[1:]):
            ts.append(ts[-1] + max(1e-4, (b - a).length))
        f = curve([(t, tuple(c) + tuple(s[1:5]) + (s[5] if len(s) > 5 else 2.0,)) for t, c, s in zip(ts, cs, stations)])
        count = max(2, int(math.ceil(ts[-1] / step)) + 1)
        rings = []
        for k in range(count):
            p = f(ts[-1] * k / (count - 1))
            rings.append(section(Vector(p[:3]), u, v, p[3], p[4], p[5], p[6], p[7], n))
        for end, cap in ((0, caps[0]), (-1, caps[1])):
            if cap <= 0:
                continue
            p = f(0.0 if end == 0 else ts[-1])
            way = (cs[0] - cs[1]).normalized() if end == 0 else (cs[-1] - cs[-2]).normalized()
            extra = []
            for j in range(1, 8):
                ang = 0.5 * math.pi * j / 7.3
                d, s = cap * math.sin(ang), math.cos(ang)
                extra.append(section(Vector(p[:3]) + way * d, u, v, p[3] * s, p[4] * s, p[5] * s, p[6] * s, p[7], n))
            rings = extra[::-1] + rings if end == 0 else rings + extra
        self.rings(rings, matrix)

    def blob(self, centre, radii, turn=None, matrix=None, power=2.0):
        """An ellipsoid (power > 2: with flatter sides); turn = a rotation matrix or Euler degrees (x, y, z)."""
        if turn is not None and not isinstance(turn, Matrix):
            turn = (Matrix.Rotation(math.radians(turn[2]), 4, "Z") @ Matrix.Rotation(math.radians(turn[1]), 4, "Y")
                    @ Matrix.Rotation(math.radians(turn[0]), 4, "X"))
        m = (matrix or Matrix.Identity(4)) @ Matrix.Translation(centre) @ (turn or Matrix.Identity(4))
        rings = []
        steps = 14
        for i in range(1, steps):
            a = math.pi * i / steps
            cz = math.cos(a)
            zz = math.copysign(abs(cz) ** (2.0 / power), cz)
            s = math.sin(a) ** (2.0 / power)
            rings.append(section(Vector((0, 0, radii[2] * zz)), Vector((1, 0, 0)), Vector((0, 1, 0)),
                                 radii[0] * s, radii[0] * s, radii[1] * s, radii[1] * s, power, 28))
        self.rings(rings, m)

    def limb(self, a, b, ra, rb, matrix=None):
        """A round bar from a to b."""
        a, b = Vector(a), Vector(b)
        w = (b - a).normalized()
        u = w.orthogonal().normalized()
        v = w.cross(u)
        self.loft([(a, ra, ra, ra, ra), (b, rb, rb, rb, rb)], u, v, n=20, caps=(ra, rb), matrix=matrix)

    def fuse(self, name, voxel=0.006, smooth=6, factor=0.5, keep=None):
        """One closed, mirror-symmetric skin out of everything laid so far. keep(points) -> 0..1 per point: how
        much of the smoothing a place is spared (a face keeps its features, a trunk loses its seams)."""
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        me.remesh_voxel_size = voxel
        me.remesh_voxel_adaptivity = 0.0
        bpy.ops.object.voxel_remesh()
        if smooth:
            relax(o, smooth, factor, keep)
        symmetrise(o)
        return o


def relax(o, iterations, factor=0.5, keep=None):
    """Every vertex moves toward the middle of its neighbours (seams between fused shapes melt away)."""
    me = o.data
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    edges = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", edges)
    a, b = edges.reshape(-1, 2).T
    count = np.bincount(a, minlength=n) + np.bincount(b, minlength=n)
    w = factor * (1.0 - (keep(co) if keep else 0.0)) * np.ones(n)
    for _ in range(iterations):
        total = np.zeros_like(co)
        np.add.at(total, a, co[b])
        np.add.at(total, b, co[a])
        co = co + w[:, None] * (total / np.maximum(count, 1)[:, None] - co)
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def symmetrise(o):
    """Keeps the left half (x > 0) and mirrors it."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, 0), plane_no=(-1, 0, 0), clear_outer=True)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.mirror(bm, geom=geom, axis="X", merge_dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data)
    bm.free()


def tri_count(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def world_tris(objects):
    """(N, 3, 3) triangles of the objects as they stand (modifiers applied)."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objects:
        e = o.evaluated_get(dg)
        mesh = e.to_mesh()
        mesh.calc_loop_triangles()
        co = np.empty(len(mesh.vertices) * 3)
        mesh.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        m = np.array(e.matrix_world)
        co = co @ m[:3, :3].T + m[:3, 3]
        idx = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", idx)
        out.append(co[idx.reshape(-1, 3)])
        e.to_mesh_clear()
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


# ---- from the dense skin to the game's pieces --------------------------------------------------------------------
def _active(o):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)


def arrays(o):
    """(points (N, 3), triangles (M, 3)) of a mesh object."""
    me = o.data
    me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    tri = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("vertices", tri)
    return co.reshape(-1, 3), tri.reshape(-1, 3).astype(np.int64)


def points(o):
    co = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def set_points(o, co):
    o.data.vertices.foreach_set("co", np.asarray(co, dtype=float).ravel())
    o.data.update()


def mesh(name, co, tri, mat=None):
    """A mesh object from points and faces (lists of indices)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(co).tolist(), [], tri.tolist() if hasattr(tri, "tolist") else list(tri))
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    if mat is not None:
        me.materials.append(mat)
    return o


def clip(co, tri, f):
    """The part of a triangle mesh where the field f (a value per point) is not negative, cut along f = 0."""
    f = np.asarray(f, dtype=float)
    inside = f >= 0
    count = inside[tri].sum(axis=1)
    made, new, faces = {}, [], []
    n = len(co)

    def cross(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in made:
            made[key] = n + len(new)
            new.append(co[a] + (co[b] - co[a]) * (f[a] / (f[a] - f[b])))
        return made[key]

    for a, b, c in tri[(count > 0) & (count < 3)].tolist():
        while not (inside[a] and not inside[c]):  # turned until a is in and c is out
            a, b, c = b, c, a
        if inside[b]:
            ac, bc = cross(a, c), cross(b, c)
            faces += [(a, b, bc), (a, bc, ac)]
        else:
            faces.append((a, cross(a, b), cross(a, c)))
    tri = np.concatenate([tri[count == 3], np.array(faces, dtype=np.int64).reshape(-1, 3)])
    co = np.concatenate([co, np.array(new, dtype=float).reshape(-1, 3)])
    used, where = np.unique(tri, return_inverse=True)
    return co[used], where.reshape(-1, 3)


def decimate(o, tris, symmetric=False):
    """Collapses a mesh to about `tris` triangles (mirror-symmetric if asked)."""
    count = tri_count(o)
    if count > tris:
        _active(o)
        mod = o.modifiers.new("dec", "DECIMATE")
        mod.ratio = tris / count
        mod.use_symmetry, mod.symmetry_axis, mod.use_collapse_triangulate = symmetric, "X", True
        bpy.ops.object.modifier_apply(modifier="dec")
    return o


def mirrored(o, name):
    """A copy of an object's mesh on the other side of x = 0."""
    co, tri = arrays(o)
    return mesh(name, co * np.array([-1.0, 1.0, 1.0]), tri[:, ::-1], o.data.materials[0] if o.data.materials else None)


class Field:
    """Values kept at the points of a triangle mesh (skin weights), read back anywhere on its surface."""

    def __init__(self, co, tri, values):
        self.co, self.tri, self.values = co, tri, values
        self.tree = BVHTree.FromPolygons(co.tolist(), tri.tolist())

    def nearest(self, pts):
        """The surface's points nearest to pts, the surface's normals there and the faces they lie in."""
        near, normal, idx = np.empty((len(pts), 3)), np.empty((len(pts), 3)), np.empty(len(pts), dtype=np.int64)
        for i, p in enumerate(pts):
            near[i], normal[i], idx[i], _d = self.tree.find_nearest(Vector(p))
        return near, normal, idx

    def at(self, pts):
        near, _normal, idx = self.nearest(pts)
        a, b, c = (self.co[self.tri[idx, k]] for k in range(3))
        v0, v1, v2 = b - a, c - a, near - a
        d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
        d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
        den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
        v, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
        bary = np.clip(np.stack([1 - v - w, v, w], axis=1), 0.0, 1.0)
        bary /= bary.sum(axis=1, keepdims=True)
        return sum(bary[:, k:k + 1] * self.values[self.tri[idx, k]] for k in range(3))


def set_weights(o, names, w, limit=4):
    """Vertex groups from an (N, bones) table: the strongest `limit` bones of every point, summing to one."""
    w = np.array(w, dtype=float)
    if w.shape[1] > limit:
        np.put_along_axis(w, np.argsort(-w, axis=1)[:, limit:], 0.0, axis=1)
    w[w < 0.02] = 0.0
    w /= w.sum(axis=1, keepdims=True)
    for g in list(o.vertex_groups):
        o.vertex_groups.remove(g)
    for j, name in enumerate(names):
        rows = np.nonzero(w[:, j])[0]
        if len(rows):
            g = o.vertex_groups.new(name=name)
            for i in rows.tolist():
                g.add([i], float(w[i, j]), "REPLACE")
    return w


def get_weights(o, names):
    w = np.zeros((len(o.data.vertices), len(names)))
    own = [names.index(g.name) for g in o.vertex_groups]
    for v in o.data.vertices:
        for g in v.groups:
            w[v.index, own[g.group]] = g.weight
    return w


def to_rest(o, names, moved):
    """Takes a piece from the pose it was modelled in to the armature's rest pose: every point goes back through
    its own blend of the bones' moves (moved: (bones, 4, 4)), so the armature, posed again, puts it where it was."""
    w = get_weights(o, names)
    total = w.sum(axis=1, keepdims=True)
    if (total < 1e-6).any():
        raise ValueError("%s: %d points hang on no bone" % (o.name, int((total < 1e-6).sum())))
    blend = np.einsum("vb,bij->vij", w / total, np.asarray(moved))
    co = points(o)
    rest = np.linalg.solve(blend, np.concatenate([co, np.ones((len(co), 1))], axis=1)[:, :, None])[:, :3, 0]
    set_points(o, rest)


def swell(o, by, skin):
    """Moves every point out along the normal of the skin (a Field) under it: by = metres, or a function of the
    points (N, 3) -> (N,)."""
    co = points(o)
    _near, normal, _idx = skin.nearest(co)
    d = by(co) if callable(by) else by
    set_points(o, co + normal * np.reshape(d * np.ones(len(co)), (-1, 1)))


def weld(o, dist):
    """Merges points closer than dist (the slivers a cut leaves)."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=dist)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def rim(o, skin, sink=0.005, layer="rim"):
    """Gives an open shell its thickness where it ends: a strip from every open edge down into the skin (a Field)
    under it, `sink` metres deep. The strip's faces are marked in the face layer `layer`; the new points take the
    weights of the edge they hang from."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    deform = bm.verts.layers.deform.verify()
    mark = bm.faces.layers.int.get(layer) or bm.faces.layers.int.new(layer)
    edges = [e for e in bm.edges if e.is_boundary]
    ends = list({v for e in edges for v in e.verts})
    near, normal, _idx = skin.nearest(np.array([v.co[:] for v in ends]))
    twins = {}
    for v, p, n in zip(ends, near, normal):
        t = bm.verts.new(Vector(p - n * sink))
        for k, x in v[deform].items():
            t[deform][k] = x
        twins[v] = t
    for e in edges:
        loop = e.link_loops[0]
        a, b = loop.vert, loop.link_loop_next.vert
        bm.faces.new((b, a, twins[a], twins[b]))[mark] = 1
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def colour(o, pick):
    """Flat colours: pick(polygon) -> rgb (linear), written to the corner attribute "Col"."""
    me = o.data
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = col
    me.color_attributes.render_color_index = 0
    for p in me.polygons:
        p.use_smooth = False
        c = tuple(pick(p)) + (1.0,)
        for li in p.loop_indices:
            col.data[li].color = c


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for x in objs:
        x.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    objs[0].name = objs[0].data.name = name
    return objs[0]


def surface(objs):
    """One BVH tree of several objects as they stand."""
    verts, polys = [], []
    for o in objs:
        n = len(verts)
        verts += [o.matrix_world @ v.co for v in o.data.vertices]
        polys += [[n + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)
