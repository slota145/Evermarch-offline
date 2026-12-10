"""Fit a Tripo-rigged armor model onto a Tripo-rigged body so armor can be equipped/unequipped.

Both inputs must use the same Tripo biped skeleton (identical bone names).
Usage: blender -b -P fit_armor.py -- body.glb armor.glb out.glb [out.blend]

Steps:
1. Pose the armor skeleton so every bone matches the body's rest bone, bake that pose into
   the armor mesh, and re-bind the armor mesh to the body skeleton (same vertex groups).
2. Drop armor vertices that belong to the head (the body's head stays visible).
3. Split the body into Body_Visible (always shown) and Body_UnderArmor (hidden while the armor
   is worn), found by casting rays from body vertices outwards against the armor surface.
"""
import sys
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:]
BODY, ARMOR, OUT = args[0], args[1], args[2]
BLEND = args[3] if len(args) > 3 else None

HEAD_BONES = {"Head", "FacialBone", "L_Eye", "R_Eye"}
COVER_DIST = 0.08  # armor this far outside the skin hides it (model height = 1.0)
COVER_IN = 0.05  # skin this far outside the armor is hidden too


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in new if o.name.startswith("Icosphere")]:
        new.remove(o)
        bpy.data.objects.remove(o)
    arm = next(o for o in new if o.type == "ARMATURE")
    mesh = next(o for o in new if o.type == "MESH")
    return arm, mesh


bpy.ops.wm.read_factory_settings(use_empty=True)
b_arm, b_mesh = load(BODY)
a_arm, a_mesh = load(ARMOR)
b_arm.name, b_mesh.name = "Armature", "Body"
a_arm.name, a_mesh.name = "ArmorRig", "Armor_Plate"

# 1. Retarget the armor mesh onto the body skeleton.
bpy.context.view_layer.objects.active = a_arm
bpy.ops.object.mode_set(mode="EDIT")
for eb in a_arm.data.edit_bones:
    eb.use_connect = False
bpy.ops.object.mode_set(mode="OBJECT")
to_a = a_arm.matrix_world.inverted() @ b_arm.matrix_world


def depth(bone):
    d = 0
    while bone.parent:
        bone, d = bone.parent, d + 1
    return d


for pb in sorted(a_arm.pose.bones, key=lambda p: depth(p.bone)):
    src = b_arm.data.bones.get(pb.name)
    if src is None:
        print("missing bone in body:", pb.name)
        continue
    pb.matrix = to_a @ src.matrix_local
    bpy.context.view_layer.update()

dg = bpy.context.evaluated_depsgraph_get()
baked = bpy.data.meshes.new_from_object(a_mesh.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
world = a_mesh.matrix_world.copy()
a_mesh.modifiers.clear()
a_mesh.data = baked
a_mesh.parent = None
a_mesh.matrix_world = world
a_mesh.data.transform(b_arm.matrix_world.inverted() @ a_mesh.matrix_world)
a_mesh.matrix_world = b_arm.matrix_world
a_mesh.parent = b_arm
a_mesh.matrix_parent_inverse = b_arm.matrix_world.inverted()
mod = a_mesh.modifiers.new("Armature", "ARMATURE")
mod.object = b_arm
bpy.data.objects.remove(a_arm)

# 2. Remove the armor's head.
gi = {g.index: g.name for g in a_mesh.vertex_groups}
bm = bmesh.new()
bm.from_mesh(a_mesh.data)
dl = bm.verts.layers.deform.active
kill = [v for v in bm.verts if sum(w for g, w in v[dl].items() if gi.get(g) in HEAD_BONES) > 0.5]
bmesh.ops.delete(bm, geom=kill, context="VERTS")
bm.to_mesh(a_mesh.data)
bm.free()
print("armor head verts removed:", len(kill))

# 3. Split the body into visible / under-armor parts.
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
tree = BVHTree.FromObject(a_mesh, dg)  # armor in world space
mw = b_mesh.matrix_world
n3 = mw.to_3x3().inverted().transposed()
bgi = {g.index: g.name for g in b_mesh.vertex_groups}
KEEP_BONES = HEAD_BONES | {"NeckTwist01", "NeckTwist02"}
covered = set()
for v in b_mesh.data.vertices:
    if sum(g.weight for g in v.groups if bgi.get(g.group) in KEEP_BONES) > 0.5:
        continue
    p = mw @ v.co
    n = (n3 @ v.normal).normalized()
    # armor just outside the skin, or skin poking out through the armor
    if tree.ray_cast(p, n, COVER_DIST)[0] is not None or tree.ray_cast(p, -n, COVER_IN)[0] is not None:
        covered.add(v.index)
# grow by one ring so thin slivers of skin do not peek between armor plates
edges = [tuple(e.vertices) for e in b_mesh.data.edges]
ring = {b for a, b in edges if a in covered} | {a for a, b in edges if b in covered}
covered |= {i for i in ring
            if sum(g.weight for g in b_mesh.data.vertices[i].groups if bgi.get(g.group) in KEEP_BONES) <= 0.5}
print("body verts covered:", len(covered), "/", len(b_mesh.data.vertices))
under = b_mesh.copy()
under.data = b_mesh.data.copy()
under.name = "Body_UnderArmor"
bpy.context.scene.collection.objects.link(under)
b_mesh.name = "Body_Visible"


def keep(obj, want_covered):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    drop = [f for f in bm.faces if all(v.index in covered for v in f.verts) != want_covered]
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    return len(obj.data.polygons)


print("Body_Visible tris:", keep(b_mesh, False), "Body_UnderArmor tris:", keep(under, True),
      "Armor tris:", len(a_mesh.data.polygons))

bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_skins=True, export_animations=False)
if BLEND:
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
