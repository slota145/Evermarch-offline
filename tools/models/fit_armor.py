"""Fit a Tripo-rigged armor model onto any Tripo-rigged humanoid and split it into equipment slots.

Both inputs must use the same Tripo biped skeleton (identical bone names), so one armor model can be
worn by every humanoid body built on that skeleton.

Usage:
  blender -b -P fit_armor.py -- body.glb armor.glb out.glb [--helmet helmet.glb] [--helmet-yaw DEG] [--blend out.blend]

Steps:
1. Pose the armor skeleton so every bone matches the body's rest bone (position and direction, keeping
   the armor's own bone roll), bake that pose into the armor
   mesh and re-bind it to the body skeleton (same bone names = same vertex groups).
2. Drop armor vertices belonging to the head (the body's own head stays).
3. Stiffen the pauldrons: armor near each shoulder joint takes most of its weight from the clavicle, so
   shoulder plates barely bend when the arm moves.
4. Cut armor and body with the same planes across each limb (just above the elbow and the knee), so slot
   borders are straight and match: Armor_Torso, Armor_Gloves (forearms + hands), Armor_Boots (knees down).
   Loose cloth below the knee cut (a robe hem hanging away from the shin) stays with the torso.
5. Optionally fit a static helmet mesh over the head and skin it 100% to the Head bone (Armor_Helmet).
6. Split the body: Body_Visible (never hidden) and Body_Under_<Slot>, hidden while that slot is worn.
   Limb segments (forearm, shin, upper arm, thigh) are hidden whole when the slot covers most of them;
   elsewhere a body vertex counts as covered when a slot mesh lies just outside it along the normal, or
   when the skin pokes out through that slot mesh.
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
ARM_KEYS = ("Upperarm", "Elbow", "Forearm", "Hand", "Thumb", "Index", "Mid", "Ring", "Pinky")
LEG_KEYS = ("Thigh", "Knee", "Calf", "Foot", "ToeBase")
ELBOW_OFFSET = 0.0  # glove cut along the forearm from the elbow joint (model height = 1.0)
KNEE_OFFSET = -0.035  # boot cut: a bit above the knee so the knee cop belongs to the boots
PAULDRON_R = (0.08, 0.14)  # full / zero stiffening distance from the shoulder joint
PAULDRON_KEEP = 0.1  # share of the original (arm) weights a stiffened pauldron vertex keeps
LIMB_FILL = 0.5  # hide a whole limb segment when at least this share of it is covered
LOOSE_DIST = 0.07  # boot piece whose mean distance from the shin exceeds this is loose cloth (tunic hem)
LOOSE_ANKLE = 0.03  # ...unless it reaches this close above the ankle (shoe soles stick out too)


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
    # Match the body bone's head and direction, but not its roll: Tripo picks bone rolls per model
    # (R_Clavicle differs by ~100 degrees between two rigs), and copying the roll twists the mesh.
    target = to_a @ src.matrix_local
    rest = pb.bone.matrix_local
    swing = rest.col[1].to_3d().rotation_difference(target.col[1].to_3d())
    rot = (swing @ rest.to_quaternion()).to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(target.translation) @ rot
    bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
baked = bpy.data.meshes.new_from_object(a_mesh.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
a_mesh.modifiers.clear()
a_mesh.data = baked
bind(a_mesh, b_arm)
bpy.data.objects.remove(a_arm)

# 2. Remove the armor head (the body keeps its own).
gi = {g.index: g.name for g in a_mesh.vertex_groups}
bm = bmesh.new()
bm.from_mesh(a_mesh.data)
dl = bm.verts.layers.deform.active
bmesh.ops.delete(bm, geom=[v for v in bm.verts
                           if sum(w for g, w in v[dl].items() if gi.get(g) in HEAD_BONES) > 0.5], context="VERTS")
bm.to_mesh(a_mesh.data)
bm.free()


# 3. Stiffen pauldrons: blend vertices around each shoulder joint towards the clavicle.
def smoothstep(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


bones = b_arm.data.bones
for side in ("L", "R"):
    shoulder = bones[f"{side}_Upperarm"].head_local
    clav = a_mesh.vertex_groups.get(f"{side}_Clavicle") or a_mesh.vertex_groups.new(name=f"{side}_Clavicle")
    arm_groups = {g.index for g in a_mesh.vertex_groups if g.name.startswith(f"{side}_") and
                  any(k in g.name for k in ARM_KEYS)}
    for v in a_mesh.data.vertices:
        if sum(g.weight for g in v.groups if g.group in arm_groups) < 0.05:
            continue
        f = 1.0 - smoothstep(PAULDRON_R[0], PAULDRON_R[1], (v.co - shoulder).length)
        f *= smoothstep(shoulder.z - 0.1, shoulder.z - 0.04, v.co.z)  # leave the armpit/sleeve alone
        if f <= 0.0:
            continue
        k = f * (1.0 - PAULDRON_KEEP)
        for g in v.groups:
            g.weight *= 1.0 - k
        clav.add([v.index], k + sum(g.weight for g in v.groups if g.group == clav.index), "REPLACE")


# 4. Cut along limb planes and label faces.
def limb_planes():
    out = {}
    for side in ("L", "R"):
        for limb, bone, off in (("arm", "Forearm", ELBOW_OFFSET), ("leg", "Calf", KNEE_OFFSET)):
            b = bones[f"{side}_{bone}"]
            n = (b.tail_local - b.head_local).normalized()
            out[(side, limb)] = (b.head_local + n * off, n)
    return out


PLANES = limb_planes()


def chain_of(names_weights) -> str:
    score = {"head": 0.0}
    for name, w in names_weights:
        if name in KEEP_BONES:
            score["head"] += w
            continue
        for limb, keys in (("arm", ARM_KEYS), ("leg", LEG_KEYS)):
            if name[:2] in ("L_", "R_") and any(k in name for k in keys):
                key = f"{name[0]}_{limb}"
                score[key] = score.get(key, 0.0) + w
    best = max(score, key=score.get)
    return best if score[best] > 0.5 else "core"


def cut_and_label(obj) -> dict:
    """Bisect obj's limbs with PLANES and return face index -> region label."""
    to_local = obj.matrix_world.inverted() @ b_arm.matrix_world
    gi = {g.index: g.name for g in obj.vertex_groups}
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    dl = bm.verts.layers.deform.active

    def vchain(v):
        return chain_of([(gi.get(g, ""), w) for g, w in v[dl].items()])

    for (side, limb), (co, no) in PLANES.items():
        tag = f"{side}_{limb}"
        faces = [f for f in bm.faces if all(vchain(v) == tag for v in f.verts)]
        geom = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + faces
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=to_local @ co,
                               plane_no=(to_local.to_3x3() @ no).normalized())
    bm.faces.index_update()
    bm.verts.index_update()
    bm.to_mesh(obj.data)
    labels = {}
    for f in bm.faces:
        votes = {}
        for v in f.verts:
            c = vchain(v)
            votes[c] = votes.get(c, 0) + 1
        c = max(votes, key=votes.get)
        if c in ("L_arm", "R_arm", "L_leg", "R_leg"):
            side, limb = c.split("_")
            co, no = PLANES[(side, limb)]
            centre = obj.matrix_world @ f.calc_center_median()
            beyond = (b_arm.matrix_world.inverted() @ centre - co).dot(no) > 0
            c = f"{'gloves' if limb == 'arm' else 'boots'}_{side}" if beyond else f"upper_{c}"
        labels[f.index] = c
    missing = sum(1 for v in bm.verts if len(v[dl]) == 0)
    if missing:
        print(f"warning: {missing} verts without weights in {obj.name}")
    bm.free()
    return labels


