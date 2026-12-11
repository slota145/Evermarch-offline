"""Generates the low-poly wooden fence kit (game/assets/models/fences.glb).

Reference: concept-art/referencje/ref_plot.jpg

Run headless:  blender -b -P tools/models/gen_fences.py -- [out.glb] [--render out.png]

Objects (each stands on z = 0, a segment runs along X, 2 m from end to end, 1 m high):
  Fence_Straight   two posts, two rails
  Fence_Crooked    weathered: leaning posts, sagging rails
  Fence_Broken     top rail cracked, bottom rail snapped in the middle
  Fence_Corner     one post with rail stubs along +X and +Y
  Fence_Post       a lone post (ends of a run)
  Fence_Run, Fence_Run_Crooked, Fence_Run_Broken
                   pieces of a long fence placed every 2 m: one post at the left end (x = -1)
                   and rails from -1 to +1, so neighbours share a post; a Fence_Post closes the run
Colours are painted per face into vertex colours (attribute "Col", sRGB values, flat
shaded), one material "Wood". Everything is seeded: same output every run.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "game/assets/models/fences.glb"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""

WOOD = Vector((0.62, 0.40, 0.21))
WOOD_LIGHT = Vector((0.76, 0.53, 0.29))
WOOD_DARK = Vector((0.43, 0.26, 0.13))
END_GRAIN = Vector((0.80, 0.62, 0.38))

POST_H = 1.08
POST_W = 0.23
RAIL_H = 0.17
RAIL_T = 0.10
RAIL_Z = (0.36, 0.76)
POST_X = 0.74  # posts stand this far from the middle; rails stick out past them
HALF_LEN = 1.0


def lerp(a: Vector, b: Vector, t: float) -> Vector:
    return a + (b - a) * max(0.0, min(1.0, t))


def col_layer(bm):
    return bm.loops.layers.float_color.get("Col") or bm.loops.layers.float_color.new("Col")


def paint_face(bm, face, color):
    layer = col_layer(bm)
    for loop in face.loops:
        loop[layer] = (color.x, color.y, color.z, 1.0)


def beam(bm, rng, points, width, height, up=Vector((0, 0, 1)), wobble=0.0, end_grain=(True, True),
         taper_end=1.0, chamfer=0.25, uneven=0.0):
    """A wooden beam along `points` (a polyline): octagon-ish cross-sections (a
    rectangle with chamfered edges), size jittered per section. Returns new faces."""
    rings = []
    n = len(points)
    for i, p in enumerate(points):
        a = points[max(i - 1, 0)]
        b = points[min(i + 1, n - 1)]
        fwd = (b - a).normalized()
        side = fwd.cross(up).normalized()
        upv = side.cross(fwd).normalized()
        t = i / (n - 1)
        scale = 1.0 + (taper_end - 1.0) * t
        w = width * 0.5 * scale * (1.0 + rng.uniform(-wobble, wobble))
        h = height * 0.5 * scale * (1.0 + rng.uniform(-wobble, wobble))
        c = min(w, h) * chamfer
        shape = [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]
        ring = []
        for x, y in shape:
            # hand-cut ends: every corner of an end section sits a little further in or out
            cut = fwd * rng.uniform(-uneven, uneven) if i in (0, n - 1) else Vector((0, 0, 0))
            ring.append(bm.verts.new(p + side * x + upv * y + cut))
        rings.append(ring)
    faces = []
    edge_faces = set()
    for i in range(n - 1):
        for k in range(8):
            a, b = rings[i][k], rings[i][(k + 1) % 8]
            c, d = rings[i + 1][(k + 1) % 8], rings[i + 1][k]
            f = bm.faces.new((a, b, c, d))
            faces.append(f)
            if k % 2 == 1:
                edge_faces.add(f)  # chamfer strips: painted as worn, lighter edges
    caps = []
    if end_grain[0]:
        caps.append(bm.faces.new(list(reversed(rings[0]))))
    if end_grain[1]:
        caps.append(bm.faces.new(rings[-1]))
    base = lerp(WOOD, WOOD_DARK, rng.uniform(0.0, 0.35))
    for f in faces:
        f.normal_update()
        shade = lerp(base, WOOD_LIGHT, max(0.0, f.normal.z) * 0.5)
        shade = lerp(shade, WOOD_DARK, max(0.0, -f.normal.z) * 0.5)
        if f in edge_faces:
            shade = lerp(shade, WOOD_LIGHT, 0.6)
        else:
            shade = lerp(shade, WOOD_DARK, rng.choice((0.0, 0.1, 0.35, 0.6)))  # plank-to-plank grain patches
        # darker, damp wood near the ground
        shade = lerp(shade, WOOD_DARK, max(0.0, 0.22 - f.calc_center_median().z) * 2.2)
        paint_face(bm, f, shade * rng.uniform(0.94, 1.06))
    for f in caps:
        paint_face(bm, f, END_GRAIN * rng.uniform(0.92, 1.05))
    return faces + caps


def post(bm, rng, base: Vector, lean=Vector((0, 0, 0)), height=POST_H, width=POST_W):
    """A chunky post with a chamfered (bevelled) top."""
    top = base + Vector((0, 0, height)) + lean
    pts = [base.lerp(top, t) for t in (0.0, 0.3, 0.62, 0.9)]
    beam(bm, rng, pts, width, width, up=Vector((0, 1, 0)), wobble=0.07, end_grain=(False, False), chamfer=0.22)
    # bevelled cap: a short tapering piece on top
    beam(bm, rng, [pts[-1], top], width, width, up=Vector((0, 1, 0)), end_grain=(False, True), taper_end=0.66,
         chamfer=0.22)


def rail(bm, rng, x0, x1, z, y, sag=0.0, tilt=0.0, wobble=0.11, segs=5, caps=(True, True), end_drop=0.0):
    """A plank rail from x0 to x1 at height z (in front of the posts, at y)."""
    pts = []
    for i in range(segs + 1):
        t = i / segs
        x = x0 + (x1 - x0) * t
        dz = -sag * math.sin(math.pi * t) + tilt * (t - 0.5) + rng.uniform(-0.012, 0.012) - end_drop * t * t
        pts.append(Vector((x, y + rng.uniform(-0.006, 0.006), z + dz)))
    return beam(bm, rng, pts, RAIL_T, RAIL_H, wobble=wobble, end_grain=caps, chamfer=0.3, uneven=0.025)


def splinter(bm, rng, tip: Vector, back: Vector, z_spread, y):
    """Jagged broken end: a few thin wedges from `back` towards `tip`."""
    for k in range(3):
        zo = (k - 1) * z_spread
        length = rng.uniform(0.55, 1.0)
        a = back + Vector((0, 0, zo))
        b = a.lerp(tip + Vector((0, 0, zo * 0.6)), length)
        beam(bm, rng, [a, b], RAIL_T * 0.9, RAIL_H * 0.36, end_grain=(False, True), taper_end=0.12, chamfer=0.3)


def make_object(name, bm, material):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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
    bsdf.inputs["Roughness"].default_value = 0.9
    attr = m.node_tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    gamma = m.node_tree.nodes.new("ShaderNodeGamma")  # preview only: colours are sRGB values
    gamma.inputs["Gamma"].default_value = 2.2
    m.node_tree.links.new(attr.outputs["Color"], gamma.inputs["Color"])
    m.node_tree.links.new(gamma.outputs["Color"], bsdf.inputs["Base Color"])
    return m


RAIL_Y = -(POST_W * 0.5 + RAIL_T * 0.5) + 0.02  # rails sit on the front face of the posts


def straight(mat):
    rng = random.Random(3)
    bm = bmesh.new()
    for x in (-POST_X, POST_X):
        post(bm, rng, Vector((x, 0, 0)))
    for z in RAIL_Z:
        rail(bm, rng, -HALF_LEN, HALF_LEN, z, RAIL_Y, sag=0.012)
    return make_object("Fence_Straight", bm, mat)


def crooked(mat):
    rng = random.Random(8)
    bm = bmesh.new()
    post(bm, rng, Vector((-POST_X, 0, 0)), lean=Vector((-0.07, 0.03, 0)), height=1.0)
    post(bm, rng, Vector((POST_X, 0, 0)), lean=Vector((0.05, -0.05, 0)), height=1.06)
    rail(bm, rng, -HALF_LEN, HALF_LEN, RAIL_Z[1], RAIL_Y, sag=0.05, tilt=0.06, wobble=0.14)
    rail(bm, rng, -HALF_LEN, HALF_LEN, RAIL_Z[0], RAIL_Y, sag=-0.03, tilt=-0.07, wobble=0.14)
    return make_object("Fence_Crooked", bm, mat)


def broken(mat):
    rng = random.Random(21)
    bm = bmesh.new()
    for x in (-POST_X, POST_X):
        post(bm, rng, Vector((x, 0, 0)))
    # top rail: whole, with a notch (two pieces meeting at a crack)
    rail(bm, rng, -HALF_LEN, 0.22, RAIL_Z[1], RAIL_Y, sag=0.01, segs=3, caps=(True, True))
    rail(bm, rng, 0.2, HALF_LEN, RAIL_Z[1] - 0.012, RAIL_Y, sag=0.01, segs=3, caps=(True, True))
    # bottom rail: snapped, both halves hanging down towards the middle
    rail(bm, rng, -HALF_LEN, -0.3, RAIL_Z[0], RAIL_Y, segs=3, caps=(True, False), end_drop=0.1)
    splinter(bm, rng, Vector((-0.02, RAIL_Y, RAIL_Z[0] - 0.19)), Vector((-0.3, RAIL_Y, RAIL_Z[0] - 0.1)), 0.045, RAIL_Y)
    rail(bm, rng, HALF_LEN, 0.34, RAIL_Z[0], RAIL_Y, segs=3, caps=(True, False), end_drop=0.2)
    splinter(bm, rng, Vector((0.08, RAIL_Y, RAIL_Z[0] - 0.32)), Vector((0.34, RAIL_Y, RAIL_Z[0] - 0.2)), 0.045, RAIL_Y)
    return make_object("Fence_Broken", bm, mat)


def corner(mat):
    rng = random.Random(34)
    bm = bmesh.new()
    post(bm, rng, Vector((0, 0, 0)), width=POST_W * 1.12, height=POST_H + 0.03)
    for z in RAIL_Z:
        rail(bm, rng, -0.14, 0.55, z, RAIL_Y, segs=2)
    # rails along +Y: build along X, then turn the new vertices by 90 degrees
    before = set(bm.verts)
    for z in RAIL_Z:
        rail(bm, rng, -0.14, 0.55, z - 0.01, RAIL_Y, segs=2)
    new = [v for v in bm.verts if v not in before]
    for v in new:
        v.co = Vector((v.co.y, v.co.x, v.co.z))  # mirror across the diagonal: X run -> Y run
    return make_object("Fence_Corner", bm, mat)


def lone_post(mat):
    rng = random.Random(55)
    bm = bmesh.new()
    post(bm, rng, Vector((0, 0, 0)))
    return make_object("Fence_Post", bm, mat)


def run_piece(mat, name, seed, kind):
    """A piece of a long fence: post at x = -HALF_LEN, rails over the whole 2 m, so the
    next piece's post carries the other ends (no doubled posts in a run)."""
    rng = random.Random(seed)
    bm = bmesh.new()
    if kind == "crooked":
        post(bm, rng, Vector((-HALF_LEN, 0, 0)), lean=Vector((-0.04, 0.03, 0)), height=1.02)
        rail(bm, rng, -HALF_LEN, HALF_LEN, RAIL_Z[1], RAIL_Y, sag=0.05, tilt=0.05, wobble=0.14)
        rail(bm, rng, -HALF_LEN, HALF_LEN, RAIL_Z[0], RAIL_Y, sag=-0.03, tilt=-0.06, wobble=0.14)
    elif kind == "broken":
        post(bm, rng, Vector((-HALF_LEN, 0, 0)))
        rail(bm, rng, -HALF_LEN, 0.12, RAIL_Z[1], RAIL_Y, sag=0.01, segs=3)
        rail(bm, rng, 0.1, HALF_LEN, RAIL_Z[1] - 0.012, RAIL_Y, sag=0.01, segs=3)
        rail(bm, rng, -HALF_LEN, -0.35, RAIL_Z[0], RAIL_Y, segs=3, caps=(True, False), end_drop=0.1)
        splinter(bm, rng, Vector((-0.08, RAIL_Y, RAIL_Z[0] - 0.19)), Vector((-0.35, RAIL_Y, RAIL_Z[0] - 0.1)), 0.045, RAIL_Y)
        rail(bm, rng, HALF_LEN, 0.3, RAIL_Z[0], RAIL_Y, segs=3, caps=(True, False), end_drop=0.2)
        splinter(bm, rng, Vector((0.04, RAIL_Y, RAIL_Z[0] - 0.32)), Vector((0.3, RAIL_Y, RAIL_Z[0] - 0.2)), 0.045, RAIL_Y)
    else:
        post(bm, rng, Vector((-HALF_LEN, 0, 0)))
        for z in RAIL_Z:
            rail(bm, rng, -HALF_LEN, HALF_LEN, z, RAIL_Y, sag=0.012)
    return make_object(name, bm, mat)


