"""Build the game's character model: one body, every armor piece of every set, tools and animations.

Usage:
  blender -b -P build_character_asset.py -- out.glb base.glb TYPE=set.glb [TYPE=set.glb ...]

Every input is an animated set from add_animations.py on the same body (TYPE = the game's armor type:
plate, leather, cloth). The first input after out.glb is the base: it gives the armature, animations,
tools and the body; it must also be listed as TYPE=... when its armor is wanted.

Output nodes (the game reads only names):
- Armor__<slot>-<type>: an armor piece, slot = head | chest | hands | feet (the game's equipment slots).
- Body or Body__<slot>-<type>__...: a piece of the body, hidden while any listed piece is worn.
- Tool_Axe, Tool_Pickaxe: tools held in the right hand (Tool bone).
Textures are scaled down to MAX_TEXTURE.
"""
import sys

import bmesh
import bpy
from mathutils.kdtree import KDTree

argv = sys.argv[sys.argv.index("--") + 1:]
OUT, BASE = argv[0], argv[1]
SETS = [a.split("=", 1) for a in argv[2:]]
SLOT_NAMES = {"Helmet": "head", "Torso": "chest", "Gloves": "hands", "Boots": "feet"}
MATCH = 1e-4
MAX_TEXTURE = 512  # phone budget (ASSETS.md)

bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path):
    before_o, before_a = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = {o.name.split(".")[0]: o for o in bpy.data.objects if o not in before_o}
    return objs, [a for a in bpy.data.actions if a not in before_a]


def centres(obj):
    return [obj.matrix_world @ p.center for p in obj.data.polygons]


base, _ = load(BASE)
arm = next(o for o in base.values() if o.type == "ARMATURE")
for name in [n for n in base if n.startswith("Armor_")]:
    bpy.data.objects.remove(base.pop(name))
parts = [o for n, o in base.items() if n.startswith("Body_")]
bpy.ops.object.select_all(action="DESELECT")
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
if len(parts) > 1:
    bpy.ops.object.join()
body = parts[0]
tree = KDTree(len(body.data.polygons))
for i, c in enumerate(centres(body)):
    tree.insert(c, i)
tree.balance()
hiders = [set() for _ in body.data.polygons]

for kind, path in SETS:
    objs, actions = load(path)
    for a in actions:
        bpy.data.actions.remove(a)
    keep = set()
    for slot, game_slot in SLOT_NAMES.items():
        piece, under = objs.get(f"Armor_{slot}"), objs.get(f"Body_Under_{slot}")
        if piece is None:
            continue
        tag = f"{game_slot}-{kind}"
        if under is not None:
            for c in centres(under):
                _, idx, d = tree.find(c)
                if d < MATCH:
                    hiders[idx].add(tag)
        mw = piece.matrix_world.copy()
        piece.parent = arm
        piece.matrix_world = mw
        for m in piece.modifiers:
            if m.type == "ARMATURE":
                m.object = arm
        piece.name = f"Armor__{tag}"
        keep.add(piece)
        print(f"{piece.name}: {len(piece.data.polygons)} tris")
    for o in objs.values():
        if o not in keep:
            bpy.data.objects.remove(o)

# Split the body by which pieces hide each face.
groups = {}
for i, h in enumerate(hiders):
    groups.setdefault(tuple(sorted(h)), []).append(i)
for sig, faces in sorted(groups.items()):
    o = body.copy()
    o.data = body.data.copy()
    bpy.context.scene.collection.objects.link(o)
    o.name = "__".join(["Body", *sig])
    keep = set(faces)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    print(f"{o.name}: {len(faces)} tris")
bpy.data.objects.remove(body)

for img in bpy.data.images:
    w, h = img.size
    if max(w, h) > MAX_TEXTURE:
        k = MAX_TEXTURE / max(w, h)
        img.scale(max(1, round(w * k)), max(1, round(h * k)))
        print(f"{img.name}: {w}x{h} -> {img.size[0]}x{img.size[1]}")
# Every set brings its own copy of the body texture: keep one image per picture.
seen = {}
for img in list(bpy.data.images):
    if img.size[0] == 0:
        continue
    px = img.pixels[:]
    key = (img.size[0], img.size[1], hash(tuple(round(v, 3) for v in px[::97])))
    if key in seen:
        img.user_remap(seen[key])
        bpy.data.images.remove(img)
    else:
        seen[key] = img
        img.name = f"character_{len(seen)}"
print(f"{len(seen)} textures")

bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_skins=True, export_animations=True)
