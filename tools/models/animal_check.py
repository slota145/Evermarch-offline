#!/usr/bin/env python3
"""Checks an animal's animation clips against how a real animal moves (D-315).

    python3 tools/models/animal_check.py hare [out dir]        (needs blender on the PATH)

Blender bakes the clips (gen_animals.py --check) and writes every frame in numbers; this script judges them
and draws one picture per moving clip (<out>/<name>_<clip>_check.png):
  - the travel strip: the clip crossing the ground at the animal's speed in the game, at true distances,
  - the gait diagram: when each foot is on the ground,
  - curves: height of the feet, how straight and how far back / forward the legs are, body and head height.
The report says OK / UWAGA / BLAD per check with the frame to look at; the targets per animal are in
animal_clips.EXPECT, the animal's speeds come from game/data. Polish the clip in animal_clips.py, run again.
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_clips  # noqa: E402

CONTACT = 0.02      # a foot this close to the ground (m) stands on it
STRETCH = (1.6, 2.1)  # an edge this many times its rest length: warning / error (the skin tears)
TURN = 1500.0       # degrees a second: faster than any limb of an animal this size
BUMP = (0.035, 0.07)  # the body's height may bend this much between frames (m): warning / error
TEMPO = 900.0      # ...or this many degrees per cycle-second in a quick gait (0.4 s bound: 2250 deg/s)
JOLT = 420.0        # change of turning speed between two frames (deg/s): a visible jerk
LEG_NAMES = {"front_l": "przednia L", "front_r": "przednia P", "hind_l": "tylna L", "hind_r": "tylna P"}
COLORS = {"front_l": (230, 140, 40), "front_r": (240, 200, 90), "hind_l": (60, 120, 220), "hind_r": (120, 190, 240)}


def intervals(flags, loop):
    """Runs of True in flags as (first, last) frame pairs; a run over the loop's seam counts once."""
    runs, start = [], None
    for i, on in enumerate(flags):
        if on and start is None:
            start = i
        if not on and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(flags) - 1))
    if loop and len(runs) > 1 and runs[0][0] == 0 and runs[-1][1] == len(flags) - 1:
        runs = [(runs[-1][0], runs[0][1])] + runs[1:-1]
    return runs


