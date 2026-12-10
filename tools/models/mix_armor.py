"""Dress one body in armor slots taken from different armor sets.

Every input is an animated set from add_animations.py (same Tripo body, same skeleton). The base set
provides the armature, animations, tools and the body; each named slot is taken from its own set.

Usage:
  blender -b -P mix_armor.py -- out.glb base.glb [Helmet=a.glb] [Torso=b.glb] [Gloves=c.glb] [Boots=d.glb]
      [--blend out.blend] [--preview out.png]

The body is rebuilt from the base set's body pieces and split again: a body face goes under a slot when
the set that slot comes from hid that face under its own piece (faces are matched by their centre).
A slot left out is not worn and the skin there stays visible.
"""
import math
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree

argv = sys.argv[sys.argv.index("--") + 1:]
OUT, BASE = argv[0], argv[1]
SLOTS = ["Helmet", "Torso", "Gloves", "Boots"]
picks, opts, i = {}, {}, 2
while i < len(argv):
    if argv[i].startswith("--"):
        opts[argv[i]] = argv[i + 1]
        i += 2
    else:
        slot, path = argv[i].split("=", 1)
        assert slot in SLOTS, f"unknown slot {slot}"
        picks[slot] = path
        i += 1
MATCH = 1e-4  # face centres closer than this are the same face (model height = 1.0)

bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path):
    before_o, before_a = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = {o.name.split(".")[0]: o for o in bpy.data.objects if o not in before_o}
    return objs, [a for a in bpy.data.actions if a not in before_a]


def centres(obj):
    mw = obj.matrix_world
    return [mw @ p.center for p in obj.data.polygons]


base, _ = load(BASE)
arm = next(o for o in base.values() if o.type == "ARMATURE")
for name in [n for n in base if n.startswith("Armor_")]:
    bpy.data.objects.remove(base.pop(name))

# full body = every body piece of the base set
body_parts = [o for n, o in base.items() if n.startswith("Body_")]
bpy.ops.object.select_all(action="DESELECT")
for o in body_parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = body_parts[0]
if len(body_parts) > 1:
    bpy.ops.object.join()
body = body_parts[0]
body.name = "Body_Full"

face_slot = ["Visible"] * len(body.data.polygons)
tree = KDTree(len(face_slot))
for idx, c in enumerate(centres(body)):
    tree.insert(c, idx)
tree.balance()

worn = {}
for slot in SLOTS:
    if slot not in picks:
        continue
    objs, actions = load(picks[slot])
    for a in actions:
        bpy.data.actions.remove(a)
    src_arm = next(o for o in objs.values() if o.type == "ARMATURE")
    dev = max((b.head_local - arm.data.bones[b.name].head_local).length
              for b in src_arm.data.bones if b.name in arm.data.bones)
    piece, under = objs.get(f"Armor_{slot}"), objs.get(f"Body_Under_{slot}")
    assert piece is not None, f"{picks[slot]} has no Armor_{slot}"
    hits = 0
    if under is not None:
        for c in centres(under):
            co, idx, d = tree.find(c)
            if d < MATCH and face_slot[idx] == "Visible":
                face_slot[idx] = slot
                hits += 1
    mw = piece.matrix_world.copy()
    piece.parent = arm
    piece.matrix_world = mw
    for m in piece.modifiers:
        if m.type == "ARMATURE":
            m.object = arm
    piece.name = f"Armor_{slot}"
    worn[slot] = piece
    for o in objs.values():
        if o != piece:
            bpy.data.objects.remove(o)
    print(f"{slot}: {picks[slot]} ({len(piece.data.polygons)} tris, skin hidden {hits}, bone offset {dev:.5f})")


def split_body():
    for label in ["Visible"] + list(worn):
        o = body.copy()
        o.data = body.data.copy()
        bpy.context.scene.collection.objects.link(o)
        o.name = "Body_Visible" if label == "Visible" else f"Body_Under_{label}"
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if face_slot[f.index] != label], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    bpy.data.objects.remove(body)


split_body()
for o in bpy.data.objects:
    if o.type == "MESH" and (o.name.startswith("Armor") or o.name.startswith("Body")):
        print(f"{o.name}: {len(o.data.polygons)} tris")

bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_skins=True, export_animations=True)
if "--blend" in opts:
    bpy.ops.wm.save_as_mainfile(filepath=opts["--blend"])


def preview(path):
    """One row: front, back three-quarter, walk, woodcut with the axe."""
    import numpy as np
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.62, 0.65, 1)
    sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.3
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 500, 680
    if arm.animation_data is None:
        arm.animation_data_create()
    cells = []
    for d, clip, frame, tool in (((1, 0, 0.1), None, 0, None), ((-0.7, 0.7, 0.15), None, 0, None),
                                 ((0.7, -0.7, 0.15), "walk", 8, None), ((0.7, -0.7, 0.15), "woodcut", 13, "Tool_Axe")):
        act = next((a for a in bpy.data.actions if clip and a.name.split("|")[-1].startswith(clip)), None)
        arm.animation_data.action = act
        if act is None:
            for pb in arm.pose.bones:
                pb.matrix_basis.identity()
        for o in sc.objects:
            if o.type == "MESH":
                o.hide_render = o.name.startswith("Body_Under") or (o.name.startswith("Tool_") and o.name != tool)
        sc.frame_set(frame)
        d = Vector(d).normalized()
        cam.location = Vector((0.08, 0, 0.55)) + d * 4
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sun.rotation_euler = (d + Vector((0.3, 0.2, 0.6))).to_track_quat("Z", "Y").to_euler()
        sc.render.filepath = path + "_t.png"
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(sc.render.filepath)
        px = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        cells.append(px.reshape(im.size[1], im.size[0], 4).copy())
        bpy.data.images.remove(im)
    row = np.concatenate(cells, axis=1)
    out = bpy.data.images.new("row", row.shape[1], row.shape[0])
    out.pixels.foreach_set(row.ravel())
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()


if "--preview" in opts:
    preview(opts["--preview"])
