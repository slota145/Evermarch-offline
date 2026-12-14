class_name WorldLighting
extends Node3D
## Sky, sun/moon, ambient light, fog and colour grading of the world (G1, G3). The
## time of day follows the game clock (DayCycle); fog, low mist, colour grading and
## sun shafts take the look of the biome the player stands in, changed by dangerous
## zones (data/visuals.json "light", "biomes", "zones"), and blend when it changes.
## Ambient particles (BiomeAmbience: snow, dust, butterflies...) follow the same place.
## Shadows, SSAO, shafts and particles follow the graphics quality (Settings, "light" "quality").

const QUALITIES: PackedStringArray = ["low", "medium", "high"]
const TONEMAPS := {"linear": Environment.TONE_MAPPER_LINEAR, "reinhard": Environment.TONE_MAPPER_REINHARDT,
	"filmic": Environment.TONE_MAPPER_FILMIC, "aces": Environment.TONE_MAPPER_ACES, "agx": Environment.TONE_MAPPER_AGX}

## How much of the day's light there is now, 0 (night) .. 1 (full day): fires and lamps of the world
## burn brighter as it falls (StationView).
static var daylight: float = 1.0

var world: WorldState
var focus: Node3D
var cycle: DayCycle
var env: Environment
var sun: DirectionalLight3D
var sky_mat: ProceduralSkyMaterial
var shafts: LightShafts
var ambience: BiomeAmbience
## Dev: hours added to the clock's time of day; `frozen_hour` >= 0 stops the clock.
var hour_offset: float = 0.0
var frozen_hour: float = -1.0
var fog_on: bool = true:
	set(v):
		fog_on = v
		if env:
			env.fog_enabled = v
## Dev: colour grading (saturation, contrast, curve) on/off.
var grade_on: bool = true:
	set(v):
		grade_on = v
		if env:
			env.adjustment_enabled = v
## Current graphics quality ("low", "medium", "high"); Settings decides, `gfx quality` overrides.
var quality: String = ""

var _vis: Dictionary = {}
var _light: Dictionary = {}
var _look := BiomeLook.new()
var _target := BiomeLook.new()
var _curve_look := BiomeLook.new()
var _curve_tex: ImageTexture
var _area_left: float = 0.0


func setup(w: WorldState, player: Node3D) -> void:
	world = w
	focus = player
	_vis = w.data.visuals
	_light = _vis.get("light", {})
	cycle = DayCycle.from_dict(_vis.get("day", {}))
	sky_mat = ProceduralSkyMaterial.new()
	sky_mat.sun_angle_max = 20.0
	sky_mat.ground_bottom_color = Color("2a3020")
	var sky := Sky.new()
	sky.sky_material = sky_mat
	sky.radiance_size = Sky.RADIANCE_SIZE_32
	sky.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	set_tonemap(str(_light.get("tonemap", "filmic")))
	env.tonemap_exposure = float(_light.get("exposure", 1.0))
	env.tonemap_white = float(_light.get("white", 1.0))
	env.fog_enabled = true
	# Fog in the depth (G3): clear around the player, the biome's colour further away.
	env.fog_mode = Environment.FOG_MODE_DEPTH
	env.fog_depth_curve = float(_light.get("fog_curve", 1.6))
	env.fog_sky_affect = float(_light.get("fog_sky_affect", 0.4))
	env.fog_sun_scatter = float(_light.get("fog_sun_scatter", 0.15))
	env.fog_aerial_perspective = float(_light.get("fog_aerial_perspective", 0.0))
	env.adjustment_enabled = true
	_curve_tex = ImageTexture.create_from_image(_curve_look.grade_image())
	env.adjustment_color_correction = _curve_tex
	var ssao: Dictionary = _light.get("ssao", {})
	env.ssao_radius = float(ssao.get("radius", 1.0))
	env.ssao_intensity = float(ssao.get("intensity", 2.0))
	env.ssao_power = float(ssao.get("power", 1.5))
	env.ssao_light_affect = float(ssao.get("light_affect", 0.0))
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	sun = DirectionalLight3D.new()
	sun.shadow_enabled = true
	add_child(sun)
	shafts = LightShafts.new()
	shafts.map = w.map
	shafts.setup(_light.get("shafts", {}))
	add_child(shafts)
	ambience = BiomeAmbience.new()
	ambience.name = "Ambience"
	ambience.setup(_vis.get("ambience", {}))
	add_child(ambience)
	_update_area()
	_look = _target.copy()
	apply_quality(Settings.data.graphics_quality)
	Settings.changed.connect(_on_settings_changed)
	_apply(0.0)


func hour() -> float:
	return frozen_hour if frozen_hour >= 0.0 else cycle.hour_at(GameClock.sim_time, hour_offset)


