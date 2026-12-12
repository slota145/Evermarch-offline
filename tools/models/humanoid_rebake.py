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
# Every clip, in the build's order and at the game's speeds (gen_humanoids.py, "speeds"): a clip's bake starts
# from the pose the one before it left, and walk/run travel, so a clip baked alone can measure differently.
clips = dict(humanoid_clips.PLAYER)
actions = animal_rig.animate(arm, clips, {"run": 5.0, "walk": 1.9})
shown = {n: c for n, c in clips.items() if n == "idle" or n in want}  # idle: the cuts every clip may keep
for label in labels:
    group = [bpy.data.objects[n] for n in sets[label]]
    numbers = humanoid_check.measure(arm, group, {n: actions[n] for n in shown}, shown)
    wrong = humanoid_check.verdict(numbers, clips)
    for line in humanoid_check.report(numbers, wrong):
        print("CHECK %-8s %s" % (label, line))
if os.environ.get("SHEET"):
    label = os.environ["SHEET"]
    import bmesh
    from mathutils import Vector
    PROPS = {"attack": ("r", "sword"), "woodcut": ("r", "axe"), "mine": ("r", "pick"), "skin": ("r", "knife"), "bow": ("l", "bow"),
             "spell": ("r", "staff"), "crossbow": ("r", "crossbow"), "idle_pole": ("r", "staff"), "walk_pole": ("r", "staff"), "run_pole": ("r", "staff")}
    def prop(clip):
        """A plain stand-in in the fist: handle along the grip axis, the working side (edge, bit, back of the bow) along edge_axis."""
        side, kind = PROPS[clip]
        hb = arm.data.bones["hand_" + side]
        e = humanoid_rig.edge_axis(hb)
        f = Vector(humanoid_rig.GRIP_AXIS)
        u = f.cross(e)
        mid = Vector(hb.head_local) + e * 0.06 + Vector((0, 0, -0.035))
        bm = bmesh.new()
        def box(lo, hi):  # (along the handle, toward the working side, across)
            vs = [bm.verts.new(mid + f * a + e * b + u * c) for a in (lo[0], hi[0]) for b in (lo[1], hi[1]) for c in (lo[2], hi[2])]
            for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
                bm.faces.new([vs[i] for i in q])
        if kind == "sword":  # single edge: the blade is wide toward the edge, the guard sticks out further on that side
            box((-0.12, -0.015, -0.015), (0.1, 0.015, 0.015))
            box((0.1, -0.03, -0.012), (0.12, 0.09, 0.012))
            box((0.12, -0.012, -0.006), (0.8, 0.05, 0.006))
        elif kind == "knife":
            box((-0.06, -0.012, -0.012), (0.05, 0.012, 0.012))
            box((0.05, -0.008, -0.005), (0.2, 0.035, 0.005))
        elif kind == "axe":
            box((-0.3, -0.015, -0.015), (0.5, 0.015, 0.015))
            box((0.38, 0.0, -0.01), (0.52, 0.17, 0.01))
        elif kind == "pick":
            box((-0.3, -0.015, -0.015), (0.5, 0.015, 0.015))
            box((0.46, -0.1, -0.012), (0.5, 0.3, 0.012))
        elif kind == "staff":  # a long shaft, the knob at the top
            box((-0.55, -0.018, -0.018), (0.93, 0.018, 0.018))
            box((0.84, -0.05, -0.05), (0.98, 0.05, 0.05))
        elif kind == "crossbow":  # the grip is the handle; the stock runs toward the working side (its front), the prod across
            box((-0.06, -0.03, -0.025), (0.05, 0.03, 0.025))
            box((0.02, -0.35, -0.025), (0.08, 0.49, 0.025))
            box((0.04, 0.42, -0.35), (0.07, 0.46, 0.35))
        elif kind == "bow":  # the stave bends back toward the figure, the string runs behind the grip
            n = 8
            for k in range(-n, n):
                a0, a1 = 0.6 * k / n, 0.6 * (k + 1) / n
                b = -0.14 * ((a0 + a1) / 1.2) ** 2
                box((a0, b - 0.012, -0.012), (a1, b + 0.012, 0.012))
            box((-0.6, -0.143, -0.003), (0.6, -0.137, 0.003))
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
