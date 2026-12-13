"""The hero: a human in heroic proportions with its sets of armour (D-380, D-382).

blender -b -P tools/models/gen_human.py -- <out.glb> [--game] [--check] [--render sheet.png] [--compare cmp.png]

The body is measured from concept-art/referencje/ref_czlowiek_cialo_a.jpg and built in that sheet's pose (arms
lowered and away from the body, elbows a little bent), so its outline can be laid over the drawing directly:
1. cross-sections from the sheet's front and side views (trunk, legs, head) and along the arms' bones, laid as
   "clay" with the muscles, face and hands on top, and fused into one dense skin (human_mesh.Clay);
2. the game's pieces are cut out of that skin and collapsed to their triangle budgets: "Body" (head, hands,
   feet), "Undercloth" (shirt and trousers a few millimetres over the skin), "Hair";
3. the armature stands in a T-pose (the clips of humanoid_clips.py count their angles from it); every piece is
   taken back from the sheet's pose to that rest pose (human_mesh.to_rest), so the armature posed like the sheet
   shows exactly what was modelled.
Coordinates: metres, front is -Y, up is +Z, the figure's left is +X.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "build/human.glb"


def _arg(name):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else ""


RENDER, COMPARE, STAGE = _arg("--render"), _arg("--compare"), _arg("--stage")
GAME = "--game" in ARGS    # skeleton and the player's clips, as assets/characters/player.glb has them
CHECK = "--check" in ARGS
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_argv, sys.argv = sys.argv, sys.argv[:1]  # gen_animals (imported by the rig's modules) reads its own arguments
import animal_ref  # noqa: E402
import animal_rig  # noqa: E402
import gen_animals  # noqa: E402
import humanoid_check  # noqa: E402
import humanoid_clips  # noqa: E402
import human_mesh as hm  # noqa: E402
import human_ref  # noqa: E402
import humanoid_pose  # noqa: E402
import humanoid_rig  # noqa: E402
from human_mesh import hexc  # noqa: E402
sys.argv = _argv
BONES = list(humanoid_rig.PARENT)

SHIFT = human_ref.SHIFT  # depths below are as read from the sheet's side view; the world's zero is this far behind


def W(y):
    return y + SHIFT


# ---- skeleton: humanoid_rig.PARENT names -> (head, tail), T-pose ------------------------------------------------
SHOULDER = Vector((0.232, W(0.03), 1.400))
ELBOW_A = Vector((0.365, W(0.04), 1.135))   # where the sheet has the elbow and the wrist
WRIST_A = Vector((0.472, W(-0.075), 0.945))
L_UPPER, L_LOWER = (ELBOW_A - SHOULDER).length, (WRIST_A - ELBOW_A).length
L_PALM, L_FINGERS = 0.105, 0.108
ELBOW = SHOULDER + Vector((L_UPPER, 0, 0))
WRIST = ELBOW + Vector((L_LOWER, 0, 0))
KNUCKLES = WRIST + Vector((L_PALM, 0, 0))
HIP, KNEE, ANKLE = Vector((0.105, W(-0.03), 0.90)), Vector((0.137, W(-0.017), 0.505)), Vector((0.163, W(0.025), 0.085))
TOE_OUT = 13.0  # degrees the feet point outward
PTS = {
    "root": ((0, 0.0, 0.92), (0, -0.005, 1.03)), "spine": ((0, -0.005, 1.03), (0, 0.012, 1.24)),
    "chest": ((0, 0.012, 1.24), (0, 0.045, 1.47)), "neck": ((0, 0.05, 1.485), (0, 0.03, 1.585)),
    "head": ((0, 0.03, 1.585), (0, 0.01, 1.74)), "ear_l": ((0.085, 0.02, 1.65), (0.105, 0.03, 1.67)),
    "arm_upper_l": (SHOULDER, ELBOW), "arm_lower_l": (ELBOW, WRIST), "hand_l": (WRIST, KNUCKLES),
    "fingers_l": (KNUCKLES, KNUCKLES + Vector((L_FINGERS, 0, 0))),
    "thumb_l": (WRIST + Vector((0.035, -0.045, -0.008)), WRIST + Vector((0.112, -0.100, -0.014))),
    "leg_upper_l": (HIP, KNEE), "leg_lower_l": (KNEE, ANKLE),
    "leg_foot_l": (ANKLE, Vector((0.198, W(-0.198), 0.015))),
}
for _n in list(PTS):
    if _n.endswith("_l"):
        _a, _b = Vector(PTS[_n][0]), Vector(PTS[_n][1])
        PTS[_n[:-2] + "_r"] = (Vector((-_a.x, _a.y, _a.z)), Vector((-_b.x, _b.y, _b.z)))
PTS = {n: (Vector(a), Vector(b)) for n, (a, b) in PTS.items()}


def _aim(way, base=None):
    """(pitch, yaw, roll) of a clip that turn a bone lying along +X (as its parent carries it) to point `way`."""
    way = (base.inverted() @ way if base else way).normalized()
    roll, yaw = math.degrees(math.asin(-way.z)), math.degrees(math.atan2(way.y, way.x))
    turn = Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(roll), 3, "Y")
    return (0.0, yaw, roll), (base @ turn if base else turn)


_UP, _R1 = _aim(ELBOW_A - SHOULDER)
_LO, _R2 = _aim(WRIST_A - ELBOW_A, _R1)
POSE = {"arm_upper": _UP, "arm_lower": _LO}  # the pose the figure is modelled in: the sheet's (the hands straight)
# The sheet's own pose for laying outlines over it: its hands hang straight down, backs turned to the front.
POSE_SHEET = dict(POSE, hand=(40.0, 18.0, 22.0), fingers=(0.0, 0.0, 12.0))

# ---- the sheet's measurements ------------------------------------------------------------------------------------
# Trunk, level cross-sections: (height, half width, front, back, squareness); front and back as the side view has them.
TORSO = [
    (0.815, 0.085, -0.120, 0.050, 2.2), (0.840, 0.160, -0.146, 0.080, 2.3), (0.870, 0.192, -0.157, 0.101, 2.4),
    (0.900, 0.187, -0.160, 0.107, 2.4), (0.940, 0.179, -0.165, 0.102, 2.4), (0.980, 0.172, -0.170, 0.091, 2.4),
    (1.020, 0.168, -0.172, 0.083, 2.4), (1.060, 0.166, -0.171, 0.084, 2.4), (1.100, 0.165, -0.173, 0.098, 2.5),
    (1.140, 0.167, -0.176, 0.112, 2.5), (1.180, 0.182, -0.177, 0.116, 2.5), (1.220, 0.200, -0.181, 0.126, 2.5),
    (1.260, 0.212, -0.181, 0.138, 2.5), (1.300, 0.218, -0.183, 0.151, 2.5), (1.340, 0.221, -0.172, 0.156, 2.4),
    (1.380, 0.222, -0.153, 0.154, 2.3), (1.420, 0.232, -0.129, 0.146, 2.2), (1.460, 0.258, -0.096, 0.134, 2.1),
    (1.490, 0.205, -0.078, 0.118, 2.0), (1.520, 0.150, -0.070, 0.098, 2.0), (1.550, 0.095, -0.060, 0.075, 2.0),
]
NECK = [(1.440, 0.100, -0.085, 0.125, 2.0), (1.490, 0.090, -0.078, 0.112, 2.0), (1.530, 0.078, -0.072, 0.088, 2.0),
        (1.570, 0.074, -0.062, 0.062, 2.0), (1.610, 0.070, -0.050, 0.050, 2.0), (1.650, 0.064, -0.040, 0.046, 2.0)]
HEAD = [
    (1.538, 0.036, -0.134, -0.080, 2.6), (1.552, 0.050, -0.141, -0.040, 2.6), (1.575, 0.063, -0.141, 0.000, 2.6),
    (1.600, 0.072, -0.141, 0.032, 2.5), (1.620, 0.076, -0.140, 0.046, 2.4), (1.640, 0.079, -0.139, 0.051, 2.3),
    (1.660, 0.081, -0.137, 0.054, 2.3), (1.680, 0.082, -0.138, 0.056, 2.3), (1.700, 0.082, -0.146, 0.057, 2.3),
    (1.720, 0.080, -0.144, 0.056, 2.3), (1.740, 0.075, -0.136, 0.051, 2.2), (1.758, 0.065, -0.120, 0.040, 2.1),
    (1.772, 0.052, -0.098, 0.022, 2.0), (1.781, 0.036, -0.072, 0.000, 2.0), (1.786, 0.018, -0.050, -0.018, 2.0),
]
# A leg, level cross-sections: (height, inner edge, outer edge, front, back, squareness).
LEG = [
    (0.900, 0.024, 0.176, -0.138, 0.094, 2.3), (0.840, 0.006, 0.199, -0.152, 0.093, 2.3),
    (0.800, 0.006, 0.206, -0.150, 0.080, 2.3), (0.760, 0.012, 0.209, -0.148, 0.076, 2.3), (0.720, 0.018, 0.209, -0.143, 0.074, 2.3),
    (0.680, 0.032, 0.210, -0.132, 0.065, 2.3), (0.640, 0.041, 0.2085, -0.123, 0.063, 2.3), (0.600, 0.050, 0.204, -0.113, 0.057, 2.3),
    (0.560, 0.056, 0.196, -0.102, 0.050, 2.4), (0.520, 0.067, 0.1965, -0.093, 0.053, 2.6), (0.500, 0.073, 0.199, -0.093, 0.060, 2.6),
    (0.480, 0.080, 0.202, -0.085, 0.072, 2.5), (0.460, 0.082, 0.210, -0.074, 0.085, 2.4), (0.440, 0.080, 0.2165, -0.063, 0.093, 2.3),
    (0.420, 0.077, 0.2205, -0.057, 0.101, 2.3), (0.400, 0.074, 0.226, -0.052, 0.109, 2.3), (0.380, 0.072, 0.228, -0.049, 0.113, 2.3),
    (0.360, 0.070, 0.226, -0.044, 0.113, 2.3), (0.340, 0.077, 0.223, -0.041, 0.109, 2.3), (0.300, 0.091, 0.218, -0.035, 0.099, 2.3),
    (0.260, 0.105, 0.213, -0.027, 0.091, 2.3), (0.220, 0.112, 0.2085, -0.025, 0.087, 2.3), (0.180, 0.118, 0.2065, -0.022, 0.083, 2.3),
    (0.140, 0.116, 0.2095, -0.028, 0.083, 2.3), (0.100, 0.118, 0.212, -0.040, 0.086, 2.3), (0.070, 0.120, 0.212, -0.040, 0.090, 2.3),
]
# A foot along its own length from the ankle (toes +): (along, half width, top, sole).
FOOT = [(-0.066, 0.032, 0.070, 0.004), (-0.040, 0.042, 0.100, 0.0), (0.010, 0.048, 0.128, 0.0), (0.070, 0.055, 0.106, 0.0),
        (0.130, 0.064, 0.074, 0.0), (0.185, 0.064, 0.048, 0.0), (0.222, 0.052, 0.036, 0.002)]
# An arm in the T-pose, along its bones from the joint: (along, up = outer side when lowered, down, front, back, squareness).
ARM_UPPER = [(-0.035, 0.066, 0.065, 0.085, 0.085, 2.0), (0.000, 0.074, 0.075, 0.105, 0.100, 2.2), (0.040, 0.075, 0.080, 0.108, 0.100, 2.2),
             (0.080, 0.069, 0.082, 0.098, 0.092, 2.2), (0.120, 0.063, 0.081, 0.084, 0.084, 2.2), (0.165, 0.063, 0.079, 0.078, 0.080, 2.2),
             (0.210, 0.062, 0.072, 0.076, 0.079, 2.2), (0.260, 0.074, 0.064, 0.070, 0.074, 2.2), (L_UPPER, 0.080, 0.064, 0.064, 0.070, 2.2)]
ARM_LOWER = [(0.000, 0.080, 0.064, 0.064, 0.070, 2.2), (0.030, 0.084, 0.070, 0.062, 0.064, 2.2), (0.070, 0.078, 0.068, 0.058, 0.058, 2.2),
             (0.110, 0.068, 0.056, 0.054, 0.053, 2.2), (0.150, 0.058, 0.047, 0.050, 0.049, 2.2), (0.190, 0.049, 0.041, 0.047, 0.046, 2.3),
             (L_LOWER, 0.038, 0.036, 0.045, 0.045, 2.5)]
PALM = [(0.000, 0.036, 0.034, 0.045, 0.045, 2.5), (0.030, 0.030, 0.027, 0.050, 0.048, 2.6), (0.070, 0.025, 0.024, 0.054, 0.050, 2.8),
        (L_PALM, 0.022, 0.021, 0.053, 0.050, 2.8)]
FINGERS = [(-0.038, 0.098), (-0.0125, 0.108), (0.0125, 0.100), (0.037, 0.080)]  # (toward the back from the hand's middle, length)


def skeleton():
    """The armature in its T-pose, and how every bone moves from there to the pose the figure is modelled in."""
    arm = humanoid_rig.rig("Player", PTS)
    humanoid_pose.pose(arm, POSE)
    moved = {pb.name: (pb.matrix @ pb.bone.matrix_local.inverted()).copy() for pb in arm.pose.bones}
    humanoid_pose.pose(arm, {})
    return arm, moved


# ---- the body as clay --------------------------------------------------------------------------------------------
def _level(rows, clay, caps=(0.0, 0.0), n=44):
    """Level cross-sections (height, half width, front, back, squareness) round the middle line."""
    clay.loft([(Vector((0, W((f + b) / 2), z)), hw, hw, (b - f) / 2, (b - f) / 2, p) for z, hw, f, b, p in rows], caps=caps, n=n)


def clay_body(moved):
    clay = hm.Clay()
    _level(TORSO, clay, caps=(0.012, 0.0))
    _level(NECK, clay)
    _level(HEAD, clay, caps=(0.0, 0.003))
    X, Yf, Z = Vector((1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1))
    # face
    clay.loft([(Vector((0, W(-0.136), 1.692)), 0.010, 0.010, 0.011, 0.012), (Vector((0, W(-0.141), 1.655)), 0.012, 0.012, 0.015, 0.012),
               (Vector((0, W(-0.146), 1.630)), 0.019, 0.019, 0.020, 0.014), (Vector((0, W(-0.140), 1.614)), 0.016, 0.016, 0.008, 0.012)], caps=(0.004, 0.004), n=16)
    clay.blob((0, W(-0.127), 1.688), (0.060, 0.021, 0.011))            # brow
    clay.blob((0, W(-0.134), 1.596), (0.027, 0.011, 0.009))            # mouth
    clay.blob((0, W(-0.127), 1.556), (0.033, 0.016, 0.018), power=2.6)  # chin
    clay.both = True
    clay.blob((0.0845, W(-0.006), 1.652), (0.0075, 0.017, 0.031), turn=(12, 0, 10))  # ears
    # trunk muscles
    clay.blob((0.100, W(-0.138), 1.345), (0.105, 0.030, 0.070), turn=(-20, 0, 0), power=3.0)  # chest: a plate leaning back with the ribs
    clay.blob((0.130, W(0.050), 1.492), (0.110, 0.062, 0.034), turn=(0, 24, 0))    # neck to shoulder
    clay.blob((0.115, W(0.100), 1.310), (0.090, 0.036, 0.115))                     # shoulder blade and back
    clay.blob((0.086, W(0.050), 0.880), (0.086, 0.052, 0.086))                     # buttocks
    # legs and feet
    clay.loft([(Vector(((xi + xo) / 2, W((f + b) / 2), z)), (xo - xi) / 2, (xo - xi) / 2, (b - f) / 2, (b - f) / 2, p) for z, xi, xo, f, b, p in LEG], n=36, caps=(0.03, 0.0))
    turn = Matrix.Rotation(math.radians(TOE_OUT), 3, "Z")
    side, ahead = turn @ X, turn @ Yf
    base = Vector((ANKLE.x, ANKLE.y, 0.0))
    clay.loft([(base + ahead * a + Z * ((top + sole) / 2), hw, hw, (top - sole) / 2, (top - sole) / 2, 2.3) for a, hw, top, sole in FOOT],
              u=side, v=Z, caps=(0.012, 0.014), n=28)
    clay.blob(base + side * 0.038 + Z * 0.092 + ahead * -0.004, (0.012, 0.015, 0.016))   # ankle bones
    clay.blob(base - side * 0.037 + Z * 0.100 + ahead * -0.002, (0.011, 0.015, 0.016))
    # arms: laid along the T-pose bones, carried to the modelled pose
    up, lo, hand = moved["arm_upper_l"], moved["arm_lower_l"], moved["hand_l"]
    along = lambda origin, rows: [(origin + Vector((s, (bk - fr) / 2, (o - i) / 2)), (o + i) / 2, (o + i) / 2, (fr + bk) / 2, (fr + bk) / 2, p) for s, o, i, fr, bk, p in rows]
    clay.loft(along(SHOULDER, ARM_UPPER), u=Z, v=Yf, caps=(0.05, 0.0), n=32, matrix=up)
    clay.blob(SHOULDER + Vector((0.030, 0.0, 0.006)), (0.088, 0.104, 0.074), matrix=up)   # shoulder muscle
    clay.blob(SHOULDER + Vector((0.150, -0.030, 0.0)), (0.085, 0.046, 0.058), matrix=up)  # biceps
    clay.blob(SHOULDER + Vector((0.140, 0.036, -0.004)), (0.090, 0.046, 0.060), matrix=up)  # triceps
    clay.blob(ELBOW + Vector((0.0, 0.012, 0.0)), (0.060, 0.062, 0.062), matrix=up)        # elbow
    clay.loft(along(ELBOW, ARM_LOWER), u=Z, v=Yf, n=32, matrix=lo)
    clay.loft(along(WRIST, PALM), u=Z, v=Yf, caps=(0.0, 0.006), n=28, matrix=hand)
    for back, length in FINGERS:
        a = KNUCKLES + Vector((-0.012, back, -0.002))
        clay.limb(a, a + Vector((length + 0.012 - 0.0130, 0, -0.003)), 0.0160, 0.0130, matrix=hand)
    clay.loft([(KNUCKLES + Vector((-0.010, 0.0, -0.002)), 0.0140, 0.0140, 0.049, 0.049, 3.0),   # the fingers lie together
               (KNUCKLES + Vector((0.080, 0.002, -0.004)), 0.0115, 0.0115, 0.044, 0.040, 3.0)], u=Z, v=Yf, caps=(0.0, 0.004), n=24, matrix=hand)
    t0, t1 = PTS["thumb_l"]
    clay.limb(t0 - Vector((0.012, -0.010, 0)), t0.lerp(t1, 0.55), 0.0185, 0.0150, matrix=hand)
    clay.limb(t0.lerp(t1, 0.5), t1 - (t1 - t0).normalized() * 0.012, 0.0150, 0.0120, matrix=hand)
    clay.blob(WRIST + Vector((0.042, -0.036, -0.008)), (0.036, 0.022, 0.018), matrix=hand)  # ball of the thumb
    clay.both = False
    # the face keeps its features, the hands half of theirs; the trunk's seams melt
    def keep(co):
        face = np.clip((co[:, 2] - 1.53) / 0.03, 0, 1) * np.clip((0.16 - np.abs(co[:, 0])) / 0.03, 0, 1)
        hand = np.clip((np.abs(co[:, 0]) - 0.40) / 0.04, 0, 1) * np.clip((1.02 - co[:, 2]) / 0.04, 0, 1)
        return np.maximum(0.75 * face, 0.7 * hand)
    return clay.fuse("Clay", voxel=0.005, smooth=12, keep=keep)


# ---- where the game's pieces end: fields over the skin in the modelled pose (not negative = inside) -----------------
PAL = {k: hexc(v) for k, v in {
    "skin": "d5a17f", "skin_dark": "a9735a", "skin_light": "e6ba96", "lip": "8e5644", "eye": "231915", "white": "ddd5c9", "brow": "3a2a20",
    "hair": "665143", "hair_dark": "46342a", "hair_light": "7d6655",
    "shirt": "7d6b5d", "shirt_dark": "55483f", "shirt_light": "8d7b6b", "trousers": "574a40", "trousers_dark": "3e342d", "trousers_light": "66584c",
}.items()}
_FORE = (WRIST_A - ELBOW_A).normalized()
_HAND_C = WRIST_A + _FORE * 0.10
JAW = (1.5375, 0.375)  # above this plane the head is one rigid piece: height at y = 0, rise per metre toward the back
_DEG = np.arange(0.0, 180.5, 0.5)
_COLLAR = hm.curve([(0, 1.480), (40, 1.502), (90, 1.546), (140, 1.540), (180, 1.526)])  # degrees round the neck from the front -> height
_COLLAR = np.array([_COLLAR(a) for a in _DEG])
_HAIRLINE = hm.curve([(0, 1.733), (10, 1.7415), (46, 1.742), (64, 1.700), (76, 1.657), (90, 1.657), (95, 1.688), (116, 1.690),
                      (124, 1.650), (136, 1.615), (180, 1.608)])  # degrees round the head from the front -> height
_HAIRLINE = np.array([_HAIRLINE(a) for a in _DEG])


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def f_head(co, grow=0.0):
    """Head and neck down to the collar (which lies lower in front), `grow` metres further down."""
    az = np.degrees(np.arctan2(np.abs(co[:, 0]), -(co[:, 1] - 0.045)))
    return co[:, 2] - np.interp(az, _DEG, _COLLAR) + grow


def f_hand(co, back=0.0):
    """The hands from `back` metres before the wrist."""
    p = co * np.array([1.0, 1.0, 1.0])
    p[:, 0] = np.abs(p[:, 0])
    s = (p - np.array(ELBOW_A)) @ np.array(_FORE)
    return np.minimum(s - (L_LOWER - back), 0.26 - np.linalg.norm(p - np.array(_HAND_C), axis=1))


def _round(co):
    """Degrees round the head's upright axis: 0 the front, 90 a side, 180 the back."""
    return np.degrees(np.arctan2(np.abs(co[:, 0]), -(co[:, 1] + 0.010)))


