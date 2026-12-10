"""Fit a Tripo-rigged armor model onto any Tripo-rigged humanoid and split it into equipment slots.

Both inputs must use the same Tripo biped skeleton (identical bone names), so one armor model can be
worn by every humanoid body built on that skeleton.

Usage:
  blender -b -P fit_armor.py -- body.glb armor.glb out.glb [--helmet helmet.glb] [--helmet-yaw DEG] [--blend out.blend]

Steps:
1. Pose the armor skeleton so every bone matches the body's rest bone, bake that pose into the armor
   mesh and re-bind it to the body skeleton (same bone names = same vertex groups).
2. Drop armor vertices belonging to the head (the body's own head stays).
3. Split the armor into slot meshes by the bone that drives each face most:
   Armor_Torso, Armor_Gloves (forearms + hands), Armor_Boots (knees, shins, feet).
4. Optionally fit a static helmet mesh over the head and skin it 100% to the Head bone (Armor_Helmet).
5. Split the body: Body_Visible (never hidden) and Body_Under_<Slot>, hidden while that slot is worn.
   A body vertex counts as covered when a slot mesh lies just outside it along the normal, or when the
   skin pokes out through that slot mesh.
"""
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:]
BODY, ARMOR, OUT = argv[0], argv[1], argv[2]
opts = {argv[i]: argv[i + 1] for i in range(3, len(argv) - 1, 2)}
HELMET = opts.get("--helmet")
HELMET_YAW = float(opts.get("--helmet-yaw", "0"))
BLEND = opts.get("--blend")

HEAD_BONES = {"Head", "FacialBone", "L_Eye", "R_Eye"}
KEEP_BONES = HEAD_BONES | {"NeckTwist01", "NeckTwist02"}
COVER_DIST = 0.08  # slot mesh this far outside the skin hides it (model height = 1.0)
COVER_IN = 0.05  # skin this far outside a slot mesh is hidden too
FACE_FRONT = 0.25  # helmet keeps head skin whose normal points this much forward
SLOTS = ["Helmet", "Torso", "Gloves", "Boots"]


def slot_of_bone(name: str) -> str:
    if name in HEAD_BONES:
        return "Head"
    if any(k in name for k in ("Hand", "Thumb", "Index", "Mid", "Ring", "Pinky", "Forearm")):
        return "Gloves"
    if any(k in name for k in ("Calf", "Foot", "ToeBase", "Knee")):
        return "Boots"
    return "Torso"


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in new if o.name.startswith("Icosphere")]:
        new.remove(o)
        bpy.data.objects.remove(o)
    return new


def depth(bone) -> int:
    d = 0
    while bone.parent:
        bone, d = bone.parent, d + 1
    return d


def bind(obj, arm):
    world = obj.matrix_world.copy()
    obj.parent = None
    obj.data.transform(arm.matrix_world.inverted() @ world)
    obj.matrix_world = arm.matrix_world
    obj.parent = arm
    obj.matrix_parent_inverse = arm.matrix_world.inverted()
    mod = obj.modifiers.get("Armature") or obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm


def split_faces(obj, face_slot: dict, names: dict) -> dict:
    """Copy obj once per slot keeping only that slot's faces. names: slot -> object name."""
    out = {}
    for slot, name in names.items():
        o = obj.copy()
        o.data = obj.data.copy()
        o.name = name
        bpy.context.scene.collection.objects.link(o)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if face_slot.get(f.index) != slot], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
        if len(o.data.polygons) == 0:
            bpy.data.objects.remove(o)
            continue
        out[slot] = o
    return out


bpy.ops.wm.read_factory_settings(use_empty=True)
body_objs = load(BODY)
b_arm = next(o for o in body_objs if o.type == "ARMATURE")
b_mesh = next(o for o in body_objs if o.type == "MESH")
armor_objs = load(ARMOR)
a_arm = next(o for o in armor_objs if o.type == "ARMATURE")
a_mesh = next(o for o in armor_objs if o.type == "MESH")
b_arm.name = "Armature"

# 1. Retarget the armor mesh onto the body skeleton.
bpy.context.view_layer.objects.active = a_arm
bpy.ops.object.mode_set(mode="EDIT")
for eb in a_arm.data.edit_bones:
    eb.use_connect = False
bpy.ops.object.mode_set(mode="OBJECT")
to_a = a_arm.matrix_world.inverted() @ b_arm.matrix_world
for pb in sorted(a_arm.pose.bones, key=lambda p: depth(p.bone)):
    src = b_arm.data.bones.get(pb.name)
    if src is None:
        print("missing bone in body:", pb.name)
        continue
    pb.matrix = to_a @ src.matrix_local
    bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