def judge(name, clip_name, clip, rest, body, expect):
    """Lines of the report: (level, text). level: 0 OK, 1 warning, 2 error, -1 a plain fact."""
    out = []
    n, fps, loop = len(clip["root_z"]), clip["fps"], clip["loop"]
    legs = clip["legs"]
    worst = max(range(n), key=lambda i: clip["stretch"][i])
    s = clip["stretch"][worst]
    out.append((2 if s > STRETCH[1] else 1 if s > STRETCH[0] else 0,
                "skóra: najdłuższa krawędź x%.2f (klatka %d, %s)" % (s, worst, clip["stretch_at"][worst])))
    for joint in ("knee", "hock"):
        bad = []
        for leg, d in legs.items():
            base = rest["legs"][leg][joint][0]
            stand = rest["legs"][leg][joint][1]  # some legs stand a little past straight (a wolf's wrist): that much is fine
            limit = min(165.0, abs(stand) - 8.0) if stand * base < 0 else 165.0
            for i, a in enumerate(d[joint]):
                wrist = (joint == "hock" and (leg.startswith("front") or name in animal_clips.HOOFED)) or name in animal_clips.SOLE_WALKERS  # a paw stands bent forward and folds back: both ways
                if a * base < 0 and abs(a) < limit and not wrist:
                    bad.append("%s kl. %d (%.0f°)" % (LEG_NAMES[leg], i, abs(a)))
                elif abs(a) < 22:
                    bad.append("%s kl. %d złożony do %.0f°" % (LEG_NAMES[leg], i, abs(a)))
        label = "kolano / łokieć" if joint == "knee" else "staw skokowy / nadgarstek"
        out.append((2, "%s zgina się w złą stronę: %s" % (label, ", ".join(bad[:4]))) if bad else (0, "%s: zgięcia w naturalną stronę" % label))
    fast = sorted(clip["turn"].items(), key=lambda x: -x[1])[0]
    quick = max(TURN, TEMPO / (n / fps))  # a short cycle swings its limbs faster
    out.append((1 if fast[1] > expect.get("turn", quick) else 0, "najszybszy obrót: %s %.0f°/s" % fast))
    jolt = sorted(clip["jolt"].items(), key=lambda x: -x[1])[0]
    out.append((1 if jolt[1] > expect.get("jolt", max(JOLT, 0.8 * quick)) else 0, "największe szarpnięcie: %s %.0f°/s między klatkami" % jolt))
    z = clip["root_z"]  # the body's height: a kink in it is a jerk of the whole model
    kinks = [(abs(z[(i + 1) % n] - 2 * z[i] + z[i - 1]), i) for i in (range(n) if loop else range(1, n - 1))]
    kink, at = max(kinks) if kinks else (0.0, 0)
    out.append((2 if kink > BUMP[1] else 1 if kink > BUMP[0] else 0, "ciało: największy podskok między klatkami %.1f cm (klatka %d)" % (100 * kink, at)))
    speed = clip.get("speed")
    contact = {leg: [z < CONTACT for z in d["low"]] for leg, d in legs.items()}
    if not speed:
        if loop:  # standing: the feet stay where they are
            move = max(max(d["toe_y"]) - min(d["toe_y"]) + max(d["toe_z"]) - min(d["toe_z"]) for d in legs.values())
            out.append((1 if move > 0.02 else 0, "stopy w miejscu: największe przesunięcie %.1f cm" % (100 * move)))
        return out
    seconds = n / fps
    stride = speed * seconds / body
    lo, hi = expect.get("stride", (0.0, 99.0))
    out.append((0 if lo <= stride <= hi else 1, "krok: %.2f m w %.2f s przy %.1f m/s = %.1f długości ciała (cel %.1f–%.1f)" % (
        speed * seconds, seconds, speed, stride, lo, hi)))
    air = sum(1 for i in range(n) if not any(contact[leg][i] for leg in legs)) / n
    lo, hi = expect.get("flight", (0.0, 1.0))
    out.append((0 if lo <= air <= hi else 1, "faza lotu: %.0f%% cyklu (cel %.0f–%.0f%%)" % (100 * air, 100 * lo, 100 * hi)))
    for leg, d in legs.items():
        runs = intervals(contact[leg], loop)
        if not runs:
            out.append((2, "%s: nigdy nie dotyka ziemi" % LEG_NAMES[leg]))
            continue
        if len(runs) > 1:
            out.append((1, "%s: dotyka ziemi %d razy w cyklu (klatki %s)" % (LEG_NAMES[leg], len(runs), ", ".join("%d–%d" % r for r in runs))))
        back = []  # how fast the standing foot moves back under the body: the ground does `speed`
        pairs = []
        for a, b in runs:
            frames = [(a + k) % n for k in range((b - a) % n + 1)]
            for i, j in zip(frames, frames[1:]):  # between frames that both stand
                back.append((d["toe_y"][j] - d["toe_y"][i]) * fps)
                pairs.append((i, j))
        drag = [x for x, v in zip(pairs, back) if v < 0 and d["low"][x[0]] < 0.006 and d["low"][x[1]] < 0.006]
        back = [v for v in back if v >= 0]
        if drag:  # on the ground yet moving FORWARD: the foot is dragged through the grass
            out.append((1, "%s: sunie po ziemi w przód (klatki %s)" % (LEG_NAMES[leg], ", ".join("%d→%d" % x for x in drag))))
        if not back:
            out.append((-1, "%s: na ziemi kl. %s (jedna klatka, poślizgu nie da się zmierzyć)" % (LEG_NAMES[leg], ", ".join("%d–%d" % r for r in runs))))
            continue
        mean = sum(back) / len(back)
        slip = abs(mean - speed) / speed
        out.append((1 if slip > 0.45 else 0, "%s: na ziemi kl. %s, stopa cofa się %.1f m/s, ziemia %.1f m/s (poślizg %.0f%%)" % (
            LEG_NAMES[leg], ", ".join("%d–%d" % r for r in runs), mean, speed, 100 * slip)))
    for pair, key, sign, text in (("hind", "hind_lean", 1, "tylne nogi w tył"), ("front", "front_lean", -1, "przednie nogi w przód")):
        want = expect.get(key)
        d = legs[pair + "_l"]
        i = max(range(n), key=lambda k: sign * d["lean"][k])
        got = sign * d["lean"][i]
        out.append((-1 if want is None else 0 if got >= want else 1, "%s: najdalej %.0f° od pionu (klatka %d, noga wyprostowana w %.0f%%)%s" % (
            text, got, i, 100 * d["reach"][i], "" if want is None else ", cel %d°" % want)))
    want = expect.get("hind_reach")
    if want:
        d = legs["hind_l"]
        i = max(range(n), key=lambda k: d["reach"][k])
        out.append((0 if d["reach"][i] >= want else 1, "wyprost tylnych nóg: %.0f%% długości (klatka %d), cel %.0f%%" % (100 * d["reach"][i], i, 100 * want)))
    lag = [abs(intervals(contact[p + "_l"], loop)[0][0] - intervals(contact[p + "_r"], loop)[0][0]) if intervals(contact[p + "_l"], loop) and intervals(contact[p + "_r"], loop) else 0 for p in ("front", "hind")]
    out.append((-1, "lewa i prawa noga lądują w odstępie: przednie %d kl., tylne %d kl." % tuple(lag)))
    head, shoulder = max(clip["head_z"]) - min(clip["head_z"]), max(clip["shoulder_z"]) - min(clip["shoulder_z"])
    # the neck steadies the head: it must not swing more than the shoulders that carry it
    out.append((1 if head > 1.15 * shoulder + 0.01 else 0, "głowa chodzi w pionie %.1f cm, łopatki %.1f cm; pochylenie głowy %.0f°…%.0f°" % (
        100 * head, 100 * shoulder, min(clip["head_pitch"]), max(clip["head_pitch"]))))
    return out


