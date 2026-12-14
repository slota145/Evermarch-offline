class_name AmbienceMix
extends RefCounted
## How strong each ambient effect of the world is at a place and hour (G3), pure:
## snowflakes, dust, butterflies, fireflies... (data/visuals.json "ambience" "effects").
## A biome names its effects with a share 0..1 ("biomes" "<id>" "ambience"), a zone may
## add its own; an effect's "when" ties it to the daylight. Strengths move smoothly
## towards their targets (`step`), so effects fade when the player crosses a border.

## Effects by day only show from this much daylight on, fully from the second value.
const DAY_RANGE := Vector2(0.45, 0.8)

var values: Dictionary = {} # effect id -> strength 0..1


## Share of an effect by the time of day: "day" (gone at night), "night" (at most
## `day_share` of it by day) or always. `daylight` is 0 (night) .. 1 (full day).
static func time_share(effect: Dictionary, daylight: float) -> float:
	match str(effect.get("when", "")):
		"day":
			return smoothstep(DAY_RANGE.x, DAY_RANGE.y, daylight)
		"night":
			return lerpf(1.0, clampf(float(effect.get("day_share", 0.0)), 0.0, 1.0), smoothstep(0.25, 0.75, daylight))
	return 1.0


## Target strength per effect: the biome's share (plus the zone's, capped at 1) times
## the time of day. Effects the place does not name are 0; unknown names are left out.
static func targets(effects: Dictionary, biome: Dictionary, zone: Dictionary, daylight: float) -> Dictionary:
	var out := {}
	for id: String in effects:
		var share := float(biome.get(id, 0.0)) + float(zone.get(id, 0.0))
		out[id] = clampf(share, 0.0, 1.0) * time_share(effects[id], daylight)
	return out


## Moves every strength towards its target by at most `amount` (0..1 per call).
## Returns true while anything is still moving.
func step(target: Dictionary, amount: float) -> bool:
	var moving := false
	for id: String in target:
		var now := float(values.get(id, 0.0))
		var to := float(target[id])
		if is_equal_approx(now, to):
			values[id] = to
			continue
		values[id] = move_toward(now, to, amount)
		moving = true
	for id: String in values:
		if not target.has(id) and float(values[id]) > 0.0:
			values[id] = move_toward(float(values[id]), 0.0, amount)
			moving = true
	return moving


func get_f(id: String) -> float:
	return float(values.get(id, 0.0))


## Number of an effect's particles shown: its count scaled by the strength and the
## graphics quality's share.
static func shown(count: int, strength: float, quality_share: float) -> int:
	return roundi(count * clampf(strength, 0.0, 1.0) * clampf(quality_share, 0.0, 1.0))