def f_hair(co):
    return co[:, 2] - np.interp(_round(co), _DEG, _HAIRLINE)


def hair_shape(co, normal):
    """Where the hair's surface lies over the scalp's points: a finger off the skull, and on the crown out to a
    boxy cap (flat on top, standing out over the brow), as the sheet has it."""
    lifted = co + normal * 0.007
    middle, half = np.array([0.0, W(-0.038), 1.70]), np.array([0.088, 0.106, 0.102])
    d = lifted - middle
    r = (np.abs(d / half) ** 3.5).sum(axis=1) ** (1.0 / 3.5)  # below 1: inside the cap
    cap = middle + d / np.maximum(r, 1e-6)[:, None]
    share = smooth((co[:, 2] - 1.66) / 0.05) * (r < 1.0)  # at the nape and the temples the hair hugs the skull
    return lifted + (cap - lifted) * share[:, None]


def bone_heat(skin, moved):
    """Skin weights over the dense skin: Blender's automatic ones for the bones as they stand in the modelled pose.
    The ears go with the head, and the head is one rigid piece above the jaw."""
    pts = {n: (moved[n] @ a, moved[n] @ b) for n, (a, b) in PTS.items()}
    tmp = humanoid_rig.rig("Heat", pts)
    bpy.ops.object.select_all(action="DESELECT")
    skin.select_set(True)
    tmp.select_set(True)
    bpy.context.view_layer.objects.active = tmp
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    w = hm.get_weights(skin, BONES)
    skin.parent = None
    for m in list(skin.modifiers):
        skin.modifiers.remove(m)
    for g in list(skin.vertex_groups):
        skin.vertex_groups.remove(g)
    bpy.data.objects.remove(tmp)
    lost = int((w.sum(axis=1) < 1e-6).sum())
    if lost:
        raise RuntimeError("automatic weights left %d of %d points without a bone" % (lost, len(w)))
    co, tri = hm.arrays(skin)
    j = BONES.index
    for side in "lr":
        w[:, j("head")] += w[:, j("ear_" + side)]
        w[:, j("ear_" + side)] = 0.0
    t = smooth((co[:, 2] - (JAW[0] + JAW[1] * co[:, 1])) / 0.03)
    w *= (1.0 - t)[:, None]
    w[:, j("head")] += t
    return hm.Field(co, tri, w / w.sum(axis=1, keepdims=True))