def render(path):
    """Preview sheet like the reference: front, side and 3/4 views of every piece."""
    names = ["Fence_Straight", "Fence_Crooked", "Fence_Broken", "Fence_Corner"]
    originals = list(bpy.data.objects)
    for row, name in enumerate(names):
        src = bpy.data.objects[name]
        for col, (x, rot) in enumerate(((-4.6, (0, 0, 0)), (-1.6, (0, 0, math.radians(90))), (2.6, (0, 0, math.radians(-28))))):
            o = src.copy()
            bpy.context.collection.objects.link(o)
            # rows go away from the camera (+Y is up on the sheet); lift later rows to stack them on screen
            o.location = (x, 0, -row * 1.75)
            o.rotation_euler = rot
            if col == 2:
                o.rotation_mode = "ZXY"  # turn first, then tip towards the camera: a view from above
                o.rotation_euler = (math.radians(38), 0, math.radians(-32))
    for o in originals:
        o.hide_render = True
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.86, 0.86, 0.87, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.2
    sun.rotation_euler = (math.radians(55), math.radians(-15), math.radians(-35))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 11.5
    cam.location = (-0.6, -14, -2.1)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material("Wood")
    builds = [straight, crooked, broken, corner, lone_post,
              lambda m: run_piece(m, "Fence_Run", 61, "straight"),
              lambda m: run_piece(m, "Fence_Run_Crooked", 62, "crooked"),
              lambda m: run_piece(m, "Fence_Run_Broken", 63, "broken")]
    for build in builds:
        o = build(mat)
        print("%-15s tris: %d" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons)))
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_yup=True, export_colors=True,
                              export_normals=True, export_texcoords=False, export_apply=True)
    print("wrote", OUT)
    if RENDER:
        render(RENDER)


if __name__ == "__main__":
    main()