def slot_of_region(label: str) -> str:
    return {"gloves": "Gloves", "boots": "Boots", "head": "Head"}.get(label.split("_")[0], "Torso")


def release_loose_cloth(obj, labels: dict) -> None:
    """Give hanging cloth cut off by the knee plane (robe hem, tunic flaps) back to the torso.

    A connected piece of boot faces that stays above the ankle and hangs well away from the shin is
    part of a garment, not of the boot.
    """
    from mathutils.geometry import intersect_point_line
    to_arm = b_arm.matrix_world.inverted() @ obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    seen, moved = set(), 0
    for f0 in bm.faces:
        if f0.index in seen or not labels[f0.index].startswith("boots_"):
            continue
        side = labels[f0.index].split("_")[1]
        a, b = bones[f"{side}_Calf"].head_local, bones[f"{side}_Foot"].head_local
        island, stack = [], [f0]
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            island.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen and labels[g.index] == labels[f0.index]:
                        seen.add(g.index)
                        stack.append(g)
        pts = [to_arm @ v.co for f in island for v in f.verts]
        dist = 0.0
        for p in pts:
            t = min(max(intersect_point_line(p, a, b)[1], 0.0), 1.0)
            dist += (p - a.lerp(b, t)).length
        if min(p.z for p in pts) > b.z + LOOSE_ANKLE and dist / len(pts) > LOOSE_DIST:
            for f in island:
                labels[f.index] = f"upper_{side}_leg"
            moved += len(island)
    bm.free()
    if moved:
        print(f"{moved} loose cloth faces moved from boots to torso")


a_labels = cut_and_label(a_mesh)
release_loose_cloth(a_mesh, a_labels)
pieces = split_faces(a_mesh, {i: slot_of_region(c) for i, c in a_labels.items()},
                     {s: f"Armor_{s}" for s in ("Torso", "Gloves", "Boots")})
bpy.data.objects.remove(a_mesh)

# 5. Helmet: scale and place over the body's head, skin to Head.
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

# 6. Split the body by which slot covers it.
b_labels = cut_and_label(b_mesh)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
trees = {s: BVHTree.FromObject(o, dg) for s, o in pieces.items()}
mw = b_mesh.matrix_world
n3 = mw.to_3x3().inverted().transposed()
bgi = {g.index: g.name for g in b_mesh.vertex_groups}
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
# grow torso cover by one ring so slivers of skin do not peek between plates
edges = [tuple(e.vertices) for e in b_mesh.data.edges]
ring = {b for a, b in edges if "Torso" in cover[a]} | {a for a, b in edges if "Torso" in cover[b]}
for i in ring:
    if bone_weight(b_mesh.data.vertices[i], KEEP_BONES) <= 0.5:
        cover[i].add("Torso")

body_slot = {}
polys = b_mesh.data.polygons
by_region = {}
for f in polys:
    by_region.setdefault(b_labels[f.index], []).append(f)
for region, faces in by_region.items():
    slot = "Helmet" if region == "head" else slot_of_region(region)
    verts = {i for f in faces for i in f.vertices}
    share = sum(slot in cover[i] for i in verts) / max(len(verts), 1)
    whole = region not in ("core", "head") and slot in pieces and share >= LIMB_FILL
    for f in faces:
        if whole or (slot in pieces and all(slot in cover[i] for i in f.vertices)):
            body_slot[f.index] = slot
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
