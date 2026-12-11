"""Animals T1-T6 built from code (D-299): hare, later deer, boar, wolf, bear, wisent.

blender -b -P tools/models/gen_animals.py -- game/assets/animals [--only hare] [--render sheet.png]

Every animal is drawn over its reference sheet (concept-art/referencje/ref_zwierze_*_a.jpg, left side view):
shapes are given in pixels of that view and turned into metres by `Sheet`. An animal is a set of closed
shells (torso, head, ears, legs...), each a loft of rings along a path in the side plane; left/right parts
are mirrored. Flat shaded, colours in the vertex attribute "Col" (linear values, so the imported glTF
material shows them as painted), no UVs, one material. Front looks along -Y, feet stand on z = 0.

Every shell is tagged with the bone it will follow (face layer "bone"), ready for the skeleton step.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "game/assets/animals"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else []

SUN = Vector((-0.45, -0.5, 0.74)).normalized()
BONES = ["root", "spine", "chest", "neck", "head", "ear_l", "ear_r", "tail",
         "front_upper_l", "front_lower_l", "front_foot_l", "front_upper_r", "front_lower_r", "front_foot_r",
         "hind_upper_l", "hind_lower_l", "hind_foot_l", "hind_upper_r", "hind_lower_r", "hind_foot_r"]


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

    def loft(self, path, color, bone, n=8, mirror=False, cap=0.35):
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
        self._tag(faces, color, bone)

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

    def _tag(self, faces, color, bone):
        for f in faces:
            f[self.bone] = BONES.index(bone)
        self.jobs.append((faces, color))

    def finish(self, name, material):
        bm = self.bm
        # Every shell is closed, so normals can be found per shell.
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        for faces, color in self.jobs:
            for f in faces:
                c = f.calc_center_median()
                base = color(c, f.normal) if callable(color) else color
                light = 0.86 + 0.2 * max(0.0, f.normal.dot(SUN)) + 0.06 * f.normal.z
                v = base * light * (1.0 + self.rng.uniform(-0.045, 0.045))
                for loop in f.loops:
                    loop[self.col] = linear(v) + (1.0,)
        lo = min(v.co.z for v in bm.verts)
        for v in bm.verts:
            v.co.z -= lo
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


def hare(seed=1):
    b = Builder(seed)
    s = Sheet(270, 700, 0.00136)  # 0.66 m nose to tail, ears reach 0.7 m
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

    def path(rows):
        return [(P(x, y, lat), hw * k, rt * k, rb * k) for x, y, lat, hw, rt, rb in rows]

    # Torso from the rump forward into the neck: (px, py of the centre, sideways, half width, radius up, down).
    b.loft(path([(476, 487, 0, 34, 36, 36), (455, 486, 0, 62, 66, 66), (410, 484, 0, 80, 82, 84),
                 (350, 479, 0, 82, 83, 84), (290, 481, 0, 74, 74, 76), (243, 484, 0, 64, 65, 68),
                 (205, 474, 0, 56, 59, 68)]), fur, "spine", n=10)
    b.loft(path([(215, 470, 0, 54, 56, 66), (186, 446, 0, 50, 52, 64), (166, 414, 0, 46, 46, 54),
                 (152, 388, 0, 40, 40, 44)]), fur, "neck", n=10, cap=0.1)

    def face(c, n):
        """Head: cream chin, muzzle and cheeks low at the front, darker bridge of the nose."""
        if n.z < -0.4 or (c.y < -0.2 and c.z < 0.4):
            return pal["cream"]
        if n.z > 0.75 and abs(c.x) < 0.025:
            return pal["back2"]
        return pal["back"] if n.z > 0.2 else pal["flank"]

    b.loft(path([(202, 376, 0, 36, 42, 38), (172, 368, 0, 57, 68, 58), (136, 373, 0, 59, 66, 58),
                 (104, 391, 0, 49, 50, 47), (80, 407, 0, 36, 34, 34), (64, 417, 0, 23, 22, 22)]),
           face, "head", n=10, cap=0.3)
    b.dome(P(58, 415), Vector((0, -1, 0.25)), 9 * k, 5 * k, pal["nose"], "head", n=5)

    for mirror in (False, True):
        side = "r" if mirror else "l"
        # Eye on the side of the head, in a pale ring.
        out = Vector((1, -0.25, 0.15))
        b.dome(P(126, 356, 53), out, 21 * k, 4 * k, pal["foot"], "head", n=7, mirror=mirror, squash=0.85)
        b.dome(P(126, 356, 55), out, 16 * k, 10 * k, pal["eye"], "head", n=7, mirror=mirror, squash=0.92)
        b.dome(P(121, 351, 62), out, 4.5 * k, 3 * k, pal["white"], "head", n=4, mirror=mirror)
        b.ear(P(184, 322, 24), P(222, 160, 70), Vector((0.5, -0.85, 0.1)), 38 * k, 19 * k,
              {"back": pal["back"], "rim": pal["rim"], "inside": pal["pink"], "tip": pal["black"]},
              "ear_" + side, mirror=mirror)
        # Front leg: shoulder inside the chest, straight leg, round paw forward.
        b.loft(path([(220, 500, 40, 24, 30, 30), (230, 558, 41, 21, 24, 24), (236, 604, 42, 18, 20, 20)]),
               pal["leg"], "front_upper_" + side, n=6, mirror=mirror)
        b.loft(path([(236, 590, 42, 17, 19, 19), (235, 640, 43, 16, 17, 17), (233, 676, 43, 16, 17, 17)]),
               pal["leg"], "front_lower_" + side, n=6, mirror=mirror)
        b.loft(path([(248, 680, 43, 16, 16, 19), (220, 680, 44, 21, 18, 19), (194, 685, 44, 21, 14, 14),
                     (180, 690, 44, 15, 9, 9)]), pal["foot"], "front_foot_" + side, n=6, mirror=mirror)
        # Hind leg folded in a Z: big thigh, shin back down to the hock, long foot forward.
        b.loft(path([(452, 446, 60, 24, 28, 28), (428, 484, 72, 34, 62, 60), (400, 530, 76, 34, 60, 62),
                     (374, 568, 76, 25, 32, 34)]), lambda c, n: pal["back"] if c.z > 0.24 else pal["flank"],
               "hind_upper_" + side, n=8, mirror=mirror)
        b.loft(path([(378, 558, 78, 22, 27, 27), (414, 604, 82, 18, 21, 21), (448, 642, 84, 16, 18, 18)]),
               pal["leg"], "hind_lower_" + side, n=6, mirror=mirror)
        b.loft(path([(460, 646, 84, 15, 16, 16), (424, 664, 86, 19, 18, 18), (380, 678, 88, 21, 17, 19),
                     (344, 688, 88, 16, 10, 10)]), pal["foot"], "hind_foot_" + side, n=6, mirror=mirror)

    # Tail: a short tuft, black on top, white underneath.
    b.loft(path([(474, 474, 0, 18, 18, 18), (500, 496, 0, 27, 25, 23), (524, 516, 0, 21, 17, 15),
                 (538, 528, 0, 8, 6, 6)]), lambda c, n: pal["black"] if n.z > 0.15 else pal["white"], "tail", n=6)
    return b


ANIMALS = {"hare": hare}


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


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material("Animal")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    objects = []
    for name, build in ANIMALS.items():
        if ONLY and name not in ONLY:
            continue
        o = build().finish(name.capitalize(), mat)
        objects.append(o)
        print("%-10s tris: %d  size (m): %.2f x %.2f x %.2f" % (
            o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), o.dimensions.x, o.dimensions.y, o.dimensions.z))
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True,
                                  export_yup=True, export_colors=True, export_normals=True, export_texcoords=False,
                                  export_apply=True)
    if RENDER:
        render(RENDER, objects)


if __name__ == "__main__":
    main()
