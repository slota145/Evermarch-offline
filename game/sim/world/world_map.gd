class_name WorldMap
extends RefCounted
## The open world (data/world.json): a grid of sectors, each with a biome and a
## tier (T1 by the cities, higher further out; the tier sets the danger zone).
## Terrain is built of plateaus: flat levels separated by cliffs, joined by ramps
## (few levels on glades, many stacked ones in the mountains), plus impassable
## rock massifs, water and roads. A coarse walkability grid gives path finding.
## Pure logic, deterministic from the world seed: the simulation uses it for
## movement and placement, the 3D layer for the terrain it draws. The simulation
## itself stays flat (y = 0); views add height.

const WATER_LEVEL := -0.35
## Path grid cell (metres).
const CELL := 4.0
const ROAD_REACH := 24.0

var data: GameData
var cfg: Dictionary
var sector_size: float = 160.0
## A sector is built and streamed in square chunks of this side (m).
var chunk_size: float = 160.0
## Chunks across the whole world.
var chunks := Vector2i.ZERO
var sectors := Vector2i(8, 8)
## World rectangle on the ground (x, z): origin = north-west corner.
var bounds := Rect2(-640, -640, 1280, 1280)
var seed_value: int = 1

var _letters: PackedStringArray = []
var _biomes: Dictionary = {} # letter -> biome dictionary
var _params: Array[Vector4] = [] # per sector: (terraces, hills, mountains, water)
var _tiers := PackedInt32Array()
var _terrace := FastNoiseLite.new()
var _ramp := FastNoiseLite.new()
var _hills := FastNoiseLite.new()
var _detail := FastNoiseLite.new()
var _ridge := FastNoiseLite.new()
var _water := FastNoiseLite.new()
var _jitter := FastNoiseLite.new()
var _jitter_amount: float = 10.0
var _mountain_height: float = 9.0
## Plateaus: height of one level, cliff and ramp widths (metres), the share of
## level edges that are ramps, and the steepest walkable slope.
var _step: float = 3.0
var _cliff_w: float = 2.0
var _ramp_w: float = 10.0
var _ramp_share: float = 0.3
var _max_slope: float = 0.55
var _contrast: float = 0.85
## Upper bound of the terrace noise gradient (per metre), measured at start.
var _grad_max: float = 0.05
var _road_ramp := Vector2(6, 14)
## Ramps added so every larger plateau can be reached (points, by 32 m cell).
const RAMP_CELL := 32.0
var _ramp_cells: Dictionary = {} # Vector2i -> PackedVector2Array
var _ramp_points := PackedVector2Array()
var _ramp_radius := Vector2(5, 8)
var _rim := Vector2(8, 24)
var _city_flat := Vector2(6, 40)
var _road_clear_r := Vector2(3, 10)
var _cities: Array[CityDef] = []
var _roads: Array[PackedVector2Array] = []
var _road_boxes: Array[Rect2] = []
var _segment_boxes: Array[PackedVector4Array] = [] # per road: (min x, min z, max x, max z) per segment
var _astar: AStarGrid2D
var _grid_size := Vector2i.ZERO
## Path grids depend only on the data and the seed: shared between WorldMaps
## and, when `cache_dir` is set (the game sets it), kept on disk between runs.
static var _grid_cache: Dictionary = {}
static var cache_dir: String = ""
## Bump when the terrain or grid rules change (invalidates disk caches).
const GRID_VERSION := 1