## Shadows, SSAO and sun shafts of a quality preset (data/visuals.json "light" "quality").
func apply_quality(q: String) -> void:
	quality = q if q in QUALITIES else "medium"
	var p: Dictionary = (_light.get("quality", {}) as Dictionary).get(quality, {})
	sun.shadow_enabled = bool(p.get("shadows", true))
	sun.directional_shadow_max_distance = float(p.get("shadow_distance", 60.0))
	var splits := int(p.get("shadow_splits", 4))
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL if splits <= 1 \
		else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS if splits == 2 else DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.shadow_blur = float(p.get("shadow_blur", 1.0))
	RenderingServer.directional_shadow_atlas_set_size(int(p.get("shadow_size", 2048)), true)
	RenderingServer.directional_soft_shadow_filter_set_quality(int(p.get("soft_shadows", 0)) as RenderingServer.ShadowQuality)
	env.ssao_enabled = bool(p.get("ssao", false))
	shafts.max_count = int(p.get("shafts", 0))
	ambience.quality_share = float(p.get("particles", 1.0))


func _on_settings_changed() -> void:
	if Settings.data.graphics_quality != quality:
		apply_quality(Settings.data.graphics_quality)


func set_tonemap(mode: String) -> bool:
	if not TONEMAPS.has(mode):
		return false
	env.tonemap_mode = TONEMAPS[mode]
	return true


func tonemap_name() -> String:
	return str(TONEMAPS.find_key(env.tonemap_mode))


func _process(delta: float) -> void:
	if world == null:
		return
	_area_left -= delta
	if _area_left <= 0.0:
		_area_left = 0.5
		_update_area()
	_look.blend(_target, clampf(delta * 0.8, 0.0, 1.0))
	_apply(delta)


## Look of the biome and zone under the player.
func _update_area() -> void:
	if focus == null:
		return
	var p := focus.global_position
	var b: Dictionary = (_vis.get("biomes", {}) as Dictionary).get(world.map.biome_id_at(p), {})
	var z: Dictionary = (_vis.get("zones", {}) as Dictionary).get(String(world.zones.zone_at(p)), {})
	_target = BiomeLook.from_dicts(_light.get("grade", {}), b).with_zone(z)
	ambience.set_place(b.get("ambience", {}), z.get("ambience", {}))


func _apply(delta: float) -> void:
	var h := hour()
	var top: Color = cycle.value("sky_top", h)
	var horizon: Color = cycle.value("sky_horizon", h)
	var light_mult := _look.get_f("light")
	sky_mat.sky_top_color = top
	sky_mat.sky_horizon_color = horizon
	sky_mat.ground_horizon_color = horizon.darkened(0.2)
	sun.light_color = cycle.value("sun", h)
	var sun_energy := float(cycle.value("sun_energy", h))
	sun.light_energy = sun_energy * light_mult
	var ang := cycle.light_angles(h)
	sun.rotation_degrees = Vector3(-ang.x, ang.y, 0)
	env.ambient_light_color = (cycle.value("ambient", h) as Color)
	env.ambient_light_energy = float(cycle.value("ambient_energy", h)) * light_mult
	# Fog: biome colour lit by the time of day (darker and bluer at night).
	daylight = clampf(sun_energy / 1.15, 0.0, 1.0)
	env.fog_light_color = _look.get_c("fog") * horizon.lerp(Color.WHITE, 0.35) * lerpf(0.45, 1.0, daylight) * light_mult
	env.fog_density = _look.get_f("fog_max")
	var cam := get_viewport().get_camera_3d()
	if cam and focus:
		var near := cam.global_position.distance_to(focus.global_position) * float(_light.get("fog_start", 0.9))
		env.fog_depth_begin = near
		env.fog_depth_end = near + _look.get_f("fog_depth")
	# Low mist (swamps, forest floor): height fog just above the player's ground.
	if focus:
		env.fog_height = focus.global_position.y + _look.get_f("mist_height")
	env.fog_height_density = _look.get_f("mist_density")
	env.adjustment_saturation = _look.get_f("saturation")
	env.adjustment_contrast = _look.get_f("contrast")
	env.adjustment_brightness = _look.get_f("brightness")
	# Darker middle tones only in full daylight: dusk and night are dim already.
	var graded := _look.copy()
	graded.values["gamma"] = lerpf(1.0, _look.get_f("gamma"), smoothstep(0.5, 1.0, daylight))
	if _curve_look.distance(graded) > 0.002: # the curve image is rebuilt only when the look changed
		_curve_look = graded
		_curve_tex.update(_curve_look.grade_image())
	if focus:
		var night := cycle.is_night(h)
		shafts.strength = 0.0 if night else _look.get_f("shafts") * smoothstep(0.35, 0.9, daylight)
		shafts.tint = (cycle.value("sun", h) as Color)
		shafts.update_shafts(focus.global_position, sun.global_transform.basis.z, get_viewport().get_camera_3d(), delta)
		# Particles that do not shine take the colour of the hour: dim and blue at night.
		ambience.daylight = daylight
		ambience.light = (sun.light_color.lerp(Color.WHITE, 0.5) * lerpf(0.3, 1.0, daylight)) * light_mult
		ambience.update_ambience(focus.global_position, get_viewport().get_camera_3d(), delta)