def rigid(o, bone, other=None, share=0.0):
    """The whole piece hangs on one bone (or on a fixed blend of two)."""
    w = np.zeros((len(o.data.vertices), len(BONES)))
    w[:, BONES.index(bone)] = 1.0 - share
    if other:
        w[:, BONES.index(other)] = share
    hm.set_weights(o, BONES, w)


def tone(base, dark, light, nz):
    """A face's colour by how much it looks up or down: the model carries a little of its own shading."""
    return base.lerp(dark, min(1.0, -nz * 1.1)) if nz < 0 else base.lerp(light, min(1.0, nz * 0.6))


def _strip(bm, tree, layer, xs, mid, half, kinds, lift=0.003, rows=3):
    """A band of small faces laid on the face where rays from the front meet it: across xs, round the height
    mid(x), half(x) tall; kinds[i] = the look of the i-th column of faces."""
    def put(x, z):
        hit = tree.ray_cast(Vector((x, -0.5, z)), Vector((0, 1, 0)))
        return bm.verts.new(hit[0] + hit[1] * lift) if hit[0] is not None else None
    grid = [[put(x, mid(x) + half(x) * (2.0 * r / rows - 1.0)) for x in xs] for r in range(rows + 1)]
    for r in range(rows):
        for i in range(len(xs) - 1):
            q = [grid[r][i], grid[r][i + 1], grid[r + 1][i + 1], grid[r + 1][i]]
            if None in q:
                continue
            f = bm.faces.new(q)
            f.normal_update()
            if f.normal.y > 0:
                f.normal_flip()
            f[layer] = kinds[i]