func _init(game_data: GameData, world_seed: int = 1) -> void:
	data = game_data
	seed_value = world_seed
	cfg = data.world
	sector_size = float(cfg.get("sector_size", 160.0))
	var s: Array = cfg.get("sectors", [8, 8])
	sectors = Vector2i(int(s[0]), int(s[1]))
	chunk_size = float(cfg.get("chunk_size", sector_size))
	chunks = sectors * roundi(sector_size / chunk_size)
	var w := sectors.x * sector_size
	var h := sectors.y * sector_size
	var o: Array = cfg.get("origin", [-w / 2.0, -h / 2.0])
	bounds = Rect2(float(o[0]), float(o[1]), w, h)
	for row: String in cfg.get("map", []):
		_letters.append(row)
	_biomes = cfg.get("biomes", {})
	for sy in sectors.y:
		for sx in sectors.x:
			var b := biome_of_sector(Vector2i(sx, sy))
			_params.append(Vector4(float(b.get("terraces", 1.0)), float(b.get("hills", 0.5)),
				float(b.get("mountains", 0.0)), float(b.get("water", 0.0))))
	var nz: Dictionary = cfg.get("noise", {})
	_setup_noise(_terrace, 6, float(nz.get("terrace_frequency", 0.011)), FastNoiseLite.FRACTAL_FBM)
	_setup_noise(_ramp, 7, float(nz.get("ramp_frequency", 0.02)), FastNoiseLite.FRACTAL_NONE)
	_setup_noise(_hills, 1, float(nz.get("hills_frequency", 0.02)), FastNoiseLite.FRACTAL_FBM)
	_setup_noise(_detail, 2, 0.05, FastNoiseLite.FRACTAL_NONE)
	_setup_noise(_ridge, 3, float(nz.get("rock_frequency", 0.009)), FastNoiseLite.FRACTAL_FBM)
	_setup_noise(_water, 4, float(nz.get("water_frequency", 0.011)), FastNoiseLite.FRACTAL_FBM)
	_setup_noise(_jitter, 5, 0.02, FastNoiseLite.FRACTAL_FBM)
	_terrace.fractal_octaves = 2
	_terrace.fractal_gain = float(nz.get("terrace_roughness", 0.3))
	_jitter_amount = float(nz.get("border_jitter", 24.0))
	_mountain_height = float(nz.get("mountain_height", 9.0))
	var tc: Dictionary = cfg.get("terrain", {})
	_step = float(tc.get("level_height", 3.0))
	_cliff_w = float(tc.get("cliff_width", 2.0))
	_ramp_w = float(tc.get("ramp_width", 10.0))
	_ramp_share = float(tc.get("ramp_share", 0.3))
	_max_slope = float(tc.get("max_slope", 0.55))
	_contrast = float(tc.get("contrast", 0.85))
	var rr: Array = tc.get("road_ramp", [6, 14])
	_road_ramp = Vector2(float(rr[0]), float(rr[1]))
	var cf: Array = cfg.get("city_flat_radius", [6, 40])
	_city_flat = Vector2(float(cf[0]), float(cf[1]))
	var rc: Array = cfg.get("road_clear_radius", [3, 10])
	_road_clear_r = Vector2(float(rc[0]), float(rc[1]))
	var rim: Array = cfg.get("edge_mountains", [8, 24])
	_rim = Vector2(float(rim[0]), float(rim[1]))
	for c: CityDef in data.cities.values():
		_cities.append(c)
	for road: Array in cfg.get("roads", []):
		var line := PackedVector2Array()
		for p: Array in road:
			line.append(Vector2(float(p[0]), float(p[1])))
		_roads.append(line)
		var box := Rect2(line[0], Vector2.ZERO)
		for q in line:
			box = box.expand(q)
		_road_boxes.append(box.grow(ROAD_REACH))
		var segs := PackedVector4Array()
		for i in line.size() - 1:
			var sb := Rect2(line[i], Vector2.ZERO).expand(line[i + 1]).grow(ROAD_REACH)
			segs.append(Vector4(sb.position.x, sb.position.y, sb.end.x, sb.end.y))
		_segment_boxes.append(segs)
	_measure_gradient()
	_compute_tiers()
	_ensure_grid() # also places the ramps the terrain needs


func _setup_noise(n: FastNoiseLite, salt: int, freq: float, fractal: FastNoiseLite.FractalType) -> void:
	n.seed = hash([seed_value, salt])
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = freq
	n.fractal_type = fractal
	n.fractal_octaves = 3


func is_valid() -> bool:
	return not _letters.is_empty()


# --- sectors, biomes and tiers ---------------------------------------------------

func sector_at(pos: Vector3) -> Vector2i:
	return Vector2i(clampi(floori((pos.x - bounds.position.x) / sector_size), 0, sectors.x - 1),
		clampi(floori((pos.z - bounds.position.y) / sector_size), 0, sectors.y - 1))


## Ground rectangle (x, z) of a sector.
func sector_rect(s: Vector2i) -> Rect2:
	return Rect2(bounds.position + Vector2(s) * sector_size, Vector2(sector_size, sector_size))


## The chunk (unit of building and streaming the terrain) a point lies in.
func chunk_at(pos: Vector3) -> Vector2i:
	return Vector2i(clampi(floori((pos.x - bounds.position.x) / chunk_size), 0, chunks.x - 1),
		clampi(floori((pos.z - bounds.position.y) / chunk_size), 0, chunks.y - 1))


## The sector a chunk belongs to.
func sector_of_chunk(c: Vector2i) -> Vector2i:
	return sector_at(Vector3(bounds.position.x + (c.x + 0.5) * chunk_size, 0, bounds.position.y + (c.y + 0.5) * chunk_size))


func chunk_rect(c: Vector2i) -> Rect2:
	return Rect2(bounds.position + Vector2(c) * chunk_size, Vector2(chunk_size, chunk_size))


## Short sector name for the map and HUD: column letter + row number ("E4").
static func sector_name(s: Vector2i) -> String:
	return "%s%d" % [char(65 + s.x), s.y + 1]


func biome_of_sector(s: Vector2i) -> Dictionary:
	if s.y < 0 or s.y >= _letters.size():
		return {}
	var row := _letters[s.y]
	if s.x < 0 or s.x >= row.length():
		return {}
	return _biomes.get(row[s.x], {})


## Sector a ground point belongs to, with wavy borders (biome and zone borders
## follow the same lines).
func region_at(pos: Vector3) -> Vector2i:
	var jx := _jitter.get_noise_2d(pos.x, pos.z) * _jitter_amount
	var jz := _jitter.get_noise_2d(pos.z + 913.0, pos.x - 271.0) * _jitter_amount
	return sector_at(Vector3(pos.x + jx, 0, pos.z + jz))


