"""Generates the low-poly iron ore resource node (game/assets/models/ore_node.glb).

Run headless:  blender -b -P tools/models/gen_ore_node.py -- [out.glb] [--render out.png]

Three sizes (Small/Medium/Large) x four parts each:
  <Size>_Base   rock ring with a shallow crater floor (Rock material, always shown)
  <Size>_OreA   big crystals, removed first (shown while > 50% charges)
  <Size>_OreB   remaining crystals (shown while not depleted)
  <Size>_Chips  tiny ore bits left in the crater (always shown)
Colours are painted per face into vertex colours (flat shaded, hand-painted look);
the game tints the Ore material per tier. Everything is seeded: same output every run.
"""
import math
import random
import sys

import os
import bmesh
import bpy
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "game/assets/models/ore_node.glb"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""

ROCK = Vector((0.40, 0.40, 0.37))
ROCK_DARK = Vector((0.24, 0.24, 0.23))
MOSS = Vector((0.40, 0.44, 0.24))
RUST = Vector((0.50, 0.27, 0.13))
ORE = Vector((0.24, 0.25, 0.27))
ORE_LIGHT = Vector((0.66, 0.67, 0.70))
FLOOR = Vector((0.27, 0.26, 0.24))


def lerp(a: Vector, b: Vector, t: float) -> Vector:
    return a + (b - a) * max(0.0, min(1.0, t))


def hull(bm, points):
    """Adds the convex hull of points to bm; returns its new faces."""
    before = set(bm.faces)
    verts = [bm.verts.new(p) for p in points]
    res = bmesh.ops.convex_hull(bm, input=verts)
    leftovers = {g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(leftovers), context="VERTS")
    faces = [f for f in res["geom"] if isinstance(f, bmesh.types.BMFace) and f.is_valid]
    # merge coplanar triangles into flat facets so each facet gets one colour
    edges = list({e for f in faces for e in f.edges})
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(4), edges=edges, verts=[], delimit=set())
    return [f for f in bm.faces if f not in before]


def rock_block(bm, rng, center, size, yaw):
    """Chunky cut stone: jittered box, chamfered top edges, a few extra facets."""
    sx, sy, sz = size
    c, s = math.cos(yaw), math.sin(yaw)
    pts = []
    for x in (-1, 1):
        for y in (-1, 1):
            pts.append((x * sx * rng.uniform(0.85, 1.05), y * sy * rng.uniform(0.85, 1.05), 0.0))
            pts.append((x * sx * rng.uniform(0.9, 1.08), y * sy * rng.uniform(0.9, 1.08), sz * rng.uniform(0.6, 0.75)))
            pts.append((x * sx * rng.uniform(0.6, 0.8), y * sy * rng.uniform(0.6, 0.8), sz * rng.uniform(0.92, 1.05)))
    for _ in range(3):  # extra facets on the sides
        a = rng.uniform(0, math.tau)
        pts.append((math.cos(a) * sx * 1.05, math.sin(a) * sy * 1.05, sz * rng.uniform(0.2, 0.55)))
    return hull(bm, [Vector((center.x + x * c - y * s, center.y + x * s + y * c, center.z + z)) for x, y, z in pts])


def lump(bm, rng, base, height, radius, tilt, rings=4, sides=6):
    """Faceted ore boulder: an egg-shaped hull, wider low, blunt at the top."""
    axis = Vector((math.sin(tilt[0]), math.sin(tilt[1]), 1.0)).normalized()
    side = axis.cross(Vector((0, 0, 1)))
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    side.normalize()
    up = axis.cross(side).normalized()
    pts = [base - axis * height * 0.08]
    rot = rng.uniform(0, math.tau)
    for ring in range(rings):
        t = (ring + 0.5) / rings
        h = t * height
        r = radius * math.sin(math.pi * (0.18 + 0.72 * t)) * (1.0 - 0.25 * t)
        for i in range(sides):
            a = rot + (i + 0.5 * ring) * math.tau / sides + rng.uniform(-0.25, 0.25)
            rr = r * rng.uniform(0.85, 1.12)
            pts.append(base + axis * (h * rng.uniform(0.93, 1.07)) + (side * math.cos(a) + up * math.sin(a)) * rr)
    pts.append(base + axis * height + side * rng.uniform(-0.15, 0.15) * radius)
    return hull(bm, pts)


def paint(bm, faces, rng, kind):
    layer = bm.loops.layers.float_color.get("Col") or bm.loops.layers.float_color.new("Col")
    for f in faces:
        n = f.normal
        up = n.z
        cz = f.calc_center_median().z
        j = rng.uniform(-0.05, 0.05)
        if kind == "rock":
            col = lerp(ROCK_DARK, ROCK, 0.45 + 0.55 * up + j * 4)
            if up > 0.7 and rng.random() < 0.22:
                col = lerp(col, MOSS, rng.uniform(0.3, 0.55))
            elif rng.random() < 0.06:
                col = lerp(col, RUST, rng.uniform(0.1, 0.2))
            if cz < 0.08:
                col = col * 0.8
        elif kind == "floor":
            col = lerp(FLOOR, RUST, rng.uniform(0.0, 0.18)) * (0.9 + j)
        else:  # ore
            light = max(0.0, n.dot(Vector((-0.35, -0.45, 0.82)).normalized()))
            col = lerp(ORE, ORE_LIGHT, light ** 1.3 + j)
            if rng.random() < 0.3:
                col = lerp(col, RUST, rng.uniform(0.4, 0.7))
        for loop in f.loops:
            loop[layer] = (col.x, col.y, col.z, 1.0)


def make_object(name, bm, material):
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


