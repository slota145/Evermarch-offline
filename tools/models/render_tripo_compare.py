import bpy, sys, math, random, mathutils
D = sys.argv[sys.argv.index('--')+1]; OUT = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = 2800, 1050
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.42, 0.45, 0.5, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.8
def imp(f):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f"{D}/{f}")
    new = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in new if o.name.startswith('Icosphere')]: new.remove(o); bpy.data.objects.remove(o)
    for o in new:
        if o.type == 'MESH':
            o.data = o.data.copy()
            o.data.materials.clear() if False else None
            for i, m in enumerate(o.data.materials): o.data.materials[i] = m.copy()
    return new
def bbox(objs):
    dg = bpy.context.evaluated_depsgraph_get(); pts = []
    for o in objs:
        if o.type == 'MESH':
            e = o.evaluated_get(dg); pts += [e.matrix_world @ v.co for v in e.data.vertices]
    return (mathutils.Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            mathutils.Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))
def place(objs, x, rot):
    roots = [o for o in objs if o.parent is None]
    for r in roots:
        r.location = mathutils.Matrix.Rotation(math.radians(rot), 3, 'Z') @ r.location
        r.rotation_mode = 'XYZ'; r.rotation_euler.z += math.radians(rot)
    bpy.context.view_layer.update()
    lo, hi = bbox(objs); k = 1.8 / (hi.z - lo.z)
    for r in roots: r.scale = r.scale * k; r.location = r.location * k
    bpy.context.view_layer.update(); lo, hi = bbox(objs)
    for r in roots: r.location += mathutils.Vector((x - (lo.x+hi.x)/2, -(lo.y+hi.y)/2, -lo.z))
    bpy.context.view_layer.update()
def wire(objs):
    for o in objs:
        if o.type != 'MESH': continue
        for m in o.data.materials:
            nt = m.node_tree; b = nt.nodes['Principled BSDF']; src = b.inputs[0].links[0].from_socket if b.inputs[0].links else None
            wf = nt.nodes.new('ShaderNodeWireframe'); wf.use_pixel_size = True; wf.inputs[0].default_value = 1.2
            mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
            nt.links.new(wf.outputs[0], mx.inputs[0])
            if src: nt.links.new(src, mx.inputs[6])
            else: mx.inputs[6].default_value = b.inputs[0].default_value
            mx.inputs[7].default_value = (0.05, 0.05, 0.08, 1)
            nt.links.new(mx.outputs[2], b.inputs[0])
def pose(objs, moves):
    arm = [o for o in objs if o.type == 'ARMATURE'][0]; bpy.context.view_layer.update(); AW = arm.matrix_world
    for bn, ax, deg in moves:
        pb = arm.pose.bones.get(bn)
        if pb is None: print('no bone', bn); continue
        m = pb.matrix.copy(); t = m.translation.copy()
        r = AW.inverted() @ mathutils.Matrix.Rotation(math.radians(deg), 4, ax) @ AW; r.translation = (0, 0, 0)
        pb.matrix = mathutils.Matrix.Translation(t) @ r @ mathutils.Matrix.Translation(-t) @ m
        bpy.context.view_layer.update()
X = [-5.6 + 1.6*i for i in range(8)]
place(imp('dec_base.glb'), X[0], -90)
o = imp('dec_base.glb'); wire(o); place(o, X[1], -90)
place(imp('lp_base.glb'), X[2], -90)
o = imp('lp_base.glb'); wire(o); place(o, X[3], -90)
place(imp('lp_base.glb'), X[4], 0)
place(imp('lp_base.glb'), X[5], 90)
o = imp('lp_rigged.glb')
pose(o, [('L_Upperarm','X',-55),('R_Upperarm','X',55),('L_Thigh','Y',-30),('R_Thigh','Y',25),('L_Calf','Y',35),('L_Upperarm','Y',25),('R_Upperarm','Y',-25),('L_Forearm','Z',-35),('R_Forearm','Z',35),('Head','Z',15)])
place(o, X[6], -60)
o = imp('lp_parts.glb'); place(o, X[7], -90)
for p in o:
    if p.type == 'MESH':
        random.seed(hash(p.name) % 997); mat = bpy.data.materials.new('p'); mat.use_nodes = True
        mat.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (*[random.random()*0.8+0.15 for _ in range(3)], 1)
        p.data.materials.clear(); p.data.materials.append(mat)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 13.2; cam.location = (0, -12, 1.0); cam.rotation_euler = (math.radians(90), 0, 0)
for e, rx, rz in [(3.5, 50, -30), (1.5, 60, 150)]:
    l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'SUN')); l.data.energy = e
    l.rotation_euler = (math.radians(rx), 0, math.radians(rz)); sc.collection.objects.link(l)
sc.render.filepath = OUT; bpy.ops.render.render(write_still=True)