def font(size):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def plot(draw, box, series, title, unit, marks=()):
    """series: [(label, colour, values)] over the cycle; marks: horizontal lines (value, label)."""
    x0, y0, x1, y1 = box
    f = font(15)
    values = [v for _, _, vs in series for v in vs] + [m[0] for m in marks]
    lo, hi = min(values), max(values)
    pad = (hi - lo) * 0.08 or 1.0
    lo, hi = lo - pad, hi + pad
    draw.rectangle(box, fill=(250, 250, 250), outline=(120, 120, 120))
    draw.text((x0 + 6, y0 + 4), "%s  [%.3g … %.3g %s]" % (title, lo + pad, hi - pad, unit), fill=(20, 20, 20), font=f)

    def at(i, n, v):
        return x0 + (x1 - x0) * i / max(1, n - 1), y1 - (y1 - y0 - 26) * (v - lo) / (hi - lo) - 2

    for value, label in marks:
        y = at(0, 2, value)[1]
        draw.line((x0, y, x1, y), fill=(200, 60, 60), width=1)
        draw.text((x1 - 8 - draw.textlength(label, font=f), y - 18), label, fill=(200, 60, 60), font=f)
    tx = x0 + 6
    for label, colour, vs in series:
        draw.line([at(i, len(vs), v) for i, v in enumerate(vs)], fill=colour, width=3)
        draw.text((tx, y1 - 22), label, fill=colour, font=f)
        tx += draw.textlength(label, font=f) + 16


