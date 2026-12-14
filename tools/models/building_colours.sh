#!/usr/bin/env bash
# The buildings' colours for the game, solved through the game's renderer (see tools/models/building_colours.py):
# a colour chart is made, shown by the game at noon from straight above, read from the screenshot and painted
# again, until every material's patch shows its colour of the reference sheets.
# Usage: GODOT=<godot binary> tools/models/building_colours.sh [rounds=4] [hour=12]
# Writes tools/models/building_colours.json (commit it); shots and logs in build/building_chart/.
# Run it after a change of the game's light or grade or of building_kit.PALETTE, then make the buildings
# again: blender -b -P tools/models/gen_buildings.py
set -euo pipefail
ROUNDS="${1:-4}"; HOUR="${2:-12}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
GODOT="${GODOT:-godot}"
OUT="$ROOT/build/building_chart"
CHART="$ROOT/game/assets/models/buildings/zz_chart.glb"
cleanup() { rm -f "$CHART" "$CHART.import"; }
trap cleanup EXIT
mkdir -p "$OUT"
for round in $(seq 1 "$ROUNDS"); do
	echo "== round $round"
	blender -b -P "$ROOT/tools/models/building_colours.py" -- make > "$OUT/make$round.log" 2>&1 || { cat "$OUT/make$round.log"; exit 1; }
	"$GODOT" --headless --path "$ROOT/game" --import > /dev/null 2>&1 || true
	# Dawnhold's armory door: the chart's middle stands on it, the player in the chart's empty middle.
	GODOT="$GODOT" "$ROOT/tools/probe/shot.sh" "$OUT/round$round" \
		"tpcity dawnhold|buildings model armory zz_chart.glb|goto armory|hitches off|cam 20 0 85" "$HOUR" > "$OUT/shot$round.log" 2>&1
	if python3 "$ROOT/tools/models/building_colours.py" read "$OUT/round$round/cl1.png" "$HOUR"; then
		echo "the screen shows the sheets' colours"; exit 0
	fi
done
echo "not there after $ROUNDS rounds: run again (the table keeps the last answer)"; exit 3