## Biome at a ground point (sector borders are wavy, not straight lines).
func biome_at(pos: Vector3) -> Dictionary:
	return biome_of_sector(region_at(pos))


func biome_id_at(pos: Vector3) -> String:
	return str(biome_at(pos).get("id", ""))


## Name key of a biome id ("BIOME_FOREST").
static func biome_key(id: String) -> String:
	return "BIOME_" + id.to_upper()


## Tier (1–6) of a sector: resources, monsters and the danger zone follow it.
func tier_of_sector(s: Vector2i) -> int:
	if s.x < 0 or s.y < 0 or s.x >= sectors.x or s.y >= sectors.y or _tiers.is_empty():
		return 1
	return _tiers[s.y * sectors.x + s.x]


func tier_at(pos: Vector3) -> int:
	return tier_of_sector(region_at(pos))


## Tiers grow with the distance (in sectors) from the nearest city, a bit more in
## harsh biomes, with a little randomness; neighbours differ by at most
## `max_step`. A "tier_map" (rows of digits) in world.json overrides it all.
func _compute_tiers() -> void:
	var tc: Dictionary = cfg.get("tiers", {})
	var n := sectors.x * sectors.y
	_tiers.resize(n)
	var fixed: Array = tc.get("tier_map", [])
	if fixed.size() == sectors.y:
		for sy in sectors.y:
			for sx in sectors.x:
				_tiers[sy * sectors.x + sx] = clampi(int(str(fixed[sy])[sx]), 1, 6)
		return
	var homes: Array[Vector2i] = []
	var growth: Array[float] = []
	for c in _cities:
		homes.append(sector_at(c.center))
		growth.append(c.tier_growth)
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([seed_value, "tiers"])
	var per := float(tc.get("per_sector", 0.85))
	var jit := float(tc.get("jitter", 0.5))
	var top := int(tc.get("max", 6))
	var max_step := int(tc.get("max_step", 2))
	var edge := float(tc.get("edge_bonus", 0.0))
	for sy in sectors.y:
		for sx in sectors.x:
			var s := Vector2i(sx, sy)
			var d := INF if not homes.is_empty() else 0.0
			for k in homes.size():
				d = minf(d, Vector2(s - homes[k]).length() * growth[k])
			var b := biome_of_sector(s)
			var t := 1.0 + d * per + float(b.get("tier_bonus", 0.0)) + rng.randf_range(-jit, jit)
			if sx == 0 or sy == 0 or sx == sectors.x - 1 or sy == sectors.y - 1:
				t += edge
			_tiers[sy * sectors.x + sx] = 1 if d == 0.0 else clampi(roundi(t), 1, top)
	var changed := true
	while changed:
		changed = false
		for sy in sectors.y:
			for sx in sectors.x:
				var k := sy * sectors.x + sx
				for dv: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
					var q := Vector2i(sx, sy) + dv
					if q.x < 0 or q.y < 0 or q.x >= sectors.x or q.y >= sectors.y:
						continue
					var lim := _tiers[q.y * sectors.x + q.x] + max_step
					if _tiers[k] > lim:
						_tiers[k] = lim
						changed = true


# --- terrain ------------------------------------------------------------------

## Terrain at (x, z): Vector3(height, blocked 0–1 (rock or cliff), water 0–1).
func sample(x: float, z: float) -> Vector3:
	var e := _eval(x, z)
	return Vector3(e.x, e.y, e.z)


## Terrain plus plateau level: Vector4(height, blocked, water, level) where the
## level is a whole number, +0.5 where its upper edge is a walkable ramp.
func _eval(x: float, z: float) -> Vector4:
	var p := _blend_params(x, z)
	var flat := _flatten(x, z) # 0 = keep flat (cities), 1 = free
	var rd := road_distance(Vector2(x, z))
	var clear := _road_clear(rd) # 0 = road, 1 = free
	var levels := p.x * flat
	var t := _terrace_value(x, z)
	var f := t * levels
	var lvl := floorf(f)
	var rise := 0.0
	var steep := 0.0
	var ramp_ok := true
	if levels > 0.01:
		var ramp := maxf(_ramp_mask(x, z), 1.0 - smoothstep(_road_ramp.x, _road_ramp.y, rd))
		var w := lerpf(_cliff_w, _ramp_w, ramp)
		ramp_ok = 1.5 * _step / w <= _max_slope
		var gap := lvl + 1.0 - f # to the next level up, in level units
		if gap < levels * _grad_max * w:
			var d := 0.5
			var g := Vector2(_terrace_value(x + d, z) - t, _terrace_value(x, z + d) - t).length() / d * levels
			var dist := gap / maxf(g, 0.000001) # metres to the edge of the level above
			if dist < w:
				var u := dist / w
				rise = 1.0 - u * u * (3.0 - 2.0 * u)
				steep = 6.0 * u * (1.0 - u) * _step / w
	var h := (lvl + rise) * _step
	h += (_hills.get_noise_2d(x, z) * 0.5 + 0.5) * p.y * flat
	var m := 0.0
	if p.z > 0.0:
		var r := _ridge.get_noise_2d(x, z) * 0.5 + 0.5
		m = clampf((r - (1.0 - p.z)) / 0.07, 0.0, 1.0)
	m = maxf(m, 1.0 - smoothstep(_rim.x, _rim.y, _edge_distance(x, z)))
	m *= flat * clear
	if m > 0.0:
		h += m * m * (3.0 - 2.0 * m) * _mountain_height * (1.0 + 0.3 * _detail.get_noise_2d(x, z))
	var wt := 0.0
	if p.w > 0.0:
		var wv := _water.get_noise_2d(x, z) * 0.5 + 0.5
		wt = clampf((wv - (1.0 - p.w)) / 0.08, 0.0, 1.0)
		wt *= (1.0 - smoothstep(0.5, 0.9, f)) * flat * clear # only on the lowest ground
	h = lerpf(h, WATER_LEVEL - 1.2, wt)
	var cliff := clampf((steep / _max_slope - 0.7) / 0.6, 0.0, 1.0)
	return Vector4(h, maxf(m, cliff), wt, lvl + (0.5 if ramp_ok else 0.0))


