"""Put a generated hand tool (axe, pickaxe...) into tool-socket space for add_animations.py --tools.

Socket space: the handle runs along +Y with the tool head at the +Y end, the working edge (axe blade, pick
points) looks along -Z, and the origin is where the middle of the two-handed grip sits. The input can lie any
way round: the handle is the longest axis of the mesh, the head is its bulkier end, and the working edge is the
side on which the head sticks out furthest from the handle.

Usage:
  blender -b -P prepare_tool.py -- in.glb out.glb --length 0.55 [--head-length 0.44] [--grip 0.22]
      [--flip-edge] [--preview out.png]

--length: tool length in model units (characters are about 1.0 tall). --grip: where the grip centre sits along
the handle, as a fraction of the length from the butt end. --head-length: generated tools come out short and
chunky; with this the tool is first scaled to this length (which sets the head size) and then only the handle
below the head is stretched to reach --length. --flip-edge: use the opposite side of the head as the working
edge (e.g. the other point of a pickaxe).
"""
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]


def opt(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


SRC, OUT = argv[0], argv[1]
LENGTH, GRIP, PREVIEW = float(opt("--length", 0.55)), float(opt("--grip", 0.22)), opt("--preview")
HEAD_LENGTH = float(opt("--head-length", LENGTH))
HEAD_PART = 0.35  # the top part of the tool that keeps its proportions when the handle is stretched

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
tool = meshes[0]
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in [o for o in bpy.data.objects if o is not tool]:
    bpy.data.objects.remove(o, do_unlink=True)

pts = np.array([v.co for v in tool.data.vertices])
centre = (pts.max(0) + pts.min(0)) / 2
_, _, axes = np.linalg.svd(pts - pts.mean(0), full_matrices=False)
handle = axes[0]
along = (pts - centre) @ handle
side = (pts - centre) - np.outer(along, handle)
radius = np.linalg.norm(side, axis=1)
# The head is the end where the mesh reaches furthest from the handle axis.
if radius[along < 0].max() > radius[along > 0].max():
    handle, along = -handle, -along
head = along > along.max() - (along.max() - along.min()) * 0.3
# Working edge: the direction in which the head sticks out furthest.
edge = side[head][np.argmax(radius[head])]
edge = edge / np.linalg.norm(edge)
y, z = Vector(handle), Vector(edge) * (1 if "--flip-edge" in argv else -1)
z = (z - y * z.dot(y)).normalized()
x = y.cross(z)
to_socket = Matrix((x, y, z)).to_4x4() @ Matrix.Translation(-Vector(centre))
tool.data.transform(to_socket)
low = min(v.co.y for v in tool.data.vertices)
high = max(v.co.y for v in tool.data.vertices)
tool.data.transform(Matrix.Scale(HEAD_LENGTH / (high - low), 4) @ Matrix.Translation((0, -low, 0)))
# Stretch the handle (everything below the head) so the whole tool reaches LENGTH; butt end at y = 0.
split = HEAD_LENGTH * (1 - HEAD_PART)
stretch = (LENGTH - HEAD_LENGTH * HEAD_PART) / split
for v in tool.data.vertices:
    v.co.y = v.co.y * stretch if v.co.y < split else v.co.y + split * (stretch - 1)
tool.data.transform(Matrix.Translation((0, -LENGTH * GRIP, 0)))
# The handle itself should run through the origin: centre the grip section on the Y axis.
near = [v.co for v in tool.data.vertices if abs(v.co.y) < LENGTH * 0.12]
if near:
    cx = (max(c.x for c in near) + min(c.x for c in near)) / 2
    cz = (max(c.z for c in near) + min(c.z for c in near)) / 2
    tool.data.transform(Matrix.Translation((-cx, 0, -cz)))
    grip_r = max(math.hypot(c.x - cx, c.z - cz) for c in near)
    print(f"handle radius at the grip: {grip_r:.4f}")
co = np.array([v.co for v in tool.data.vertices])
print("faces", len(tool.data.polygons), "size", [round(float(d), 3) for d in co.max(0) - co.min(0)])

if PREVIEW:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.76, 0.78, 1)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = LENGTH * 1.25
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 500, 500
    views = [Vector((1, 0, 0)), Vector((0.6, -0.5, 0.6)), Vector((0, 0, 1))]
    sheet = np.zeros((500, 500 * len(views), 4), dtype=np.float32)
    for i, d in enumerate(views):
        d.normalize()
        cam.location = Vector((0, LENGTH * (0.5 - GRIP), 0)) + d * 3
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = PREVIEW + f".{i}.png"
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(sc.render.filepath)
        px = np.empty(500 * 500 * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        sheet[:, i * 500:(i + 1) * 500] = px.reshape(500, 500, 4)
    out = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw, out.file_format = PREVIEW, "PNG"
    out.save()

bpy.ops.object.select_all(action="DESELECT")
tool.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True)
print("saved", OUT)
