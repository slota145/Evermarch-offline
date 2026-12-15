#!/usr/bin/env bash
# In-game screenshots without a screen, on the phone's renderer (Mobile / Vulkan).
# Usage: GODOT=<godot binary> tools/probe/shot.sh <out dir> "<dev command>;<dev command>..." [hour]
#   tools/probe/shot.sh /tmp/shots "tp -18 -109;tpsector C8|cam 14 30" 7.5   (| = several commands, one shot)
# Writes <out dir>/cl1.png, cl2.png... (one per command) and prints the
# triangles per frame and the average render time (CPU/GPU ms; on the software Vulkan
# driver compare runs with each other, the absolute values are not a phone's).
# PROBE_PRE="gfx quality low;..." runs extra dev commands before every shot.
# PROBE_SIZE=1080x1920 shoots in portrait (default 1920x1080).
# Needs xvfb-run and the lavapipe Vulkan driver.
set -euo pipefail
OUT="${1:?out dir}"; PTS="${2:?dev commands separated by ;}"; HOUR="${3:-12}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
GODOT="${GODOT:-godot}"
mkdir -p "$OUT"
cd "$ROOT/game"
cleanup() { rm -f zz_probe.gd zz_probe.gd.uid zz_probe.tscn override.cfg; }
trap cleanup EXIT
cp "$ROOT/tools/probe/shot_probe.gd" zz_probe.gd
printf '[gd_scene format=3]\n[ext_resource type="Script" path="res://zz_probe.gd" id="1"]\n[node name="P" type="Node"]\nscript = ExtResource("1")\n' > zz_probe.tscn
SIZE="${PROBE_SIZE:-1920x1080}"
printf '[display]\nwindow/size/viewport_width=%s\nwindow/size/viewport_height=%s\n' "${SIZE%x*}" "${SIZE#*x}" > override.cfg
PROBE_PTS="$PTS" PROBE_OUT="$OUT" PROBE_TIME="$HOUR" VK_ICD_FILENAMES="${VK_ICD_FILENAMES:-$(ls /usr/share/vulkan/icd.d/lvp_icd*.json /opt/lavapipe/lvp_icd.json 2>/dev/null | head -1)}" \
	timeout "${SHOT_TIMEOUT:-170}" xvfb-run -a "$GODOT" --path . --rendering-driver vulkan res://zz_probe.tscn > "$OUT/probe.log" 2>&1 || true
grep -E "TRIS|CMD|SCRIPT ERROR|Parse Error" "$OUT/probe.log" || true
ls "$OUT"/cl*.png
