import bpy, sys, math, mathutils
OUT = sys.argv[-1]
src = sys.argv[sys.argv.index('--')+1]
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = 2600, 1000
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.42, 0.45, 0.5, 1)
base = {o.name: o for o in bpy.data.objects}
arm0 = base['Armature']
def copy_rig(x, rot, show, moves=()):
    arm = arm0.copy(); arm.data = arm0.data.copy(); arm.hide_render = False; sc.collection.objects.link(arm)
    for n in ['Body_Visible','Body_UnderArmor','Armor_Plate']:
        if n not in show: continue
        o = base[n].copy(); o.hide_render = False; sc.collection.objects.link(o); o.parent = arm
        o.modifiers['Armature'].object = arm
    arm.rotation_mode = 'XYZ'; arm.rotation_euler.z += math.radians(rot)
    arm.scale = (1.8,)*3; arm.location = (x, 0, 0)
    bpy.context.view_layer.update(); AW = arm.matrix_world
    for bn, ax, deg in moves:
        pb = arm.pose.bones[bn]; m = pb.matrix.copy(); t = m.translation.copy()
        r = AW.inverted() @ mathutils.Matrix.Rotation(math.radians(deg), 4, ax) @ AW; r.translation = (0,0,0)
        pb.matrix = mathutils.Matrix.Translation(t) @ r @ mathutils.Matrix.Translation(-t) @ m
        bpy.context.view_layer.update()
for n in ['Body_Visible','Body_UnderArmor','Armor_Plate']: base[n].hide_render = True
ALL = ['Body_Visible','Body_UnderArmor']; ARM = ['Body_Visible','Armor_Plate']
WALK = [('L_Upperarm','X',-55),('R_Upperarm','X',55),('L_Thigh','Y',-30),('R_Thigh','Y',25),('L_Calf','Y',35),('L_Upperarm','Y',25),('R_Upperarm','Y',-25),('L_Forearm','Z',-35),('R_Forearm','Z',35),('Head','Z',15)]
copy_rig(-4.8, -90, ALL)
copy_rig(-3.2, 180, ALL)
copy_rig(-1.4, -90, ARM)
copy_rig(0.4, 90, ARM)
copy_rig(2.1, -60, ARM, WALK)
copy_rig(3.6, -60, ALL, WALK)
copy_rig(5.0, -90, ['Armor_Plate'])
for o in base.values():
    if o.type == 'ARMATURE': o.hide_render = True
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 12.2; cam.location = (0.1, -12, 0.95); cam.rotation_euler = (math.radians(90), 0, 0)
for e, rx, rz in [(3.5, 50, -30), (1.5, 60, 150)]:
    l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'SUN')); l.data.energy = e
    l.rotation_euler = (math.radians(rx), 0, math.radians(rz)); sc.collection.objects.link(l)
sc.render.filepath = OUT; bpy.ops.render.render(write_still=True)
