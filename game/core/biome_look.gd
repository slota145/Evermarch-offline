class_name BiomeLook
extends RefCounted
## Light and colour of one place (G3), pure: fog, low mist, colour grading and light
## shafts of a biome (data/visuals.json "light" defaults + "biomes" overrides),
## changed by a dangerous zone. Looks blend smoothly when the player walks between
## biomes (`blend`), and `grade_curve` gives the colour-correction curve per channel.

## Every key a look has; colours are Color, the rest float.
const DEFAULTS := {
	"fog": Color("c8dce4"),
	"fog_max": 0.3, # fog in the depth: strongest share at `fog_depth` metres behind the player
	"fog_depth": 40.0,
	"mist_height": 0.0, # metres of low mist above the player's ground (0 = none)
	"mist_density": 0.0,
	"saturation": 1.0,
	"contrast": 1.0,
	"brightness": 1.0,
	"gamma": 1.0, # > 1 darkens the middle tones (richer colour, less washed out)
	"shadow_tint": Color("404860"), # colour the darkest tones are lifted towards
	"shadow_mix": 0.0,
	"light_tint": Color.WHITE, # colour the bright tones are tinted with
	"light_mix": 0.0,
	"shafts": 0.0, # sun shafts between the trees, 0..1
	"light": 1.0, # multiplies sun and ambient energy
}

var values: Dictionary = DEFAULTS.duplicate()


## Look of a biome: `base` (the "light" "grade" defaults) overridden by the biome's own keys.
static func from_dicts(base: Dictionary, biome: Dictionary) -> BiomeLook:
	var l := BiomeLook.new()
	for src: Dictionary in [base, biome]:
		for key: String in src:
			if l.values.has(key):
				var def: Variant = DEFAULTS[key]
				l.values[key] = Color.from_string(str(src[key]), def) if def is Color else float(src[key])
	return l


## A dangerous zone over the look: fog mixed towards the zone's colour, denser,
## darker light and duller colours (data/visuals.json "zones").
func with_zone(z: Dictionary) -> BiomeLook:
	var l := copy()
	if z.is_empty():
		return l
	var zc := Color.from_string(str(z.get("fog", "4a3448")), Color.DIM_GRAY)
	l.values["fog"] = (values["fog"] as Color).lerp(zc, float(z.get("fog_mix", 0.0)))
	l.values["fog_max"] = minf(0.95, float(values["fog_max"]) * float(z.get("fog_mult", 1.0)))
	l.values["light"] = float(values["light"]) * float(z.get("light_mult", 1.0))
	l.values["saturation"] = float(values["saturation"]) * float(z.get("saturation_mult", 1.0))
	l.values["shafts"] = float(values["shafts"]) * float(z.get("light_mult", 1.0))
	return l


func copy() -> BiomeLook:
	var l := BiomeLook.new()
	l.values = values.duplicate()
	return l


## Moves this look towards `to` by share `k` (0..1); returns the largest change.
func blend(to: BiomeLook, k: float) -> float:
	var moved := 0.0
	for key: String in values:
		var a: Variant = values[key]
		var b: Variant = to.values[key]
		if a is Color:
			var c := (a as Color).lerp(b, k)
			moved = maxf(moved, absf(c.r - a.r) + absf(c.g - a.g) + absf(c.b - a.b))
			values[key] = c
		else:
			var f := lerpf(a, b, k)
			moved = maxf(moved, absf(f - a))
			values[key] = f
	return moved


## Largest difference of one value between two looks.
func distance(other: BiomeLook) -> float:
	var d := 0.0
	for key: String in values:
		var a: Variant = values[key]
		var b: Variant = other.values[key]
		if a is Color:
			d = maxf(d, absf((a as Color).r - (b as Color).r) + absf((a as Color).g - (b as Color).g) + absf((a as Color).b - (b as Color).b))
		else:
			d = maxf(d, absf(float(a) - float(b)))
	return d


func get_f(key: String) -> float:
	return float(values[key])


func get_c(key: String) -> Color:
	return values[key]


## Colour correction of a display value (0..1, after tonemapping) per channel: middle
## tones darkened by gamma, bright tones tinted with light_tint, dark tones lifted
## towards shadow_tint (soft, coloured shadows of the concept art instead of black).
## Same value in, same value out with gamma 1 and both mixes 0.
func grade_curve(v: float) -> Color:
	var x := pow(clampf(v, 0.0, 1.0), get_f("gamma"))
	var lt := get_c("light_tint")
	var lum := maxf(0.001, lt.r * 0.299 + lt.g * 0.587 + lt.b * 0.114)
	var wl := get_f("light_mix") * x
	var st := get_c("shadow_tint")
	var ws := get_f("shadow_mix") * (1.0 - x) * (1.0 - x)
	var out := Color(x, x, x)
	out.r = lerpf(lerpf(x, x * lt.r / lum, wl), st.r, ws)
	out.g = lerpf(lerpf(x, x * lt.g / lum, wl), st.g, ws)
	out.b = lerpf(lerpf(x, x * lt.b / lum, wl), st.b, ws)
	out.r = clampf(out.r, 0.0, 1.0)
	out.g = clampf(out.g, 0.0, 1.0)
	out.b = clampf(out.b, 0.0, 1.0)
	return out


## The curve as a 1-pixel-high image for Environment.adjustment_color_correction.
func grade_image(width: int = 128) -> Image:
	var img := Image.create(width, 1, false, Image.FORMAT_RGB8)
	for i in width:
		img.set_pixel(i, 0, grade_curve(float(i) / float(width - 1)))
	return img