def face_marks(head, mat):
    """Brows, eyes and the line of the mouth, measured on the sheet: small faces of their own lying on the skin."""
    tree = hm.surface([head])
    bm = bmesh.new()
    layer = bm.faces.layers.int.new("look")
    looks = ["brow", "eye", "white", "lip"]
    span = lambda a, b, n: [a + (b - a) * k / n for k in range(n + 1)]
    for s in (1.0, -1.0):
        brow = hm.curve([(0.010, 1.680), (0.048, 1.691), (0.062, 1.683)])
        thick = hm.curve([(0.010, 0.0080), (0.048, 0.0070), (0.062, 0.0035)])
        _strip(bm, tree, layer, [s * x for x in span(0.010, 0.062, 6)], lambda x: brow(abs(x)), lambda x: thick(abs(x)), [0] * 6)
        xs = [0.018, 0.0225, 0.0275, 0.0385, 0.0435, 0.048]  # eye: white, iris, white
        _strip(bm, tree, layer, [s * x for x in xs], lambda x: 1.668, lambda x: 0.0012 + 0.0048 * (1.0 - ((abs(x) - 0.033) / 0.015) ** 2), [2, 2, 1, 2, 2], rows=1)
    _strip(bm, tree, layer, span(-0.032, 0.032, 8), lambda x: 1.598 - 0.004 * (x / 0.032) ** 2, lambda x: 0.0030 - 0.0018 * (x / 0.032) ** 2, [3] * 8, rows=1)
    me = bpy.data.meshes.new("Face")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("Face", me)
    bpy.context.collection.objects.link(o)
    me.materials.append(mat)
    look = me.attributes["look"].data
    hm.colour(o, lambda p: PAL[looks[look[p.index].value]])
    rigid(o, "head")
    return o