func _terrace_value(x: float, z: float) -> float:
	return clampf(_terrace.get_noise_2d(x, z) * _contrast + 0.5, 0.0, 1.0)


## 1 where level edges are gentle ramps, 0 where they are cliffs.
func _ramp_mask(x: float, z: float) -> float:
	var v := _ramp.get_noise_2d(x, z) * 0.5 + 0.5
	var at := 1.0 - _ramp_share
	var m := smoothstep(at - 0.03, at + 0.03, v)
	var key := Vector2i(floori(x / RAMP_CELL), floori(z / RAMP_CELL))
	if _ramp_cells.has(key):
		var here := Vector2(x, z)
		for q: Vector2 in _ramp_cells[key]:
			m = maxf(m, 1.0 - smoothstep(_ramp_radius.x, _ramp_radius.y, q.distance_to(here)))
	return m


func _measure_gradient() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 77
	var best := 0.0
	for i in 600:
		var x := rng.randf_range(bounds.position.x, bounds.end.x)
		var z := rng.randf_range(bounds.position.y, bounds.end.y)
		var t := _terrace_value(x, z)
		best = maxf(best, Vector2(_terrace_value(x + 0.5, z) - t, _terrace_value(x, z + 0.5) - t).length() / 0.5)
	_grad_max = maxf(best * 1.6, 0.001)


## Small-scale variation (-1..1) for ground colour patches.
func patch_noise(x: float, z: float) -> float:
	return _detail.get_noise_2d(x * 0.6, z * 0.6)


## Clump field (-1..1) with features about `size` metres across (where trees gather);
## `layer` picks an independent field.
func clump_noise(x: float, z: float, size: float, layer: int = 0) -> float:
	var k := 20.0 / maxf(size, 1.0)
	return _detail.get_noise_2d(x * k + 913.0 + layer * 5471.0, z * k - 377.0 - layer * 2909.0)


func height_at(x: float, z: float) -> float:
	return sample(x, z).x


## Whether a ground point can be walked on (not rock, cliff or water, inside the world).
func is_walkable(pos: Vector3) -> bool:
	if not bounds.has_point(Vector2(pos.x, pos.z)):
		return false
	var s := sample(pos.x, pos.z)
	return s.y < 0.5 and s.z < 0.5


func is_water(x: float, z: float) -> bool:
	return sample(x, z).z >= 0.5


## Terrain parameters blended between sector centres (smooth across borders).
func _blend_params(x: float, z: float) -> Vector4:
	var fx := (x - bounds.position.x) / sector_size - 0.5
	var fz := (z - bounds.position.y) / sector_size - 0.5
	var x0 := floori(fx)
	var z0 := floori(fz)
	var tx := fx - x0
	var tz := fz - z0
	var a := _param(x0, z0).lerp(_param(x0 + 1, z0), tx)
	var b := _param(x0, z0 + 1).lerp(_param(x0 + 1, z0 + 1), tx)
	return a.lerp(b, tz)


func _param(sx: int, sz: int) -> Vector4:
	sx = clampi(sx, 0, sectors.x - 1)
	sz = clampi(sz, 0, sectors.y - 1)
	return _params[sz * sectors.x + sx]


func _flatten(x: float, z: float) -> float:
	var f := 1.0
	for c in _cities:
		var d := maxf(absf(x - c.center.x), absf(z - c.center.z)) - c.half_size
		if d < _city_flat.y:
			f = minf(f, smoothstep(_city_flat.x, _city_flat.y, d))
	return f


func _road_clear(rd: float) -> float:
	return smoothstep(_road_clear_r.x, _road_clear_r.y, rd)


## Distance (metres) to the nearest road (INF beyond ROAD_REACH).
func road_distance(p: Vector2) -> float:
	var best := INF
	for li in _roads.size():
		if not _road_boxes[li].has_point(p):
			continue
		var line := _roads[li]
		var segs := _segment_boxes[li]
		for i in line.size() - 1:
			var sb := segs[i]
			if p.x < sb.x or p.y < sb.y or p.x > sb.z or p.y > sb.w:
				continue
			var q := Geometry2D.get_closest_point_to_segment(p, line[i], line[i + 1])
			best = minf(best, p.distance_to(q))
	return best


