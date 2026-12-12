"""Lays a model's silhouette over the silhouette cut out of a reference drawing and scores the overlap.

Run headless:  blender -b -P tools/models/fit_silhouette.py -- <model.glb> <reference mask.png> <out overlay.png> [elevation deg]

The model is projected like the reference sheets are drawn (from the front, looking down by `elevation`),
scaled to the mask's width and stood on the same baseline. Overlay: white = both, red = only the reference
(the model is missing mass there), blue = only the model (too much). Prints IoU 0..1.
"""
import math
import sys

import bpy
import numpy as np
from PIL import Image, ImageDraw

a = sys.argv[sys.argv.index("--") + 1:]
model, ref_path, out = a[0], a[1], a[2]
el = math.radians(float(a[3]) if len(a) > 3 else 38.0)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=model)
tris = []
for o in bpy.context.scene.objects:
    if o.type != "MESH":
        continue
    m = o.data
    m.calc_loop_triangles()
    w = [o.matrix_world @ v.co for v in m.vertices]
    for t in m.loop_triangles:
        tris.append([(w[i].x, w[i].z * math.cos(el) + w[i].y * math.sin(el)) for i in t.vertices])
ref = np.asarray(Image.open(ref_path).convert("L")) > 127
H, W = ref.shape
xs = [p[0] for t in tris for p in t]
ys = [p[1] for t in tris for p in t]
k = W / (max(xs) - min(xs))
img = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(img)
for t in tris:
    d.polygon([((x - min(xs)) * k, H - 1 - (y - min(ys)) * k) for x, y in t], fill=255)
mine = np.asarray(img) > 127
iou = (ref & mine).sum() / max(1, (ref | mine).sum())
rgb = np.zeros((H, W, 3), "uint8")
rgb[ref & mine] = (235, 235, 235)
rgb[ref & ~mine] = (220, 50, 50)
rgb[~ref & mine] = (60, 90, 230)
Image.fromarray(rgb).save(out)
print("IOU %s %.3f  model height/width %.2f  reference %.2f" % (model.split("/")[-1], iou, (max(ys) - min(ys)) / (max(xs) - min(xs)), H / W))
