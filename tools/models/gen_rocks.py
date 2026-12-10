"""Generates low-poly cliff rocks that stand at the foot of terrain cliffs (G2).

Run headless:  blender -b -P tools/models/gen_rocks.py -- [out dir] [--render sheet.png]

One .glb per model (the decor loader reads the first mesh of a file):
  Cliff_Slab_1..3    highlands: tall grey slabs leaning on the cliff, rubble in front
  Canyon_Wall_1..3   desert: stacked strata in red, orange and cream
  Snow_Block_1..3    snowy mountains: blue-grey blocks with icicles (snow caps come
                     from the decor shader's `snow` parameter)
Every model stands on z = 0 (a little sunk), its back (+Y) goes against the cliff and
its face looks along -Y. Colours are per face in vertex colours ("Col", sRGB values,
flat shaded). Seeded: same output every run.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "game/assets/nature/rocks"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""

GREY = [Vector((0.52, 0.51, 0.49)), Vector((0.60, 0.58, 0.54)), Vector((0.45, 0.45, 0.46))]
STRATA = [Vector((0.62, 0.27, 0.16)), Vector((0.78, 0.42, 0.20)), Vector((0.88, 0.66, 0.40)),
          Vector((0.70, 0.33, 0.18)), Vector((0.84, 0.54, 0.28))]
ICE_ROCK = [Vector((0.44, 0.50, 0.58)), Vector((0.52, 0.57, 0.64)), Vector((0.38, 0.44, 0.54))]
ICICLE = Vector((0.78, 0.90, 0.98))


def col_layer(bm):
    return bm.loops.layers.float_color.get("Col") or bm.loops.layers.float_color.new("Col")


def paint(bm, face, color):
    layer = col_layer(bm)
    for loop in face.loops:
        loop[layer] = (max(0.0, min(1.0, color.x)), max(0.0, min(1.0, color.y)), max(0.0, min(1.0, color.z)), 1.0)


def shade(rng, base, normal, jitter=0.07):
    """Painted light: tops lighter, undersides darker, a little change per face."""
    light = 1.0 + 0.16 * normal.z - 0.05 * normal.y
    return base * light * (1.0 + rng.uniform(-jitter, jitter))


def chunk(bm, rng, size, pos, rot=(0.0, 0.0, 0.0), points=16, palette=GREY, color_fn=None, boxy=0.0):
    """A faceted rock: the convex hull of random points in a box of `size`.
    `boxy` pulls the points towards the box surface (blocks instead of lumps)."""
    verts = []
    m = Euler(rot).to_matrix()
    for _ in range(points):
        p = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
        if rng.random() < boxy:
            axis = rng.randrange(3)
            p[axis] = math.copysign(1.0, p[axis])
        p = Vector((p.x * size[0] * 0.5, p.y * size[1] * 0.5, (p.z * 0.5 + 0.5) * size[2]))
        verts.append(bm.verts.new(m @ p + Vector(pos)))
    out = bmesh.ops.convex_hull(bm, input=verts)
    faces = [g for g in out["geom"] if isinstance(g, bmesh.types.BMFace)]
    for v in out.get("geom_interior", []) + out.get("geom_unused", []):
        if isinstance(v, bmesh.types.BMVert) and v.is_valid and not v.link_faces:
            bm.verts.remove(v)
    bm.normal_update()
    base = rng.choice(palette)
    for f in faces:
        c = color_fn(f) if color_fn else base
        paint(bm, f, shade(rng, c, f.normal))
    return faces


def icicle(bm, rng, top, length, radius):
    ring = []
    for k in range(5):
        a = k / 5 * math.tau
        ring.append(bm.verts.new(top + Vector((math.cos(a) * radius, math.sin(a) * radius, 0))))
    tip = bm.verts.new(top + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), -length)))
    for k in range(5):
        f = bm.faces.new((ring[k], tip, ring[(k + 1) % 5]))
        paint(bm, f, ICICLE * rng.uniform(0.9, 1.05))
    paint(bm, bm.faces.new(ring), ICICLE)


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
    bsdf.inputs["Roughness"].default_value = 0.95
    attr = m.node_tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    gamma = m.node_tree.nodes.new("ShaderNodeGamma")  # preview only: colours are sRGB values
    gamma.inputs["Gamma"].default_value = 2.2
    m.node_tree.links.new(attr.outputs["Color"], gamma.inputs["Color"])
    m.node_tree.links.new(gamma.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def cliff_slab(seed):
    rng = random.Random(seed)
    bm = bmesh.new()
    x = -1.7
    for _ in range(rng.randint(3, 4)):  # tall slabs side by side, leaning back
        w = rng.uniform(1.0, 1.7)
        h = rng.uniform(2.2, 3.8)
        chunk(bm, rng, (w, rng.uniform(0.9, 1.4), h), (x + w * 0.5, rng.uniform(0.2, 0.6), -0.25),
              (math.radians(rng.uniform(-14, -4)), math.radians(rng.uniform(-6, 6)), math.radians(rng.uniform(-12, 12))),
              points=14, boxy=0.75)
        x += w * rng.uniform(0.7, 0.9)
    for _ in range(rng.randint(2, 4)):  # fallen rubble in front
        s = rng.uniform(0.4, 0.9)
        chunk(bm, rng, (s * 1.3, s, s * 0.8), (rng.uniform(-1.6, 1.6), rng.uniform(-1.3, -0.5), -0.1),
              (0, 0, rng.uniform(0, 3.14)), points=10, boxy=0.3)
    return bm


def canyon_wall(seed):
    rng = random.Random(seed)
    bm = bmesh.new()
    z = -0.2
    w, d = rng.uniform(3.4, 4.2), rng.uniform(1.8, 2.3)
    first = rng.randrange(len(STRATA))
    for k in range(rng.randint(5, 6)):  # strata: each layer a bit smaller and shifted
        h = rng.uniform(0.45, 0.85)
        base = STRATA[(first + k) % len(STRATA)]
        chunk(bm, rng, (w, d, h * 1.15), (rng.uniform(-0.2, 0.2), 0.4 + k * 0.1 + rng.uniform(-0.1, 0.1), z),
              (0, 0, math.radians(rng.uniform(-7, 7))), points=18, boxy=0.9, color_fn=lambda f, b=base: b)
        z += h
        w *= rng.uniform(0.84, 0.97)
        d *= rng.uniform(0.86, 0.97)
    for _ in range(rng.randint(1, 3)):  # blocks broken off
        s = rng.uniform(0.5, 0.9)
        chunk(bm, rng, (s * 1.4, s, s * 0.6), (rng.uniform(-1.8, 1.8), rng.uniform(-1.4, -0.8), -0.08),
              (0, 0, rng.uniform(0, 3.14)), points=10, boxy=0.8, palette=STRATA)
    return bm


def snow_block(seed):
    rng = random.Random(seed)
    bm = bmesh.new()
    tops = []
    x = -1.5
    for _ in range(rng.randint(2, 3)):  # big angular blocks
        w = rng.uniform(1.3, 2.0)
        h = rng.uniform(1.8, 3.0)
        d = rng.uniform(1.2, 1.7)
        y = rng.uniform(0.2, 0.5)
        chunk(bm, rng, (w, d, h), (x + w * 0.5, y, -0.25),
              (math.radians(rng.uniform(-8, 2)), 0, math.radians(rng.uniform(-10, 10))), points=14, boxy=0.85,
              palette=ICE_ROCK)
        tops.append((x + w * 0.5, y - d * 0.5, h - 0.25, w))
        x += w * rng.uniform(0.75, 0.95)
    for _ in range(rng.randint(1, 2)):  # a ledge sticking out: icicles hang from it
        cx, cy, top, w = rng.choice(tops)
        lz = top * rng.uniform(0.55, 0.8)
        chunk(bm, rng, (w * 0.9, 0.9, 0.45), (cx, cy - 0.25, lz), (0, 0, math.radians(rng.uniform(-8, 8))),
              points=12, boxy=0.9, palette=ICE_ROCK)
        for _ in range(rng.randint(4, 6)):
            icicle(bm, rng, Vector((cx + rng.uniform(-w * 0.38, w * 0.38), cy - 0.25 - rng.uniform(0.2, 0.4), lz + 0.06)),
                   rng.uniform(0.35, 0.9), rng.uniform(0.04, 0.08))
    for _ in range(rng.randint(1, 3)):
        s = rng.uniform(0.4, 0.8)
        chunk(bm, rng, (s * 1.3, s, s * 0.8), (rng.uniform(-1.5, 1.5), rng.uniform(-1.4, -0.7), -0.1),
              (0, 0, rng.uniform(0, 3.14)), points=10, boxy=0.4, palette=ICE_ROCK)
    return bm


MODELS = [("Cliff_Slab", cliff_slab, 3, 100), ("Canyon_Wall", canyon_wall, 3, 200), ("Snow_Block", snow_block, 3, 300)]


def render(path, objects):
    for k, o in enumerate(objects):
        o.location = ((k % 3) * 5.5 - 5.5, (k // 3) * 5.0, 0)
        o.rotation_euler = (0, 0, math.radians(18))
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.86, 0.86, 0.87, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.2
    sun.rotation_euler = (math.radians(50), math.radians(-10), math.radians(-30))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 19.0
    cam.location = (0, -16, 22)
    cam.rotation_euler = (math.radians(48), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1500
    scene.render.resolution_y = 1300
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material("Rock")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    objects = []
    for name, build, count, seed in MODELS:
        for k in range(count):
            o = make_object("%s_%d" % (name, k + 1), build(seed + k), mat)
            objects.append(o)
            print("%-14s tris: %d" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons)))
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, o.name + ".glb"), export_format="GLB",
                                      use_selection=True, export_yup=True, export_colors=True, export_normals=True,
                                      export_texcoords=False, export_apply=True)
    if RENDER:
        render(RENDER, objects)


if __name__ == "__main__":
    main()