baked = bpy.data.meshes.new_from_object(a_mesh.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
a_mesh.modifiers.clear()
a_mesh.data = baked
bind(a_mesh, b_arm)
bpy.data.objects.remove(a_arm)

# 2+3. Remove the armor head and split the rest into slots by dominant bone.
gi = {g.index: g.name for g in a_mesh.vertex_groups}
bm = bmesh.new()
bm.from_mesh(a_mesh.data)
dl = bm.verts.layers.deform.active
bmesh.ops.delete(bm, geom=[v for v in bm.verts
                           if sum(w for g, w in v[dl].items() if gi.get(g) in HEAD_BONES) > 0.5], context="VERTS")
bm.to_mesh(a_mesh.data)
bm.free()


def vert_slot(v) -> str:
    score: dict = {}
    for g in v.groups:
        s = slot_of_bone(gi.get(g.group, ""))
        score[s] = score.get(s, 0.0) + g.weight
    return max(score, key=score.get) if score else "Torso"


vs = [vert_slot(v) for v in a_mesh.data.vertices]
face_slot = {}
for f in a_mesh.data.polygons:
    votes: dict = {}
    for i in f.vertices:
        votes[vs[i]] = votes.get(vs[i], 0) + 1
    face_slot[f.index] = max(votes, key=votes.get)
pieces = split_faces(a_mesh, face_slot, {s: f"Armor_{s}" for s in ("Torso", "Gloves", "Boots")})
bpy.data.objects.remove(a_mesh)

# 4. Helmet: scale and place over the body's head, skin to Head.
bgi = {g.index: g.name for g in b_mesh.vertex_groups}


def bone_weight(v, bones) -> float:
    return sum(g.weight for g in v.groups if bgi.get(g.group) in bones)


if HELMET:
    h_objs = load(HELMET)
    h_meshes = [o for o in h_objs if o.type == "MESH"]
    bpy.context.view_layer.objects.active = h_meshes[0]
    for o in h_objs:
        o.select_set(o in h_meshes)
    if len(h_meshes) > 1:
        bpy.ops.object.join()
    helmet = h_meshes[0]
    helmet.data.transform(helmet.matrix_world)
    helmet.parent = None
    helmet.matrix_world = Matrix()
    for o in h_objs:
        if o != helmet and o.name in bpy.data.objects:
            bpy.data.objects.remove(o)
    helmet.data.transform(Matrix.Rotation(math.radians(HELMET_YAW), 4, "Z"))
    head = [b_mesh.matrix_world @ v.co for v in b_mesh.data.vertices if bone_weight(v, HEAD_BONES) > 0.5]
    hlo = Vector((min(p.x for p in head), min(p.y for p in head), min(p.z for p in head)))
    hhi = Vector((max(p.x for p in head), max(p.y for p in head), max(p.z for p in head)))
    pts = [v.co for v in helmet.data.vertices]
    mlo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mhi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    # helmet as wide as the head plus a rim, its top just above the crown
    k = 1.22 * max(hhi.x - hlo.x, hhi.y - hlo.y) / max(mhi.x - mlo.x, mhi.y - mlo.y)
    hc = (hlo + hhi) / 2
    mc = (mlo + mhi) / 2
    helmet.data.transform(Matrix.Translation((hc.x, hc.y, hhi.z + 0.012)) @ Matrix.Scale(k, 4)
                          @ Matrix.Translation((-mc.x, -mc.y, -mhi.z)))
    helmet.name = "Armor_Helmet"
    vg = helmet.vertex_groups.new(name="Head")
    vg.add(range(len(helmet.data.vertices)), 1.0, "REPLACE")
    bind(helmet, b_arm)
    pieces["Helmet"] = helmet

# 5. Split the body by which slot covers each vertex.
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
trees = {s: BVHTree.FromObject(o, dg) for s, o in pieces.items()}
mw = b_mesh.matrix_world
n3 = mw.to_3x3().inverted().transposed()
cover = [set() for _ in b_mesh.data.vertices]
for v in b_mesh.data.vertices:
    is_head = bone_weight(v, KEEP_BONES) > 0.5
    p = mw @ v.co
    n = (n3 @ v.normal).normalized()
    for s, t in trees.items():
        if is_head != (s == "Helmet"):
            continue
        outside = t.ray_cast(p, n, COVER_DIST)[0] is not None
        # an open-face helmet must not hide the face: skip skin facing forward (+X is front in Tripo rigs)
        if s == "Helmet" and n.x > FACE_FRONT:
            outside = False
        if outside or t.ray_cast(p, -n, COVER_IN)[0] is not None:
            cover[v.index].add(s)
# grow each slot by one ring so slivers of skin do not peek between plates
edges = [tuple(e.vertices) for e in b_mesh.data.edges]
for s in pieces:
    if s == "Helmet":
        continue
    ring = {b for a, b in edges if s in cover[a]} | {a for a, b in edges if s in cover[b]}
    for i in ring:
        if (bone_weight(b_mesh.data.vertices[i], KEEP_BONES) > 0.5) == (s == "Helmet"):
            cover[i].add(s)

body_slot = {}
for f in b_mesh.data.polygons:
    sets = [cover[i] for i in f.vertices]
    if all(sets):
        common = set.intersection(*sets)
        pick = sorted(common or set.union(*sets), key=lambda s: -sum(s in c for c in sets))[0]
        body_slot[f.index] = pick
    else:
        body_slot[f.index] = "Visible"
names = {"Visible": "Body_Visible"} | {s: f"Body_Under_{s}" for s in pieces}
body_parts = split_faces(b_mesh, body_slot, names)
bpy.data.objects.remove(b_mesh)

for o in list(body_parts.values()) + list(pieces.values()):
    print(f"{o.name}: {len(o.data.polygons)} tris")

bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_skins=True, export_animations=False)
if BLEND:
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