func roads() -> Array[PackedVector2Array]:
	return _roads


func _edge_distance(x: float, z: float) -> float:
	return minf(minf(x - bounds.position.x, bounds.end.x - x), minf(z - bounds.position.y, bounds.end.y - z))


## Distance to the nearest city centre.
func city_distance(pos: Vector3) -> float:
	var best := INF
	for c in _cities:
		best = minf(best, Vector2(pos.x - c.center.x, pos.z - c.center.z).length())
	return best


## How far `pos` is outside the nearest city's square (its walls); negative inside.
func city_gap(pos: Vector3) -> float:
	var best := INF
	for c in _cities:
		best = minf(best, maxf(absf(pos.x - c.center.x), absf(pos.z - c.center.z)) - c.half_size)
	return best


# --- path finding -------------------------------------------------------------

## Walking route from `from` to `to` (ground points, y = 0) around water,
## mountains and city walls (through the gate). Straight line if no path.
func route(from: Vector3, to: Vector3) -> PackedVector3Array:
	from = Vector3(from.x, 0, from.z)
	to = Vector3(to.x, 0, to.z)
	var city_a := _city_containing(from)
	var city_b := _city_containing(to)
	var pts := PackedVector3Array([from])
	var a := from
	var b := to
	if city_a and city_a == city_b:
		return city_a.nav().route(from, to)
	var gb := city_b.best_gate(to, from) if city_b else -1
	if city_a:
		var ga := city_a.best_gate(from, city_b.gate_point(gb, 0.0) if city_b else to)
		pts = city_a.nav().route(from, city_a.gate_point(ga, -3.0))
		a = city_a.gate_point(ga, 3.0)
		pts.append(a)
	if city_b:
		b = city_b.gate_point(gb, 3.0)
	var mid := _grid_route(a, b)
	for i in range(1, mid.size()):
		pts.append(mid[i])
	if city_b:
		var inner := city_b.nav().route(city_b.gate_point(gb, -3.0), to)
		pts.append_array(inner)
	elif pts[pts.size() - 1] != to:
		pts.append(to)
	return pts


func _city_containing(p: Vector3) -> CityDef:
	for c in _cities:
		if c.is_inside(p):
			return c
	return null


func _grid_route(a: Vector3, b: Vector3) -> PackedVector3Array:
	var out := PackedVector3Array([a])
	if _line_clear(a, b):
		out.append(b)
		return out
	_ensure_grid()
	var ca := _nearest_open(_cell_of(a))
	var cb := _nearest_open(_cell_of(b))
	if ca.x < 0 or cb.x < 0:
		out.append(b)
		return out
	var cells := _astar.get_id_path(ca, cb)
	if cells.is_empty():
		out.append(b)
		return out
	# String pulling: keep only the corners needed to stay on open ground.
	# Keep only the cells where the path turns, then pull the string.
	var pts: Array[Vector3] = [a]
	for k in cells.size():
		if k > 0 and k < cells.size() - 1 and cells[k] - cells[k - 1] == cells[k + 1] - cells[k]:
			continue
		pts.append(_cell_center(cells[k]))
	pts.append(b)
	var i := 0
	while i < pts.size() - 1:
		# Walk forward while the straight line from pts[i] stays open (linear cost).
		var j := i + 1
		while j + 1 < pts.size() and _line_clear(pts[i], pts[j + 1]):
			j += 1
		if pts[j] != b:
			out.append(pts[j])
		i = j
	out.append(b)
	return out


## Straight walk stays on open ground (checked on the path grid).
func _line_clear(a: Vector3, b: Vector3) -> bool:
	_ensure_grid()
	var d := Vector2(b.x - a.x, b.z - a.z)
	var steps := maxi(1, ceili(d.length() / (CELL * 0.5)))
	for k in steps + 1:
		var p := a.lerp(b, float(k) / steps)
		var c := _cell_of(p)
		if not _astar.is_in_boundsv(c) or _astar.is_point_solid(c):
			return false
	return true


func _cell_of(p: Vector3) -> Vector2i:
	return Vector2i(floori((p.x - bounds.position.x) / CELL), floori((p.z - bounds.position.y) / CELL))


func _cell_center(c: Vector2i) -> Vector3:
	return Vector3(bounds.position.x + (c.x + 0.5) * CELL, 0, bounds.position.y + (c.y + 0.5) * CELL)


func _nearest_open(c: Vector2i) -> Vector2i:
	for r in 8:
		for dy in range(-r, r + 1):
			for dx in range(-r, r + 1):
				if maxi(absi(dx), absi(dy)) != r:
					continue
				var q := c + Vector2i(dx, dy)
				if _astar.is_in_boundsv(q) and not _astar.is_point_solid(q):
					return q
	return Vector2i(-1, -1)


