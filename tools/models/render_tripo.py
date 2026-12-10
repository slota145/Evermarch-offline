import bpy, sys, math, random, mathutils
args = sys.argv[sys.argv.index('--')+1:]
D, OUT = args[0], args[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = 2400, 1000
sc.render.film_transparent = False
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.42, 0.45, 0.5, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.8

def imp(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{D}/dec_{name}.glb")
    new = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in new if o.name.startswith('Icosphere')]:
        new.remove(o); bpy.data.objects.remove(o)
    return new

def bbox(objs):
    dg = bpy.context.evaluated_depsgraph_get(); pts = []
    for o in objs:
        if o.type != 'MESH': continue
        e = o.evaluated_get(dg); pts += [e.matrix_world @ v.co for v in e.data.vertices]
    lo = mathutils.Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = mathutils.Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi

def place(objs, x, rot):
    roots = [o for o in objs if o.parent is None]
    bpy.context.view_layer.update()
    lo, hi = bbox(objs); s = 1.8 / (hi.z - lo.z); c = (lo + hi) / 2
    for r in roots:
        r.location = (r.location - mathutils.Vector((c.x, c.y, lo.z))) * s
        r.scale = r.scale * s
        r.location = mathutils.Matrix.Rotation(math.radians(rot), 3, 'Z') @ r.location
        r.rotation_mode = 'XYZ'; r.rotation_euler.z += math.radians(rot)
        r.location.x += x
    bpy.context.view_layer.update()
    lo, hi = bbox(objs); k = 1.8 / (hi.z - lo.z)
    if abs(k - 1) > 0.01:
        for r in roots:
            r.scale = r.scale * k
            r.location = mathutils.Vector((x, 0, 0)) + (r.location - mathutils.Vector((x, 0, 0))) * k
        bpy.context.view_layer.update()
        lo, hi = bbox(objs)
        for r in roots: r.location += mathutils.Vector((x - (lo.x+hi.x)/2, -(lo.y+hi.y)/2, -lo.z))
        bpy.context.view_layer.update()

X = [-4.2, -2.8, -1.4, 0.0, 1.4, 2.8, 4.2]
for i, rot in enumerate([-90, 0, 90]):
    place(imp('base'), X[i], rot)
rig = imp('rigged')
arm = [o for o in rig if o.type == 'ARMATURE'][0]
bpy.context.view_layer.update()
AW = arm.matrix_world
for bn, ax, deg in [('L_Upperarm','X',-55),('R_Upperarm','X',55),('L_Thigh','Y',-25),('R_Thigh','Y',20),('L_Calf','Y',30),('L_Forearm','Z',-35),('R_Forearm','Z',35),('Head','Z',15)]:
    pb = arm.pose.bones.get(bn)
    if pb is None: print('no bone', bn); continue
    m = pb.matrix.copy(); t = m.translation.copy()
    rw = mathutils.Matrix.Rotation(math.radians(deg), 4, ax)
    r = AW.inverted() @ rw @ AW
    r.translation = (0, 0, 0)
    pb.matrix = mathutils.Matrix.Translation(t) @ r @ mathutils.Matrix.Translation(-t) @ m
    bpy.context.view_layer.update()
place(rig, X[3], -90)
random.seed(3)
for k, rot in enumerate([-90, 90]):
    parts = imp('parts'); place(parts, X[4+k], rot)
    for o in parts:
        if o.type != 'MESH': continue
        random.seed(hash(o.name) % 1000)
        mat = bpy.data.materials.new('p'); mat.use_nodes = True
        mat.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (*[random.random()*0.8+0.15 for _ in range(3)], 1)
        o.data.materials.clear(); o.data.materials.append(mat)
# exploded textured parts
parts = imp('parts'); place(parts, X[6], -90)
lo, hi = bbox(parts); c = (lo + hi) / 2
for o in parts:
    if o.type != 'MESH': continue
    l2, h2 = bbox([o]); oc = (l2 + h2) / 2
    d = oc - c; d.y = 0; d.z *= 0.6
    o.location += d * 0.45 + mathutils.Vector((0, 0, (oc.z - c.z) * 0.15))
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 10.2
cam.location = (0, -12, 1.0); cam.rotation_euler = (math.radians(90), 0, 0)
for e, rx, rz in [(3.5, 50, -30), (1.5, 60, 150)]:
    l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'SUN')); l.data.energy = e
    l.rotation_euler = (math.radians(rx), 0, math.radians(rz)); sc.collection.objects.link(l)
sc.render.filepath = OUT; bpy.ops.render.render(write_still=True)
