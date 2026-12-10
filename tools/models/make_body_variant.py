"""Make a body-type variant of a Tripo-rigged humanoid by rescaling bones, then bake it as the new rest pose.
Shows that one base body + one skeleton can produce other humanoid builds (e.g. a stocky dwarf).
Usage: blender -b -P make_body_variant.py -- body.glb out.glb [preset]   (presets: dwarf, tall)
"""
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = argv[0], argv[1]
PRESET = argv[2] if len(argv) > 2 else "dwarf"
# bone-name fragment -> (scale across, scale along the bone, scale across); y is along the bone
PRESETS = {
    "dwarf": {"Thigh": (1.25, 0.72, 1.25), "Calf": (1.25, 0.75, 1.25), "Foot": (1.15, 1.0, 1.15),
              "Spine01": (1.22, 0.95, 1.22), "Spine02": (1.25, 0.95, 1.25), "Waist": (1.2, 1.0, 1.2),
              "Upperarm": (1.25, 0.85, 1.25), "Forearm": (1.2, 0.85, 1.2), "Clavicle": (1.0, 1.15, 1.0),
              "Head": (1.08, 1.08, 1.08)},
    "tall": {"Thigh": (0.92, 1.12, 0.92), "Calf": (0.92, 1.12, 0.92), "Spine01": (0.92, 1.06, 0.92),
             "Spine02": (0.92, 1.06, 0.92), "Upperarm": (0.92, 1.08, 0.92), "Forearm": (0.92, 1.08, 0.92)},
}

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]:
    bpy.data.objects.remove(o)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for b in arm.data.bones:
    b.inherit_scale = "NONE"  # each bone keeps its own scale, children only follow its length
for pb in arm.pose.bones:
    for frag, s in PRESETS[PRESET].items():
        if frag in pb.name and "Twist" not in pb.name:
            pb.scale = s
bpy.context.view_layer.update()
for m in meshes:  # bake the deformation into the mesh, keep weights
    bpy.context.view_layer.objects.active = m
    dg = bpy.context.evaluated_depsgraph_get()
    data = bpy.data.meshes.new_from_object(m.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    m.data = data
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")
bpy.ops.pose.select_all(action="SELECT")
bpy.ops.pose.armature_apply(selected=False)
bpy.ops.object.mode_set(mode="OBJECT")
for b in arm.data.bones:
    b.inherit_scale = "FULL"
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_skins=True, export_animations=False)
