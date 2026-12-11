"""Generates the wooden signpost kit (game/assets/models/signposts.glb).

Reference: concept-art/referencje/ref_drogowskaz.jpg

Run headless:  blender -b -P tools/models/gen_signposts.py -- [out.glb] [--render out.png]

Objects (each stands on z = 0 around its post at (0, 0), boards on the front face (-Y),
arrows point along +X):
  Sign_Single         one board of two planks ending in an arrow, near the top
  Sign_Single_Tilted  the same, board hung a little askew
  Sign_Cross          crossroads: three single-plank arrows at different heights, right / left / right
  Sign_Lantern        post with an arm and a brace, iron lantern on a short chain (glass: "Glow")
Every post has a few stones piled around its foot. Wood is built with the fence kit's
beams (gen_fences.py) so signs and fences match. Colours: vertex colours ("Col", sRGB),
material "Wood"; lantern glass uses a second material "Glow" (lit by the game).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_fences as gf  # noqa: E402  (beam, post, paint helpers, wood palette)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "game/assets/models/signposts.glb"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""

BOARD = Vector((0.58, 0.40, 0.26))
BOARD_EDGE = Vector((0.70, 0.52, 0.34))
NAIL = Vector((0.24, 0.23, 0.23))
IRON = Vector((0.27, 0.27, 0.28))
GLASS = Vector((0.93, 0.84, 0.62))
STONE = Vector((0.62, 0.56, 0.48))

POST_W = 0.21
BOARD_T = 0.065


def paint(bm, f, c):
    gf.paint_face(bm, f, Vector((max(0, min(1, c.x)), max(0, min(1, c.y)), max(0, min(1, c.z)))))


def prism(bm, outline, y0, y1, colors, rng, xform=Matrix()):
    """Extrudes a convex outline (x, z) between y0 (front) and y1 (back).
    colors: (front, back, sides). Returns the faces."""
    front = [bm.verts.new(xform @ Vector((x, y0, z))) for x, z in outline]
    back = [bm.verts.new(xform @ Vector((x, y1, z))) for x, z in outline]
    faces = [bm.faces.new(front), bm.faces.new(list(reversed(back)))]
    n = len(outline)
    for k in range(n):
        faces.append(bm.faces.new((front[(k + 1) % n], front[k], back[k], back[(k + 1) % n])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    paint(bm, faces[0], colors[0] * rng.uniform(0.93, 1.06))
    paint(bm, faces[1], colors[1])
    for f in faces[2:]:
        paint(bm, f, colors[2] * rng.uniform(0.92, 1.05))
    return faces


def box(bm, centre, size, color, xform=Matrix(), mat=0):
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    outline = [(-sx, -sz), (sx, -sz), (sx, sz), (-sx, sz)]
    move = xform @ Matrix.Translation(centre)
    faces = prism(bm, outline, -sy, sy, (color, color * 0.8, color * 0.92), random.Random(0), move)
    for f in faces:
        f.material_index = mat
    return faces


def plank(bm, rng, x0, x1, z0, z1, arrow, xform):
    """One plank in the board's plane (x along the board, z up), square back end at x0,
    arrow end at x1. arrow: 'both' (a full point), 'lower' (bottom plank of a two-plank
    arrow: its lower edge slopes up to the tip at z1), 'upper' (its upper edge slopes down
    to the tip at z0)."""
    j = lambda: rng.uniform(-0.012, 0.012)  # noqa: E731  (hand-cut back corners)
    span = z1 - z0
    if arrow == "both":
        cut = span * 0.75
        pts = [(x0 + j(), z0), (x1 - cut, z0), (x1, (z0 + z1) * 0.5), (x1 - cut, z1), (x0 + j(), z1)]
    elif arrow == "lower":
        pts = [(x0 + j(), z0), (x1 - span * 1.1, z0), (x1, z1), (x0 + j(), z1)]
    else:
        pts = [(x0 + j(), z0), (x1, z0), (x1 - span * 1.1, z1), (x0 + j(), z1)]
    shade = BOARD * rng.uniform(0.9, 1.08)
    return prism(bm, pts, -BOARD_T * 0.5, BOARD_T * 0.5, (shade, shade * 0.9, BOARD_EDGE), rng, xform)


def board(bm, rng, z, length, back_x, height, planks, point, tilt, gap=0.014):
    """A board nailed on the post's front face (-Y), centred at height z: from back_x to
    back_x + length, arrow at +X (point = 1) or mirrored to -X (point = -1), turned by
    `tilt` (radians) in its plane; `planks` (1 or 2) planks stacked, a nail each."""
    y = -(POST_W * 0.5 + BOARD_T * 0.5) + 0.005
    xform = Matrix.Translation((0, y, z)) @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Scale(point, 4, (1, 0, 0))
    ph = (height - gap * (planks - 1)) / planks
    for k in range(planks):
        z0 = -height * 0.5 + k * (ph + gap)
        z1 = z0 + ph
        arrow = "both" if planks == 1 else ("lower" if k == 0 else "upper")
        plank(bm, rng, back_x, back_x + length, z0, z1, arrow, xform)
        box(bm, Vector((0.0, -BOARD_T * 0.5 - 0.012, (z0 + z1) * 0.5)), (0.045, 0.03, 0.045), NAIL, xform)


def stones(bm, rng, count, r0, r1):
    """Rounded stones piled in a ring around the foot of the post."""
    for k in range(count):
        a = k / count * math.tau + rng.uniform(-0.25, 0.25)
        r = rng.uniform(r0, r1)
        size = rng.uniform(0.12, 0.19)
        c = Vector((math.cos(a) * r, math.sin(a) * r, size * 0.28))
        pts = []
        for i in range(14):
            d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
            pts.append(c + Vector((d.x * size * rng.uniform(0.85, 1.1), d.y * size * 0.85, d.z * size * 0.7)))
        made = [bm.verts.new(p) for p in pts]
        hull = bmesh.ops.convex_hull(bm, input=made)
        faces = [g for g in hull["geom"] if isinstance(g, bmesh.types.BMFace)]
        for v in [g for g in hull["geom_interior"] if isinstance(g, bmesh.types.BMVert)]:
            bm.verts.remove(v)
        tone = STONE * rng.uniform(0.82, 1.08)
        for f in faces:
            if not f.is_valid:
                continue
            light = 0.78 + 0.3 * max(0.0, f.normal.z) + 0.08 * max(0.0, -f.normal.x)
            paint(bm, f, tone * light * (0.85 if f.calc_center_median().z < 0.03 else 1.0))


def signpost_post(bm, rng, height, lean=Vector((0, 0, 0))):
    gf.post(bm, rng, Vector((0, 0, -0.08)), lean=lean, height=height + 0.08, width=POST_W)


def single(mat, tilted=False):
    rng = random.Random(71 if not tilted else 72)
    bm = bmesh.new()
    signpost_post(bm, rng, 2.0, lean=Vector((0.02, 0.0, 0)))
    tilt = math.radians(-11 if tilted else -2)
    board(bm, rng, 1.66, 1.12, -0.3, 0.34, 2, 1, tilt)
    stones(bm, rng, 7, 0.22, 0.31)
    return gf.make_object("Sign_Single_Tilted" if tilted else "Sign_Single", bm, mat)


def cross(mat):
    rng = random.Random(73)
    bm = bmesh.new()
    signpost_post(bm, rng, 2.05, lean=Vector((-0.04, 0.01, 0)))
    board(bm, rng, 1.78, 1.02, -0.22, 0.2, 1, 1, math.radians(-4))
    board(bm, rng, 1.47, 0.98, -0.24, 0.2, 1, -1, math.radians(5))
    board(bm, rng, 1.16, 1.06, -0.2, 0.2, 1, 1, math.radians(-7))
    stones(bm, rng, 8, 0.22, 0.32)
    return gf.make_object("Sign_Cross", bm, mat)


def lantern_post(mat, glow_mat):
    rng = random.Random(74)
    bm = bmesh.new()
    signpost_post(bm, rng, 2.2)
    # arm over the top and a diagonal brace under it
    gf.beam(bm, rng, [Vector((-0.16, 0, 2.06)), Vector((0.35, 0, 2.07)), Vector((0.8, 0, 2.05))], 0.15, 0.15,
            up=Vector((0, 0, 1)), wobble=0.05, chamfer=0.25)
    gf.beam(bm, rng, [Vector((0.02, 0, 1.56)), Vector((0.44, 0, 1.99))], 0.1, 0.1, up=Vector((0, 1, 0)),
            wobble=0.04, chamfer=0.25)
    # iron band round the arm's end, hook and chain
    lx = 0.62
    box(bm, Vector((lx, 0, 2.06)), (0.07, 0.19, 0.19), IRON)
    box(bm, Vector((lx, 0, 1.93)), (0.035, 0.035, 0.1), IRON)
    box(bm, Vector((lx, 0, 1.84)), (0.05, 0.02, 0.08), IRON)
    # the lantern: base plate, glass body with corner bars, roof, ring
    top = 1.8
    body_h = 0.38
    w = 0.3
    zc = top - 0.06 - body_h * 0.5
    box(bm, Vector((lx, 0, zc)), (w - 0.03, w - 0.03, body_h), GLASS, mat=1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(bm, Vector((lx + sx * (w * 0.5 - 0.02), sy * (w * 0.5 - 0.02), zc)), (0.045, 0.045, body_h + 0.02), IRON)
    # crossbars on the glass (the X of the reference, as a cross)
    box(bm, Vector((lx, -(w * 0.5 - 0.02), zc)), (0.028, 0.03, body_h), IRON)
    box(bm, Vector((lx + (w * 0.5 - 0.02), 0, zc)), (0.03, 0.028, body_h), IRON)
    box(bm, Vector((lx, 0, zc - body_h * 0.5 - 0.025)), (w + 0.04, w + 0.04, 0.05), IRON)
    box(bm, Vector((lx, 0, zc + body_h * 0.5 + 0.02)), (w + 0.05, w + 0.05, 0.04), IRON)
    # roof: a low pyramid
    base_z = zc + body_h * 0.5 + 0.04
    hw = (w + 0.05) * 0.5
    ring = [bm.verts.new(Vector((lx + x, y, base_z))) for x, y in ((-hw, -hw), (hw, -hw), (hw, hw), (-hw, hw))]
    apex = bm.verts.new(Vector((lx, 0, base_z + 0.16)))
    roof = [bm.faces.new((ring[k], ring[(k + 1) % 4], apex)) for k in range(4)]
    roof.append(bm.faces.new(list(reversed(ring))))
    bmesh.ops.recalc_face_normals(bm, faces=roof)
    for f in roof:
        paint(bm, f, IRON * (1.15 if f.normal.z > 0.2 else 0.8))
    box(bm, Vector((lx, 0, base_z + 0.15)), (0.08, 0.03, 0.08), IRON)
    stones(bm, rng, 7, 0.22, 0.31)
    obj = gf.make_object("Sign_Lantern", bm, mat)
    obj.data.materials.append(glow_mat)
    return obj


def render(path):
    names = ["Sign_Single", "Sign_Single_Tilted", "Sign_Cross", "Sign_Lantern"]
    originals = list(bpy.data.objects)
    for col, name in enumerate(names):
        for row, rot in enumerate(((0, 0, 0), (0, 0, math.radians(90)))):
            o = bpy.data.objects[name].copy()
            bpy.context.collection.objects.link(o)
            o.location = (-6.3 + col * 2.2 + row * 8.8, 0, 0)
            o.rotation_euler = rot
        o = bpy.data.objects[name].copy()
        bpy.context.collection.objects.link(o)
        o.location = (-6.3 + col * 2.2, 0, -3.0)
        o.rotation_mode = "ZXY"
        o.rotation_euler = (math.radians(35), 0, math.radians(-30))
    for o in originals:
        o.hide_render = True
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.86, 0.86, 0.87, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.2
    sun.rotation_euler = (math.radians(55), math.radians(-15), math.radians(-35))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 19
    cam.location = (2.6, -20, -0.2)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1900
    scene.render.resolution_y = 1000
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = gf.material("Wood")
    glow = bpy.data.materials.new("Glow")
    for o in (single(mat), single(mat, True), cross(mat), lantern_post(mat, glow)):
        print("%-19s tris: %d" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons)))
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_yup=True, export_colors=True,
                              export_normals=True, export_texcoords=False, export_apply=True)
    print("wrote", OUT)
    if RENDER:
        render(RENDER)


if __name__ == "__main__":
    main()