## Nearest point on open, reachable ground (for teleports and spawns).
func nearest_open(pos: Vector3) -> Vector3:
	var city := _city_containing(pos)
	if city:
		return city.nav().nearest_open_point(pos)
	if cell_open(pos) and is_walkable(pos):
		return Vector3(pos.x, 0, pos.z)
	var c := _nearest_open(_cell_of(pos))
	if c.x < 0:
		for r in range(8, 40, 4):
			for k in 16:
				var a := TAU * k / 16.0
				var q := pos + Vector3(cos(a), 0, sin(a)) * r * CELL
				if cell_open(q):
					return _cell_center(_cell_of(q))
		return Vector3(pos.x, 0, pos.z)
	return _cell_center(c)


## Cell is open on the path grid (built on first use).
func cell_open(p: Vector3) -> bool:
	_ensure_grid()
	var c := _cell_of(p)
	return _astar.is_in_boundsv(c) and not _astar.is_point_solid(c)


## Path grid cell of a point and whether a cell is closed (rock, cliff, water, city).
func cell_of(p: Vector3) -> Vector2i:
	return _cell_of(p)


func cell_solid(c: Vector2i) -> bool:
	_ensure_grid()
	return not _astar.is_in_boundsv(c) or _astar.is_point_solid(c)


## Whether rock (a cliff or a mountain flank, not water) lies within `reach` metres.
func rock_within(pos: Vector3, reach: float) -> bool:
	for ring in 2:
		var r := reach * (0.55 + 0.45 * ring)
		for k in 8:
			var a := k * TAU / 8.0 + ring * 0.39
			var s := sample(pos.x + cos(a) * r, pos.z + sin(a) * r)
			if s.y >= 0.5 and s.z < 0.15:
				return true
	return false


func _ensure_grid() -> void:
	if _astar:
		return
	_grid_size = Vector2i(ceili(bounds.size.x / CELL), ceili(bounds.size.y / CELL))
	var key := "%d:%d" % [seed_value, data.get_instance_id()]
	if _grid_cache.has(key):
		var cached: Array = _grid_cache[key]
		_astar = cached[0]
		_ramp_cells = cached[1]
		return
	var state := _load_grid()
	if state.is_empty():
		state = _build_grid()
		_save_grid(state)
	var astar := AStarGrid2D.new()
	astar.region = Rect2i(Vector2i.ZERO, _grid_size)
	astar.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	astar.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	astar.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	astar.update()
	# Weighted A* (cheap steps vs. the distance estimate): far fewer cells
	# searched on long routes; string pulling straightens the result.
	astar.fill_weight_scale_region(astar.region, 0.4)
	for y in _grid_size.y:
		for x in _grid_size.x:
			if state[y * _grid_size.x + x] != 0:
				astar.set_point_solid(Vector2i(x, y), true)
	_astar = astar
	if _grid_cache.size() > 4:
		_grid_cache.clear()
	_grid_cache[key] = [_astar, _ramp_cells]


## Cell states (0 = open) of a fresh grid; places the ramps on the way.
func _build_grid() -> PackedByteArray:
	# Terrain on the corner lattice (worker threads): plateau level and whether
	# the point is blocked. A cell is open when its four corners are open and on
	# one level, or the level edge between them is a ramp.
	var row := _grid_size.x + 1
	var rows := _grid_size.y + 1
	_lattice_rows.clear()
	_lattice_rows.resize(rows)
	var task := WorkerThreadPool.add_group_task(_lattice_row, rows)
	WorkerThreadPool.wait_for_group_task_completion(task)
	var level := PackedFloat32Array()
	level.resize(row * rows)
	var blocked := PackedByteArray()
	blocked.resize(row * rows)
	for y in rows:
		var r: PackedFloat32Array = _lattice_rows[y]
		for x in row:
			level[y * row + x] = r[x * 2]
			blocked[y * row + x] = 1 if r[x * 2 + 1] > 0.5 else 0
	_lattice_rows.clear()
	var cells := _grid_size.x * _grid_size.y
	var state := PackedByteArray() # 0 open, 1 solid, 2 one-level cliff (a ramp would open it)
	state.resize(cells)
	for y in _grid_size.y:
		for x in _grid_size.x:
			state[y * _grid_size.x + x] = _cell_state(level, blocked, x, y)
	for c in _cities:
		var r0 := _cell_of(c.center - Vector3(c.half_size + 1.5, 0, c.half_size + 1.5))
		var r1 := _cell_of(c.center + Vector3(c.half_size + 1.5, 0, c.half_size + 1.5))
		for y in range(maxi(r0.y, 0), mini(r1.y + 1, _grid_size.y)):
			for x in range(maxi(r0.x, 0), mini(r1.x + 1, _grid_size.x)):
				var p := _cell_center(Vector2i(x, y))
				if maxf(absf(p.x - c.center.x), absf(p.z - c.center.z)) < c.half_size + 1.5:
					state[y * _grid_size.x + x] = 1
	_connect_plateaus(state, level, blocked)
	return state


func _cache_path() -> String:
	if cache_dir.is_empty():
		return ""
	var sig := hash([GRID_VERSION, seed_value, JSON.stringify(cfg), _grid_size])
	for c in _cities:
		sig = hash([sig, c.center, c.half_size, c.gates])
	return "%s/grid_%d_%x.bin" % [cache_dir, seed_value, sig & 0x7fffffff]


