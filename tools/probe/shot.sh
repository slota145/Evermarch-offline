#!/usr/bin/env bash
# In-game screenshots without a screen, on the phone's renderer (Mobile / Vulkan).
# Usage: GODOT=<godot binary> tools/probe/shot.sh <out dir> "<dev command>;<dev command>..." [hour]
#   tools/probe/shot.sh /tmp/shots "tp -18 -109;tpsector C8" 7.5
# Writes <out dir>/cl1.png, cl2.png... (one per command, 1920x1080) and prints the
# triangles per frame. Needs xvfb-run and the lavapipe Vulkan driver.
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
printf '[display]\nwindow/size/viewport_width=1920\nwindow/size/viewport_height=1080\n' > override.cfg
PROBE_PTS="$PTS" PROBE_OUT="$OUT" PROBE_TIME="$HOUR" VK_ICD_FILENAMES="${VK_ICD_FILENAMES:-/usr/share/vulkan/icd.d/lvp_icd.json}" \
	timeout "${SHOT_TIMEOUT:-170}" xvfb-run -a "$GODOT" --path . --rendering-driver vulkan res://zz_probe.tscn > "$OUT/probe.log" 2>&1 || true
grep -E "TRIS|SCRIPT ERROR|Parse Error" "$OUT/probe.log" || true
ls "$OUT"/cl*.png
