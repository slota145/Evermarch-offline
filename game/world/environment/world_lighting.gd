class_name WorldLighting
extends Node3D
## Sky, sun/moon, ambient light and fog of the world (G1). The time of day follows
## the game clock (DayCycle); the fog takes the colour and density of the biome the
## player stands in, darkened by dangerous zones (data/visuals.json).

var world: WorldState
var focus: Node3D
var cycle: DayCycle
var env: Environment
var sun: DirectionalLight3D
var sky_mat: ProceduralSkyMaterial
## Dev: hours added to the clock's time of day; `frozen_hour` >= 0 stops the clock.
var hour_offset: float = 0.0
var frozen_hour: float = -1.0
var fog_on: bool = true:
	set(v):
		fog_on = v
		if env:
			env.fog_enabled = v

var _vis: Dictionary = {}
var _fog_color := Color("c8dce4")
var _fog_density: float = 0.006
var _light_mult: float = 1.0
var _area_left: float = 0.0
var _target_fog := Color("c8dce4")
var _target_density: float = 0.006
var _target_light: float = 1.0


func setup(w: WorldState, player: Node3D) -> void:
	world = w
	focus = player
	_vis = w.data.visuals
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
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_sky_affect = 0.4
	env.fog_sun_scatter = 0.15
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	sun = DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 60.0
	add_child(sun)
	_update_area()
	_fog_color = _target_fog
	_fog_density = _target_density
	_light_mult = _target_light
	_apply()


func hour() -> float:
	return frozen_hour if frozen_hour >= 0.0 else cycle.hour_at(GameClock.sim_time, hour_offset)


func _process(delta: float) -> void:
	if world == null:
		return
	_area_left -= delta
	if _area_left <= 0.0:
		_area_left = 0.5
		_update_area()
	var k := clampf(delta * 0.8, 0.0, 1.0)
	_fog_color = _fog_color.lerp(_target_fog, k)
	_fog_density = lerpf(_fog_density, _target_density, k)
	_light_mult = lerpf(_light_mult, _target_light, k)
	_apply()


## Fog and light of the biome and zone under the player.
func _update_area() -> void:
	if focus == null:
		return
	var p := focus.global_position
	var b: Dictionary = (_vis.get("biomes", {}) as Dictionary).get(world.map.biome_id_at(p), {})
	_target_fog = Color.from_string(str(b.get("fog", "c8dce4")), Color.LIGHT_BLUE)
	_target_density = float(b.get("fog_density", 0.006))
	_target_light = 1.0
	var z: Dictionary = (_vis.get("zones", {}) as Dictionary).get(String(world.zones.zone_at(p)), {})
	if not z.is_empty():
		_target_fog = _target_fog.lerp(Color.from_string(str(z.get("fog", "4a3448")), Color.DIM_GRAY), float(z.get("fog_mix", 0.0)))
		_target_density *= float(z.get("fog_mult", 1.0))
		_target_light = float(z.get("light_mult", 1.0))


func _apply() -> void:
	var h := hour()
	var top: Color = cycle.value("sky_top", h)
	var horizon: Color = cycle.value("sky_horizon", h)
	sky_mat.sky_top_color = top
	sky_mat.sky_horizon_color = horizon
	sky_mat.ground_horizon_color = horizon.darkened(0.2)
	sun.light_color = cycle.value("sun", h)
	sun.light_energy = float(cycle.value("sun_energy", h)) * _light_mult
	var ang := cycle.light_angles(h)
	sun.rotation_degrees = Vector3(-ang.x, ang.y, 0)
	env.ambient_light_color = (cycle.value("ambient", h) as Color)
	env.ambient_light_energy = float(cycle.value("ambient_energy", h)) * _light_mult
	# Fog: biome colour lit by the time of day (darker and bluer at night).
	var daylight := clampf(float(cycle.value("sun_energy", h)) / 1.15, 0.0, 1.0)
	env.fog_light_color = _fog_color * horizon.lerp(Color.WHITE, 0.55) * lerpf(0.45, 1.0, daylight) * _light_mult
	env.fog_density = _fog_density
