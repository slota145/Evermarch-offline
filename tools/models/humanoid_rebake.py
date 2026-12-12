"""Tries clips on a figure kept by gen_humanoids.py (KEEP_BLEND=file.blend) without building it again:
blender -b file.blend -P tools/models/humanoid_rebake.py -- <out dir> clip,clip [set,set]
Prints the check of humanoid_check.py; SHEET=<set> also renders eight moments of every clip (VIEWS=side,front,top)
with a plain stick in the hand where a tool or weapon belongs."""
import bpy, sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animal_rig, humanoid_rig, humanoid_clips, humanoid_check
from mathutils import Matrix
args = sys.argv[sys.argv.index("--") + 1:]
out, want = args[0], args[1].split(",")
sets = json.loads(bpy.context.scene["sets"])
labels = args[2].split(",") if len(args) > 2 else list(sets)
humanoid_rig.DEBUG = bool(os.environ.get("DBG"))
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
arm.animation_data_clear()
arm.animation_data_create()
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
clips = {n: c for n, c in humanoid_clips.PLAYER.items() if n == "idle" or n in want}
actions = animal_rig.animate(arm, clips)
for label in labels:
    group = [bpy.data.objects[n] for n in sets[label]]
    numbers = humanoid_check.measure(arm, group, actions, clips)
    wrong = humanoid_check.verdict(numbers, clips)
    for line in humanoid_check.report(numbers, wrong):
        print("CHECK %-8s %s" % (label, line))
if os.environ.get("SHEET"):
    label = os.environ["SHEET"]
    import bmesh
    from mathutils import Vector
    PROPS = {"attack": ("r", 0.12, 0.8, 0.0), "woodcut": ("r", 0.36, 0.5, 0.16), "mine": ("r", 0.36, 0.5, 0.3), "skin": ("r", 0.06, 0.2, 0.0), "bow": ("l", 0.6, 0.6, 0.0)}
    def prop(clip):
        side, back, fwd, head = PROPS[clip]
        hb = arm.data.bones["hand_" + side]
        mid = Vector(hb.head_local) + (Vector(hb.tail_local) - Vector(hb.head_local)).normalized() * 0.06 + Vector((0, 0, -0.035))
        bm = bmesh.new()
        def box(lo, hi):
            vs = [bm.verts.new(mid + Vector((x, y, z))) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
            for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
                bm.faces.new([vs[i] for i in f])
        box((-0.015, -fwd, -0.015), (0.015, back, 0.015))
        if head:
            box((-0.012, -fwd, -head), (0.012, -fwd + 0.1, 0.03 if clip == "woodcut" else head))
        me = bpy.data.meshes.new("prop")
        bm.to_mesh(me)
        o = bpy.data.objects.new("prop", me)
        bpy.context.collection.objects.link(o)
        o.vertex_groups.new(name="hand_" + side).add(range(len(me.vertices)), 1.0, "REPLACE")
        o.modifiers.new("Armature", "ARMATURE").object = arm
        return o
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = True
    views = {"side": animal_rig.SIDE_VIEW, "front": Matrix.Rotation(math.radians(-35), 4, "Z"),
             "top": Matrix.Rotation(math.radians(55), 4, "X") @ Matrix.Rotation(math.radians(-150), 4, "Z")}
    for n in want:
        group = [bpy.data.objects[x] for x in sets[label]] + ([prop(n)] if n in PROPS else [])
        whole = humanoid_rig.joined(group, "anim")
        whole.hide_render = False
        for tag in os.environ.get("VIEWS", "side,front").split(","):
            animal_rig.render_sheet(os.path.join(out, "%s_%s.png" % (n, tag)), whole, arm, {n: actions[n]}, clips, view=views[tag],
                                    size=2.3, width=4000)
            whole.hide_render = False
            for o in list(bpy.data.objects):
                if o.type == "MESH" and o != whole:
                    o.hide_render = True
            for o in list(bpy.data.objects):
                if o.type in ("LIGHT", "CAMERA"):
                    bpy.data.objects.remove(o)
        whole.hide_render = True