def figure(skin, moved, mat):
    """The game's pieces of the bare figure, in the modelled pose, with their skin weights:
    {"Body": head, hands and feet, "Undercloth": shirt and trousers, "Hair"}."""
    heat = bone_heat(skin, moved)
    co, tri = heat.co, heat.tri
    x, z = co[:, 0], co[:, 2]

    def cut(name, exact, wide, tris, symmetric=False):
        """A piece of the skin: cut out with room to spare, collapsed, then cut along its true edge (a collapse
        frays open edges)."""
        o = hm.decimate(hm.mesh(name, *hm.clip(co, tri, wide(co)), mat), tris, symmetric)
        c, t = hm.arrays(o)
        bpy.data.objects.remove(o)
        o = hm.mesh(name, *hm.clip(c, t, exact(c)), mat)
        hm.weld(o, 0.003)
        return o

    def weigh(o):
        hm.set_weights(o, BONES, heat.at(hm.points(o)))

    def centres(o):
        c = np.empty(len(o.data.polygons) * 3)
        o.data.polygons.foreach_get("center", c)
        return c.reshape(-1, 3)

    X, Z = (lambda p: p[:, 0]), (lambda p: p[:, 2])
    # body: head and neck, hands, feet; each reaches a little under the cloth
    head = cut("Head", lambda p: f_head(p, 0.022), lambda p: f_head(p, 0.05), 560, True)
    hand = cut("Hand_l", lambda p: np.minimum(f_hand(p, 0.035), X(p)), lambda p: np.minimum(f_hand(p, 0.06), X(p)), 170)
    foot = cut("Foot_l", lambda p: np.minimum(0.135 - Z(p), X(p)), lambda p: np.minimum(0.16 - Z(p), X(p)), 100)
    bare = [head, hand, hm.mirrored(hand, "Hand_r"), foot, hm.mirrored(foot, "Foot_r")]
    for o in bare:
        weigh(o)
        scalp = f_hair(centres(o)) > 0.012 if o is head else np.zeros(len(o.data.polygons), dtype=bool)
        hm.colour(o, lambda p, s=scalp: PAL["hair_dark"] if s[p.index] else tone(PAL["skin"], PAL["skin_dark"], PAL["skin_light"], p.normal.z))
    bare.insert(1, face_marks(head, mat))
    body = hm.join(bare, "Body")
    # undercloth: a long shirt and trousers, a few millimetres over the skin, with thickness where they end
    shirt = cut("Shirt", lambda p: np.minimum.reduce([-f_head(p), -f_hand(p, 0.008), np.maximum(Z(p) - 0.985, np.abs(X(p)) - 0.30)]),
                lambda p: np.minimum.reduce([-f_head(p, -0.03), -f_hand(p, -0.022), np.maximum(Z(p) - 0.955, np.abs(X(p)) - 0.30)]), 820, True)
    trousers = cut("Trousers", lambda p: np.minimum.reduce([Z(p) - 0.105, 1.02 - Z(p), 0.30 - np.abs(X(p))]),
                   lambda p: np.minimum.reduce([Z(p) - 0.075, 1.05 - Z(p), 0.30 - np.abs(X(p))]), 500, True)
    for o, by, look in ((shirt, 0.006, "shirt"), (trousers, 0.004, "trousers")):
        weigh(o)
        hm.swell(o, by, heat)
        hm.rim(o, heat)
        edge = o.data.attributes["rim"].data
        hm.colour(o, lambda p, e=edge, k=look: PAL[k + "_dark"] if e[p.index].value else tone(PAL[k], PAL[k + "_dark"], PAL[k + "_light"], p.normal.z))
    cloth = hm.join([shirt, trousers], "Undercloth")
    # hair: the scalp lifted off the skull, thicker on top and over the brow
    hair = hm.mesh("Hair", *hm.clip(co, tri, np.minimum(f_hair(co) + 0.02, z - 1.57)), mat)
    scalp = hm.points(hair)
    hm.set_points(hair, hair_shape(scalp, heat.nearest(scalp)[1]))
    hm.decimate(hair, 180, True)
    c, t = hm.arrays(hair)
    bpy.data.objects.remove(hair)
    hair = hm.mesh("Hair", *hm.clip(c, t, np.minimum(f_hair(c), c[:, 2] - 1.59)), mat)
    hm.weld(hair, 0.003)
    rigid(hair, "head")
    hm.rim(hair, heat, 0.002)
    edge = hair.data.attributes["rim"].data
    hm.colour(hair, lambda p: PAL["hair_dark"] if edge[p.index].value else tone(PAL["hair"], PAL["hair_dark"], PAL["hair_light"], p.normal.z))
    return {"Body": body, "Undercloth": cloth, "Hair": hair}