def material(name, rough, metal):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    attr = m.node_tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    # Colours are stored as sRGB values (Godot reads them with vertex_color_is_srgb);
    # the gamma node only makes Blender's own preview match.
    gamma = m.node_tree.nodes.new("ShaderNodeGamma")
    gamma.inputs["Gamma"].default_value = 2.2
    m.node_tree.links.new(attr.outputs["Color"], gamma.inputs["Color"])
    m.node_tree.links.new(gamma.outputs["Color"], bsdf.inputs["Base Color"])
    return m


# Size presets: ring radius, block count, block size, crystals (big, small), chips.
SIZES = {
    "Small": dict(radius=0.55, blocks=7, block=(0.22, 0.30, 0.28), big=2, small=2, chips=4, seed=11),
    "Medium": dict(radius=0.75, blocks=9, block=(0.25, 0.33, 0.34), big=3, small=4, chips=5, seed=23),
    "Large": dict(radius=0.95, blocks=10, block=(0.28, 0.38, 0.4), big=5, small=5, chips=6, seed=37),
}


def build(prefix, p, mat_rock, mat_ore, offset):
    rng = random.Random(p["seed"])
    R = p["radius"]
    # --- base: ring of blocks + crater floor -----------------------------------
    bm = bmesh.new()
    faces = []
    n = p["blocks"]
    for i in range(n):
        a = i * math.tau / n + rng.uniform(-0.15, 0.15)
        r = R * rng.uniform(0.92, 1.05)
        bx, by, bz = p["block"]
        back = 0.5 + 0.5 * max(0.0, math.sin(a))  # taller rim at the back (+Y)
        size = (bx * rng.uniform(0.85, 1.2), by * rng.uniform(0.85, 1.15), bz * rng.uniform(0.8, 1.05) * (0.85 + 0.35 * back))
        faces += rock_block(bm, rng, Vector((math.cos(a) * r, math.sin(a) * r, 0)), size, a + rng.uniform(-0.2, 0.2))
    # a few loose stones outside the ring
    for _ in range(3):
        a = rng.uniform(0, math.tau)
        r = R * rng.uniform(1.25, 1.4)
        s = rng.uniform(0.08, 0.13)
        faces += rock_block(bm, rng, Vector((math.cos(a) * r, math.sin(a) * r, 0)), (s, s * 0.9, s * 1.6), rng.uniform(0, 3))
    paint(bm, faces, rng, "rock")
    floor_pts = []
    for i in range(10):
        a = i * math.tau / 10
        floor_pts.append(Vector((math.cos(a) * R * 0.95, math.sin(a) * R * 0.95, 0)))
        floor_pts.append(Vector((math.cos(a) * R * 0.85, math.sin(a) * R * 0.85, R * 0.16 + rng.uniform(-0.02, 0.02))))
    paint(bm, hull(bm, floor_pts), rng, "floor")
    make_object(prefix + "_Base", bm, mat_rock).location = offset

    # --- crystals ----------------------------------------------------------------
    floor_z = R * 0.14
    groups = {"A": [], "B": []}
    # big ones near the centre, the tallest one at the back
    for i in range(p["big"]):
        a = i * math.tau / max(1, p["big"]) + rng.uniform(-0.4, 0.4) + 1.2
        r = 0.0 if i == 0 else R * rng.uniform(0.38, 0.5)
        h = R * (1.6 if i == 0 else rng.uniform(1.0, 1.2))
        rad = R * (0.5 if i == 0 else rng.uniform(0.36, 0.42))
        base = Vector((math.cos(a) * r, math.sin(a) * r + (R * 0.12 if i == 0 else 0), floor_z))
        tilt = (math.cos(a) * 0.3 * (r > 0), math.sin(a) * 0.3 * (r > 0))
        groups["A"].append((base, h, rad, tilt))
    for i in range(p["small"]):
        a = i * math.tau / p["small"] + rng.uniform(-0.3, 0.3)
        r = R * rng.uniform(0.5, 0.62)
        base = Vector((math.cos(a) * r, math.sin(a) * r, floor_z))
        groups["B"].append((base, R * rng.uniform(0.55, 0.7), R * rng.uniform(0.24, 0.29), (math.cos(a) * 0.35, math.sin(a) * 0.35)))
    for key, items in groups.items():
        bm = bmesh.new()
        faces = []
        for base, h, rad, tilt in items:
            faces += lump(bm, rng, base, h, rad, tilt)
        paint(bm, faces, rng, "ore")
        make_object("%s_Ore%s" % (prefix, key), bm, mat_ore).location = offset
    bm = bmesh.new()
    faces = []
    for _ in range(p["chips"]):
        a = rng.uniform(0, math.tau)
        r = R * rng.uniform(0.15, 0.7)
        faces += lump(bm, rng, Vector((math.cos(a) * r, math.sin(a) * r, floor_z - 0.02)), R * 0.1, R * 0.08, (0, 0), rings=1, sides=4)
    paint(bm, faces, rng, "ore")
    make_object(prefix + "_Chips", bm, mat_ore).location = offset


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat_rock = material("Rock", 0.95, 0.0)
    mat_ore = material("Ore", 0.45, 0.35)
    for i, (name, p) in enumerate(SIZES.items()):
        build(name, p, mat_rock, mat_ore, Vector((0, 0, 0)))
    tris = {}
    for o in bpy.data.objects:
        tris[o.name] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    for size in SIZES:
        total = sum(v for k, v in tris.items() if k.startswith(size))
        print("%-6s tris: %d  %s" % (size, total, {k: v for k, v in tris.items() if k.startswith(size)}))
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_yup=True,
                              export_colors=True, export_normals=True, export_texcoords=False,
                              export_apply=True)
    print("wrote", OUT)
    if RENDER:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import render_sheet
        render_sheet.render(SIZES, RENDER)


if __name__ == "__main__":
    main()