def picture(path, travel, name, clip_name, clip, lines, expect):
    strip = Image.open(travel).convert("RGB")
    w = strip.width
    f, small = font(22), font(16)
    n, legs = len(clip["root_z"]), clip["legs"]
    text_h = 30 * len(lines) + 20
    img = Image.new("RGB", (w, strip.height + 180 + 3 * 250 + text_h + 60), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((16, 12), "%s: %s (%.2f s, %.1f m/s w skali modelu)" % (name, clip_name, n / clip["fps"], clip["speed"]), fill=(0, 0, 0), font=f)
    img.paste(strip, (0, 50))
    y = 50 + strip.height + 10
    draw.text((16, y), "Kiedy która stopa stoi na ziemi (jeden cykl, klatki 0–%d)" % (n - 1), fill=(0, 0, 0), font=small)
    for r, leg in enumerate(legs):
        yy = y + 28 + r * 30
        draw.text((16, yy + 2), LEG_NAMES[leg], fill=(0, 0, 0), font=small)
        draw.rectangle((150, yy, w - 20, yy + 22), outline=(170, 170, 170))
        for i, z in enumerate(legs[leg]["low"]):
            if z < CONTACT:
                draw.rectangle((150 + (w - 170) * i / n, yy, 150 + (w - 170) * (i + 1) / n, yy + 22), fill=COLORS[leg])
    y += 160
    half = (w - 48) // 2
    plot(draw, (16, y, 16 + half, y + 230), [(LEG_NAMES[leg], COLORS[leg], [100 * v for v in d["low"]]) for leg, d in legs.items()], "Wysokość stóp", "cm")
    plot(draw, (32 + half, y, 32 + 2 * half, y + 230), [("zad", (90, 90, 90), [100 * v for v in clip["root_z"]]), ("łopatki", (60, 150, 90), [100 * v for v in clip["shoulder_z"]]), ("głowa", (200, 60, 160), [100 * v for v in clip["head_z"]])], "Wysokość zadu, łopatek i głowy", "cm")
    y += 250
    marks = [(expect["hind_lean"], "cel tył")] if "hind_lean" in expect else []
    marks += [(-expect["front_lean"], "cel przód")] if "front_lean" in expect else []
    plot(draw, (16, y, 16 + half, y + 230), [(LEG_NAMES[leg], COLORS[leg], d["lean"]) for leg, d in legs.items()], "Noga od pionu (+ w tył, − w przód)", "°", marks)
    marks = [(100 * expect["hind_reach"], "cel")] if "hind_reach" in expect else []
    plot(draw, (32 + half, y, 32 + 2 * half, y + 230), [(LEG_NAMES[leg], COLORS[leg], [100 * v for v in d["reach"]]) for leg, d in legs.items()], "Wyprost nogi", "% długości", marks)
    y += 250
    plot(draw, (16, y, 16 + half, y + 230), [(LEG_NAMES[leg], COLORS[leg], [abs(v) for v in d["knee"]]) for leg, d in legs.items()], "Kąt w kolanie / łokciu", "°")
    plot(draw, (32 + half, y, 32 + 2 * half, y + 230), [("rozciągnięcie", (160, 40, 40), clip["stretch"])], "Najdłuższa krawędź skóry", "x", [(STRETCH[0], "uwaga")])
    y += 250
    for level, text in lines:
        tag, colour = {0: ("OK", (30, 140, 60)), 1: ("UWAGA", (210, 130, 0)), 2: ("BŁĄD", (200, 40, 40)), -1: ("", (90, 90, 90))}[level]
        draw.text((16, y), tag, fill=colour, font=small)
        draw.text((100, y), text, fill=(20, 20, 20), font=small)
        y += 30
    img.save(path)


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "hare"
    out = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join("build", "animal_check"))
    os.makedirs(out, exist_ok=True)
    run = subprocess.run(["blender", "-b", "-P", os.path.join(HERE, "gen_animals.py"), "--", os.path.join(out, "model"),
                          "--only", name, "--check", out], capture_output=True, text=True)
    data_path = os.path.join(out, name + ".json")
    if run.returncode or not os.path.exists(data_path) or "Traceback" in run.stderr + run.stdout:
        print((run.stdout + run.stderr)[-3000:])
        sys.exit("blender failed")
    with open(data_path) as fh:
        data = json.load(fh)
    rest = data["clips"].pop("rest")
    totals = [0, 0, 0]
    for clip_name, clip in data["clips"].items():
        expect = animal_clips.EXPECT.get(name, {}).get(clip_name, {})
        lines = judge(name, clip_name, clip, rest, data["length"], expect)
        print("\n%s / %s  (%d klatek, %.2f s%s)" % (name, clip_name, clip["frames"], clip["frames"] / clip["fps"], ", pętla" if clip["loop"] else ""))
        for level, text in lines:
            print("  %-6s %s" % ({0: "OK", 1: "UWAGA", 2: "BŁĄD", -1: ""}[level], text))
            if level >= 0:
                totals[level] += 1
        travel = os.path.join(out, "%s_%s_travel.png" % (name, clip_name))
        if os.path.exists(travel):
            picture(os.path.join(out, "%s_%s_check.png" % (name, clip_name)), travel, name, clip_name, clip, lines, expect)
            os.remove(travel)
    print("\nrazem: %d OK, %d uwag, %d błędów; obrazy w %s" % (totals[0], totals[1], totals[2], out))


if __name__ == "__main__":
    main()