func _load_grid() -> PackedByteArray:
	var path := _cache_path()
	if path.is_empty() or not FileAccess.file_exists(path):
		return PackedByteArray()
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return PackedByteArray()
	var d: Variant = f.get_var()
	if not d is Dictionary or not (d as Dictionary).has("state"):
		return PackedByteArray()
	var state: PackedByteArray = (d["state"] as PackedByteArray).decompress(_grid_size.x * _grid_size.y, FileAccess.COMPRESSION_ZSTD)
	if state.size() != _grid_size.x * _grid_size.y:
		return PackedByteArray()
	for p: Vector2 in d.get("ramps", PackedVector2Array()):
		_register_ramp(p)
	return state


func _save_grid(state: PackedByteArray) -> void:
	var path := _cache_path()
	if path.is_empty():
		return
	DirAccess.make_dir_recursive_absolute(cache_dir)
	# Drop older caches (other data versions).
	for fname in DirAccess.get_files_at(cache_dir):
		if fname.begins_with("grid_%d_" % seed_value):
			DirAccess.remove_absolute(cache_dir + "/" + fname)
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		return
	f.store_var({"state": state.compress(FileAccess.COMPRESSION_ZSTD), "ramps": _ramp_points})


var _lattice_rows: Array = []
var _lattice_mutex := Mutex.new()


func _lattice_row(y: int) -> void:
	var row := _grid_size.x + 1
	var out := PackedFloat32Array()
	out.resize(row * 2)
	for x in row:
		var e := _eval(bounds.position.x + x * CELL, bounds.position.y + y * CELL)
		out[x * 2] = e.w
		out[x * 2 + 1] = 1.0 if e.y >= 0.5 or e.z >= 0.5 else 0.0
	_lattice_mutex.lock()
	_lattice_rows[y] = out
	_lattice_mutex.unlock()


func _cell_state(level: PackedFloat32Array, blocked: PackedByteArray, x: int, y: int) -> int:
	var row := _grid_size.x + 1
	var k := y * row + x
	if blocked[k] == 1 or blocked[k + 1] == 1 or blocked[k + row] == 1 or blocked[k + row + 1] == 1:
		return 1
	var a := level[k]
	var b := level[k + 1]
	var c := level[k + row]
	var d := level[k + row + 1]
	var lo := minf(minf(floorf(a), floorf(b)), minf(floorf(c), floorf(d)))
	var hi := maxf(maxf(floorf(a), floorf(b)), maxf(floorf(c), floorf(d)))
	if hi == lo:
		return 0
	if hi - lo > 1.0:
		return 1
	# The lower corners must sit at a ramp.
	if (floorf(a) == lo and a - lo < 0.25) or (floorf(b) == lo and b - lo < 0.25) \
			or (floorf(c) == lo and c - lo < 0.25) or (floorf(d) == lo and d - lo < 0.25):
		return 2
	return 0


## Every larger plateau gets a way up: open ground not reachable from the first
## city gets a ramp where one cliff cell separates it from reachable ground,
## level by level; what stays unreachable (small pockets) is closed.
func _connect_plateaus(state: PackedByteArray, level: PackedFloat32Array, blocked: PackedByteArray) -> void:
	if _cities.is_empty():
		return
	var w := _grid_size.x
	var h := _grid_size.y
	var reached := PackedByteArray()
	reached.resize(w * h)
	var first: Array = []
	for c in _cities: # every city's gate is a start (cities on separate plateaus too)
		for gi in c.gates.size():
			var start := _cell_of(c.gate_point(gi, 3.0))
			for dy in range(-2, 3):
				for dx in range(-2, 3):
					first.append(start + Vector2i(dx, dy))
	_flood(state, reached, first)
	var min_size := int(cfg.get("terrain", {}).get("min_plateau_cells", 12))
	var tried := {}
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([seed_value, "ramps"])
	var dirs: Array[Vector2i] = [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1),
		Vector2i(1, 1), Vector2i(-1, 1), Vector2i(1, -1), Vector2i(-1, -1)]
	for pass_i in 12:
		# Label unreachable open regions.
		var comp := PackedInt32Array()
		comp.resize(w * h)
		comp.fill(-1)
		var sizes: Array[int] = []
		for i in w * h:
			if state[i] != 0 or reached[i] == 1 or comp[i] >= 0:
				continue
			var id := sizes.size()
			var n := 0
			var stack: Array[int] = [i]
			comp[i] = id
			while not stack.is_empty():
				var k: int = stack.pop_back()
				n += 1
				var cx := k % w
				var cy := k / w
				for dv: Vector2i in dirs.slice(0, 4):
					var qx := cx + dv.x
					var qy := cy + dv.y
					if qx < 0 or qy < 0 or qx >= w or qy >= h:
						continue
					var q := qy * w + qx
					if state[q] == 0 and reached[q] == 0 and comp[q] < 0:
						comp[q] = id
						stack.append(q)
			sizes.append(n)
		# Cliff cells between reachable ground and a region: candidates.
		var cands: Dictionary = {} # region id -> Array[int] cells
		for i in w * h:
			if state[i] != 2 or tried.has(i):
				continue
			var cx := i % w
			var cy := i / w
			var near_reached := false
			var regions: Array[int] = []
			for dv: Vector2i in dirs:
				var qx := cx + dv.x
				var qy := cy + dv.y
				if qx < 0 or qy < 0 or qx >= w or qy >= h:
					continue
				var q := qy * w + qx
				if reached[q] == 1:
					near_reached = true
				elif comp[q] >= 0 and sizes[comp[q]] >= min_size and not regions.has(comp[q]):
					regions.append(comp[q])
			if near_reached:
				for r in regions:
					if not cands.has(r):
						cands[r] = []
					(cands[r] as Array).append(i)
		if cands.is_empty():
			break
		var seeds: Array = []
		for r: int in cands:
			var list: Array = cands[r]
			var cell: int = list[rng.randi() % list.size()]
			tried[cell] = true
			var centre := _cell_center(Vector2i(cell % w, cell / w))
			_add_ramp(Vector2(centre.x, centre.z), state, level, blocked)
			seeds.append(Vector2i(cell % w, cell / w))
		var starts: Array = []
		for c: Vector2i in seeds:
			for dy in range(-2, 3):
				for dx in range(-2, 3):
					var q := c + Vector2i(dx, dy)
					if q.x >= 0 and q.y >= 0 and q.x < w and q.y < h and state[q.y * w + q.x] == 0:
						for dv: Vector2i in dirs:
							var n2 := q + dv
							if n2.x >= 0 and n2.y >= 0 and n2.x < w and n2.y < h and reached[n2.y * w + n2.x] == 1:
								starts.append(q)
								break
		_flood(state, reached, starts)
	for i in w * h:
		if state[i] == 0 and reached[i] == 0:
			state[i] = 1


