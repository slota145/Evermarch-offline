class_name DayCycle
extends RefCounted
## Time of day for the looks of the world (pure): the hour from the game time and
## the light, sky and ambient colours interpolated from keys (data/visuals.json "day").

var cycle_minutes: float = 40.0
var start_hour: float = 9.0
var dawn: float = 5.0
var dusk: float = 20.5
## Sun height in degrees at dawn/dusk (x) and at midday (y).
var sun_elevation := Vector2(12.0, 62.0)
## Keys sorted by hour: {h: float, <name>: Color | float}.
var keys: Array[Dictionary] = []


static func from_dict(d: Dictionary) -> DayCycle:
	var c := DayCycle.new()
	c.cycle_minutes = maxf(0.1, float(d.get("cycle_minutes", 40.0)))
	c.start_hour = float(d.get("start_hour", 9.0))
	c.dawn = float(d.get("dawn", 5.0))
	c.dusk = float(d.get("dusk", 20.5))
	var el: Array = d.get("sun_elevation", [12.0, 62.0])
	c.sun_elevation = Vector2(float(el[0]), float(el[1]))
	for k: Dictionary in d.get("keys", []):
		var key := {}
		for name: String in k:
			var v: Variant = k[name]
			key[name] = Color.from_string(v, Color.MAGENTA) if v is String else float(v)
		c.keys.append(key)
	c.keys.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["h"] < b["h"])
	return c


## Hour of the day (0..24) at game time `t` seconds; `offset` hours shift it (dev).
func hour_at(t: float, offset: float = 0.0) -> float:
	return fposmod(start_hour + offset + t / (cycle_minutes * 60.0) * 24.0, 24.0)


func is_night(hour: float) -> bool:
	return hour >= dusk or hour < dawn


## Value of `name` at `hour`, interpolated between the neighbouring keys (wrapping at midnight).
func value(name: String, hour: float) -> Variant:
	if keys.is_empty():
		return null
	var n := keys.size()
	var after := 0
	while after < n and float(keys[after]["h"]) <= hour:
		after += 1
	var a: Dictionary = keys[(after - 1 + n) % n]
	var b: Dictionary = keys[after % n]
	var ha := float(a["h"])
	var hb := float(b["h"])
	if after == 0:
		ha -= 24.0
	if after == n:
		hb += 24.0
	var f := 0.0 if hb - ha <= 0.0001 else clampf((hour - ha) / (hb - ha), 0.0, 1.0)
	var va: Variant = a.get(name)
	var vb: Variant = b.get(name)
	if va is Color:
		return (va as Color).lerp(vb, f)
	return lerpf(float(va), float(vb), f)


## Direction the light comes from: Vector2(elevation, azimuth) in degrees. The sun
## crosses the sky from dawn to dusk; at night the moon stands high in the south.
func light_angles(hour: float) -> Vector2:
	if not is_night(hour):
		var p := (hour - dawn) / (dusk - dawn) # 0..1 over the day
		return Vector2(lerpf(sun_elevation.x, sun_elevation.y, sin(p * PI)), lerpf(-110.0, 110.0, p))
	var night_len := 24.0 - dusk + dawn
	var q := fposmod(hour - dusk, 24.0) / night_len
	return Vector2(lerpf(30.0, 50.0, sin(q * PI)), lerpf(-60.0, 60.0, q))