def hang(arm, moved, pieces):
    """Takes the pieces from the modelled pose to the armature's rest pose and hangs them on it (the body first:
    animal_rig finds the ground under the armature's first mesh)."""
    mats = np.array([np.array(moved[n]) for n in BONES])
    for name in sorted(pieces, key=lambda n: (n != "Body", n)):
        o = pieces[name]
        was = hm.points(o)
        hm.to_rest(o, BONES, mats)
        o.parent = arm
        o.modifiers.new("Armature", "ARMATURE").object = arm
        humanoid_pose.pose(arm, POSE)
        now = hm.world_tris([o])
        humanoid_pose.pose(arm, {})
        me = o.data
        me.calc_loop_triangles()
        idx = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
        me.loop_triangles.foreach_get("vertices", idx)
        off = float(np.abs(now.reshape(-1, 3) - was[idx]).max())
        if off > 2e-4:
            print("WARNING %s: posed back, it is %.1f mm from where it was modelled" % (name, off * 1000))


def material(name="Human"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes["Principled BSDF"]
    attr = nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    mat.node_tree.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.9
    if name == "Clay":
        mat.node_tree.links.remove(bsdf.inputs["Base Color"].links[0])
        bsdf.inputs["Base Color"].default_value = (0.55, 0.5, 0.46, 1)
    return mat


def render(objects, path, shots, size=(640, 900), each=None):
    """A row of pictures of the objects. shots: [(camera place, looks at, width of the view in metres)];
    each(k) is called before the k-th picture is taken."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.device, scene.cycles.use_denoising = 24, "CPU", False
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.19, 0.20, 0.21, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 1.6
    scene.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    scene.collection.objects.link(sun)
    sun.data.energy, sun.data.angle = 3.2, math.radians(8)
    sun.rotation_euler = (math.radians(48), 0, math.radians(-32))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    shown = set(objects)
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o not in shown
    tiles = []
    for k, (place, at, wide) in enumerate(shots):
        if each:
            each(k)
        cam.location = place
        cam.rotation_euler = (Vector(at) - Vector(place)).to_track_quat("-Z", "Y").to_euler()
        cam.data.ortho_scale = wide * max(1.0, size[1] / size[0])
        scene.render.filepath = "%s_%d.png" % (path, k)
        bpy.ops.render.render(write_still=True)
        tiles.append(animal_ref.load_image(scene.render.filepath))
        os.remove(scene.render.filepath)
    animal_ref.save_image(path, np.concatenate(tiles, axis=1))
    for x in (sun, cam):
        bpy.data.objects.remove(x)


FIGURE = [((0, -6, 0.92), (0, 0, 0.92), 1.3), ((6, 0, 0.92), (0, 0, 0.92), 1.3), ((0, 6, 0.92), (0, 0, 0.92), 1.3),
          ((0, -6 * math.cos(math.radians(55)), 0.9 + 6 * math.sin(math.radians(55))), (0, 0, 0.9), 1.3)]
DETAIL = [((0, -6, 1.48), (0, 0, 1.48), 0.56), ((-3, -5, 1.9), (0.1, 0, 1.42), 0.6), ((0, -6, 0.98), (0.3, 0, 0.98), 0.56), ((3, -5, 0.5), (0.15, 0, 0.08), 0.5),
          ((0, 6, 1.1), (0, 0, 1.1), 0.9)]
CLOSE = [((0, -6, 1.66), (0, 0, 1.66), 0.40), ((6, 0, 1.66), (0, 0, 1.66), 0.40), ((4, -4.5, 2.4), (0, 0, 1.64), 0.40), ((0, 6, 1.66), (0, 0, 1.66), 0.40)]


def compare(objects, sheet_name, path):
    """Lays the objects (as they stand) over a reference sheet: prints the overlaps and where the outlines differ."""
    sheet = human_ref.Sheet(sheet_name)
    scores, picture, masks = sheet.compare(hm.world_tris(objects))
    print("OVERLAP %s: %s" % (sheet_name, "  ".join("%s %.3f" % kv for kv in scores.items())))
    for view in ("front", "side"):
        print("ROWS %s (height: sheet | model | model's edges out + / in - mm)" % view)
        for line in sheet.table(masks, view):
            print("  " + line)
    if path:
        animal_ref.save_image(path, picture)
    return scores


SPEEDS = {"run": 5.0, "walk": 1.9}  # CharacterModel.CLIP_SPEED: how fast the game moves the figure while these play
OLD_REACH, OLD_SHOULDER = 0.453, (0.161, 0.021, 1.406)  # the figure the clips were written for: shoulder to wrist, the left shoulder


def hero_clips():
    """The player's clips (humanoid_clips.PLAYER) as this broader figure plays them. Where a hand is led against
    the chest, its point keeps its direction from the hand's own shoulder and lies as much further as the arm is
    longer, so the arm folds as it was meant to. A tool held in both hands stays where it was across the body
    (the shoulders are further apart than the arms are longer: the far hand would not reach)."""
    import copy
    clips = copy.deepcopy(humanoid_clips.CLIPS["player"])
    k = (L_UPPER + L_LOWER) / OLD_REACH
    for name, clip in clips.items():
        keys = clip["keys"]
        if not clip.get("carried"):
            continue
        for key, side in (("hand_l@reach", 1.0), ("hand_r@reach", -1.0)):
            if key not in keys:
                continue
            if clip.get("hands"):
                out = lambda p: (p[0], SHOULDER.y + (p[1] - OLD_SHOULDER[1]) * 1.1, SHOULDER.z + (p[2] - OLD_SHOULDER[2]) * k)
            else:
                far = 1.08 if "ride" in name else k  # reins are held close
                out = lambda p, s=side, far=far: (s * SHOULDER.x + (p[0] - s * OLD_SHOULDER[0]) * far, SHOULDER.y + (p[1] - OLD_SHOULDER[1]) * far,
                                                  SHOULDER.z + (p[2] - OLD_SHOULDER[2]) * far)
            keys[key] = [(t, out(p)) for t, p in keys[key]]
    clips["run"]["keys"]["root@loc"] = [(t, (x, y, z - 0.015)) for t, (x, y, z) in clips["run"]["keys"]["root@loc"]]  # longer legs: less of a leap
    return clips


def settle(arm, action, objects):
    """A figure that falls does not hang in the air: on every frame it comes down until it touches the ground."""
    scene = bpy.context.scene
    rest = arm.data.bones["root"].matrix_local.to_3x3()
    curves = [action.fcurves.find('pose.bones["root"].location', index=i) for i in range(3)]
    animal_rig.reset(arm)
    arm.animation_data.action = action
    for f in range(int(action.frame_range[1]) + 1):
        scene.frame_set(f)
        low = float(hm.world_tris(objects)[:, :, 2].min())
        if low > 0.002:
            for fc, x in zip(curves, rest.inverted() @ Vector((0, 0, -low))):
                fc.keyframe_points[f].co[1] += x
    for fc in curves:
        fc.update()
    arm.animation_data.action = None
    animal_rig.reset(arm)
    scene.frame_set(0)


def show_clips(objects, arm, actions, path, picks, size=(520, 640)):
    """One picture per (clip, share of its length): the figure as the clip leaves it."""
    scene = bpy.context.scene

    def each(k):
        name, share = picks[k]
        animal_rig.reset(arm)
        arm.animation_data.action = actions[name]
        scene.frame_set(int(round(share * actions[name].frame_range[1])))
    render(objects, path, [((3.2, -4.6, 2.3), (0, 0.1, 0.92), 2.0)] * len(picks), size, each)
    arm.animation_data.action = None
    animal_rig.reset(arm)
    scene.frame_set(0)


PICKS = [("idle", 0.0), ("walk", 0.0), ("walk", 0.25), ("run", 0.0), ("run", 0.3), ("attack", 0.36), ("attack", 0.6), ("woodcut", 0.35), ("woodcut", 0.6),
         ("mine", 0.38), ("gather", 0.5), ("bow", 0.5), ("spell", 0.5), ("ride", 0.0), ("hit", 0.28), ("death", 1.0)]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material()
    arm, moved = skeleton()
    clay = clay_body(moved)
    print("clay: %d faces" % len(clay.data.polygons))
    if STAGE == "clay":
        clay.data.materials.append(material("Clay"))
        light = clay.copy()
        light.data = clay.data.copy()
        bpy.context.collection.objects.link(light)
        hm.decimate(light, 12000)
        if COMPARE:
            compare([light], "body", COMPARE)
        if RENDER:
            for p in clay.data.polygons:
                p.use_smooth = True
            render([clay], RENDER, FIGURE)
            render([clay], RENDER.replace(".png", "_head.png"), CLOSE, size=(640, 640))
        return
    hm.decimate(clay, 40000, symmetric=True)
    pieces = figure(clay, moved, mat)
    bpy.data.objects.remove(clay)
    hang(arm, moved, pieces)
    for n, o in pieces.items():
        print("%-12s tris %5d  size %.2f x %.2f x %.2f" % (n, hm.tri_count(o), *o.dimensions))
    print("TRIS %d" % sum(hm.tri_count(o) for o in pieces.values()))
    for n, o in pieces.items():
        o.name = o.data.name = n
    everything = list(pieces.values())
    bare = [pieces[n] for n in ("Body", "Undercloth", "Hair")]
    chosen, anim = everything, {}
    if GAME:
        clips = hero_clips()
        whole = humanoid_rig.joined(everything, "A_whole")  # the armature's first mesh: animal_rig keeps it out of the ground
        actions = animal_rig.animate(arm, clips, SPEEDS)
        for name, clip in clips.items():
            if clip.get("lies"):
                settle(arm, actions[name], [whole])
        print("clips: %s" % ", ".join(actions))
        if CHECK:
            numbers = humanoid_check.measure(arm, [whole], actions, clips)
            wrong = humanoid_check.verdict(numbers, clips)
            print("clips: %d of %d pass" % (sum(1 for w in wrong.values() if not w), len(wrong)))
            for line in humanoid_check.report(numbers, wrong):
                print("  CHECK " + line)
        bpy.data.objects.remove(whole)
        if RENDER:
            show_clips(bare, arm, actions, RENDER.replace(".png", "_clips.png"), PICKS)
        chosen = everything + [arm]
        anim = dict(export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_animations=True, export_optimize_animation_size=True)
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for x in chosen:
        x.select_set(True)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_colors=True, export_texcoords=False,
                              export_normals=True, export_apply=not GAME, export_yup=True, **anim)
    humanoid_pose.pose(arm, POSE)
    if COMPARE:
        compare(bare, "body", COMPARE)
    if RENDER:
        render(bare, RENDER, FIGURE)
        render(bare, RENDER.replace(".png", "_head.png"), CLOSE, size=(640, 640))
        render(bare, RENDER.replace(".png", "_detail.png"), DETAIL, size=(640, 640))


if __name__ == "__main__":
    main()