func _flood(state: PackedByteArray, reached: PackedByteArray, starts: Array) -> void:
	var w := _grid_size.x
	var h := _grid_size.y
	var stack: Array[int] = []
	for c: Vector2i in starts:
		if c.x < 0 or c.y < 0 or c.x >= w or c.y >= h:
			continue
		var k := c.y * w + c.x
		if state[k] == 0 and reached[k] == 0:
			reached[k] = 1
			stack.append(k)
	while not stack.is_empty():
		var k: int = stack.pop_back()
		var cx := k % w
		var cy := k / w
		if cx > 0 and state[k - 1] == 0 and reached[k - 1] == 0:
			reached[k - 1] = 1
			stack.append(k - 1)
		if cx < w - 1 and state[k + 1] == 0 and reached[k + 1] == 0:
			reached[k + 1] = 1
			stack.append(k + 1)
		if cy > 0 and state[k - w] == 0 and reached[k - w] == 0:
			reached[k - w] = 1
			stack.append(k - w)
		if cy < h - 1 and state[k + w] == 0 and reached[k + w] == 0:
			reached[k + w] = 1
			stack.append(k + w)


## Adds a ramp point: level edges within its radius become walkable slopes.
func _add_ramp(p: Vector2, state: PackedByteArray, level: PackedFloat32Array, blocked: PackedByteArray) -> void:
	_register_ramp(p)
	_open_ramp(p, state, level, blocked)


func _register_ramp(p: Vector2) -> void:
	_ramp_points.append(p)
	var r := _ramp_radius.y
	for cy in range(floori((p.y - r) / RAMP_CELL), floori((p.y + r) / RAMP_CELL) + 1):
		for cx in range(floori((p.x - r) / RAMP_CELL), floori((p.x + r) / RAMP_CELL) + 1):
			var key := Vector2i(cx, cy)
			if not _ramp_cells.has(key):
				_ramp_cells[key] = PackedVector2Array()
			var pts: PackedVector2Array = _ramp_cells[key]
			pts.append(p)
			_ramp_cells[key] = pts


func _open_ramp(p: Vector2, state: PackedByteArray, level: PackedFloat32Array, blocked: PackedByteArray) -> void:
	# Corners well inside the ramp count as ramp edges; recheck the cells around.
	var row := _grid_size.x + 1
	var inner := _ramp_radius.x + 0.5
	var c0 := _cell_of(Vector3(p.x - inner, 0, p.y - inner))
	var c1 := _cell_of(Vector3(p.x + inner, 0, p.y + inner)) + Vector2i.ONE
	for y in range(maxi(c0.y, 0), mini(c1.y + 1, _grid_size.y + 1)):
		for x in range(maxi(c0.x, 0), mini(c1.x + 1, row)):
			var q := Vector2(bounds.position.x + x * CELL, bounds.position.y + y * CELL)
			var k := y * row + x
			if q.distance_to(p) <= inner and level[k] - floorf(level[k]) < 0.25:
				level[k] = floorf(level[k]) + 0.5
	for y in range(maxi(c0.y - 1, 0), mini(c1.y + 1, _grid_size.y)):
		for x in range(maxi(c0.x - 1, 0), mini(c1.x + 1, _grid_size.x)):
			var i := y * _grid_size.x + x
			if state[i] == 2:
				state[i] = _cell_state(level, blocked, x, y)
