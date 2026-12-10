"""Slims CC0 tree models (Quaternius Stylized Nature MegaKit, glTF) for phones.

The bark has most of the triangles, but the top-down camera hardly sees it: the bark
part of each tree is decimated to a target triangle count, the leaves (alpha cards)
stay as they are. Normal maps are dropped (the game's decor shader does not use them).

  blender -b -P tools/models/slim_trees.py -- <megakit glTF dir> <out dir> Name:bark_tris [...]

Example:
  blender -b -P tools/models/slim_trees.py -- MegaKit/glTF game/assets/nature/trees \\
      CommonTree_1:400 Pine_5:300 DeadTree_1:900

Textures are written next to the .gltf files; shrink them afterwards (max 512 px).
"""
import os
import sys

import bpy


def tris(obj) -> int:
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def select_only(objs) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def drop_normal_maps() -> None:
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        nodes = mat.node_tree.nodes
        for n in list(nodes):
            if n.type == "NORMAL_MAP":
                for link in n.inputs["Color"].links:
                    nodes.remove(link.from_node)
                nodes.remove(n)


def slim(src: str, dst: str, name: str, bark_target: int) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(src, name + ".gltf"))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    before = sum(tris(o) for o in meshes)
    for o in meshes:
        select_only([o])
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="MATERIAL")
        bpy.ops.object.mode_set(mode="OBJECT")
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in meshes:
        mats = [m.name for m in o.data.materials if m]
        n = tris(o)
        if any(m.startswith("Bark") for m in mats) and n > bark_target:
            mod = o.modifiers.new("slim", "DECIMATE")
            mod.ratio = bark_target / n
            select_only([o])
            bpy.ops.object.modifier_apply(modifier=mod.name)
    select_only(meshes)
    bpy.ops.object.join()
    drop_normal_maps()
    after = sum(tris(o) for o in bpy.context.scene.objects if o.type == "MESH")
    bpy.ops.export_scene.gltf(filepath=os.path.join(dst, name + ".gltf"), export_format="GLTF_SEPARATE",
                              export_animations=False, export_yup=True)
    print("SLIM %s %d -> %d" % (name, before, after))


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:]
    src, dst = argv[0], argv[1]
    os.makedirs(dst, exist_ok=True)
    for spec in argv[2:]:
        name, target = spec.split(":")
        slim(src, dst, name, int(target))


main()
