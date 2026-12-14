#!/usr/bin/env bash
# Temporary swap of the player's model for a new build of the hero (tools/models/gen_human.py), to look at it in
# the game with tools/probe/shot.sh before it is committed as assets/characters/player.glb (the hero is in the
# game since D-398, so PLACES and character_paint already match: "on" only swaps the model).
# Usage: GODOT=<godot binary> tools/probe/hero_swap.sh on <hero.glb built with --game>
#        GODOT=<godot binary> tools/probe/hero_swap.sh off
# "on" copies the model over assets/characters/player.glb, gives CharacterModel.PLACES the hero's values
# (where weapons hang and how they lie in the hands) and empties `character_paint` in data/visuals.json (the
# hero has its own colours). "off" takes the four files back from git: NEVER commit while the swap is on, and
# do not keep other changes in those files while it is. Everyone in the game shares the model, so agents show
# only the sets the hero already has.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
GODOT="${GODOT:-godot}"
cd "$ROOT"
FILES=(game/assets/characters/player.glb game/assets/characters/player.glb.import
       game/world/characters/character_model.gd game/data/visuals.json)
case "${1:-}" in
on)
  cp "${2:?hero glb}" game/assets/characters/player.glb
  python3 - <<'PY'
import json
import re

# As in character_model.gd: the skeleton's space at rest (metres; +X the character's left, +Y up, +Z forward):
# [bone, grip centre, towards the tip, out of the flat side]. Measured on the hero's T-pose and idle clip.
PLACES = '''const PLACES := {
	&"hand": [&"hand_r", Vector3(-0.851, 1.356, -0.047), Vector3(0.0, 0.0, 1.0), Vector3(0.0, 1.0, 0.0)],
	&"belt_left": [&"root", Vector3(0.27, 0.99, 0.0), Vector3(0.1, -0.85, -0.5), Vector3(1.0, 0.0, 0.0)],
	&"belt_right": [&"root", Vector3(-0.27, 0.98, -0.03), Vector3(-0.08, -0.97, -0.2), Vector3(-1.0, 0.0, 0.0)],
	&"left_forearm": [&"arm_lower_l", Vector3(0.652, 1.49, -0.05), Vector3(-1.0, 0.0, 0.0), Vector3(0.0, 1.0, 0.0)],
	&"left_hand": [&"hand_l", Vector3(0.851, 1.356, -0.047), Vector3(-0.7, 0.3, 0.64), Vector3(0.0, 1.0, 0.0)],
	&"left_hand_flat": [&"hand_l", Vector3(0.851, 1.356, -0.047), Vector3(0.0, 0.0, 1.0), Vector3(0.0, 1.0, 0.0)],
	&"back": [&"chest", Vector3(0.0, 1.27, -0.235), Vector3(0.0, 1.0, 0.0), Vector3(0.0, 0.0, -1.0)],
	&"back_weapon": [&"chest", Vector3(-0.24, 0.98, -0.245), Vector3(0.53, 0.85, 0.0), Vector3(0.0, 0.0, -1.0)],
	&"back_spear": [&"chest", Vector3(-0.22, 0.8, -0.245), Vector3(0.34, 0.94, 0.0), Vector3(0.0, 0.0, -1.0)],
	&"back_bow": [&"chest", Vector3(0.0, 1.3, -0.24), Vector3(0.43, 0.9, 0.0), Vector3(0.0, 0.0, -1.0)],
	&"back_crossbow": [&"chest", Vector3(0.0, 1.12, -0.25), Vector3(0.0, 0.0, -1.0), Vector3(-1.0, 0.0, 0.0)],
	&"left_hand_bow": [&"hand_l", Vector3(0.851, 1.356, -0.047), Vector3(0.0, 0.0, 1.0), Vector3(0.0, -1.0, 0.0)],
	&"right_hand_crossbow": [&"hand_r", Vector3(-0.851, 1.356, -0.047), Vector3(0.0, 0.0, 1.0), Vector3(0.0, 1.0, 0.0)],
	&"belt_back": [&"chest", Vector3(-0.12, 1.0, -0.2), Vector3(0.0, 1.0, 0.0), Vector3(0.0, 0.0, -1.0)],
}'''
path = "game/world/characters/character_model.gd"
text, count = re.subn(r"const PLACES := \{.*?\n\}", lambda m: PLACES, open(path).read(), flags=re.S)
assert count == 1, "CharacterModel.PLACES not found"
open(path, "w").write(text)
path = "game/data/visuals.json"
data = json.load(open(path))
data["character_paint"] = {}
open(path, "w").write(json.dumps(data, indent=1, ensure_ascii=False))
PY
  ;;
off)
  git checkout -- "${FILES[@]}"
  ;;
*)
  echo "usage: hero_swap.sh on <hero.glb> | off" >&2
  exit 2
  ;;
esac
"$GODOT" --headless --path game --import > /dev/null 2>&1 || true
git status --short -- "${FILES[@]}"
