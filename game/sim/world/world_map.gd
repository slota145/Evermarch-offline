class_name WorldMap
extends RefCounted
## The open world (data/world.json): a grid of sectors, each with a biome; terrain
## heights (gentle hills), impassable mountains and water, roads, and a coarse
## walkability grid with path finding. Pure logic, deterministic from the world
## seed: the simulation uses it for movement and placement, the 3D layer for the
## terrain it draws. The simulation itself stays flat (y = 0); views add height.

const WATER_LEVEL := -0.35
## Path grid cell (metres).
const CELL := 4.0

var data: GameData
var cfg: Dictionary
var sector_size: float = 80.0
var sectors := Vector2i(8, 8)
## World rectangle on the ground (x, z): origin = north-west corner.
var bounds := Rect2(-320, -320, 640, 640)
var seed_value: int = 1

var _letters: PackedStringArray = []
var _biomes: Dictionary = {} # letter -> biome dictionary
var _params: Array[Vector3] = [] # per sector: (hills, mountains, water)
var _hills := FastNoiseLite.new()
var _detail := FastNoiseLite.new()
var _ridge := FastNoiseLite.new()
var _water := FastNoiseLite.new()
var _jitter := FastNoiseLite.new()
var _jitter_amount: float = 10.0
var _mountain_height: float = 11.0
var _cities: Array[CityDef] = []
var _roads: Array[PackedVector2Array] = []
var _road_boxes: Array[Rect2] = []
const ROAD_REACH := 20.0
var _astar: AStarGrid2D
var _grid_size := Vector2i.ZERO
## Path grids depend only on the data and the seed: shared between WorldMaps.
static var _grid_cache: Dictionary = {}


func _init(game_data: GameData, world_seed: int = 1) -> void:
	data = game_data
	seed_value = world_seed
	cfg = data.world
	sector_size = float(cfg.get("sector_size", 80.0))
	var s: Array = cfg.get("sectors", [8, 8])
	sectors = Vector2i(int(s[0]), int(s[1]))
	var w := sectors.x * sector_size
	var h := sectors.y * sector_size
	bounds = Rect2(-w / 2.0, -h / 2.0, w, h)
	for row: String in cfg.get("map", []):
		_letters.append(row)
	_biomes = cfg.get("biomes", {})
	for sy in sectors.y:
		for sx in sectors.x:
			var b := biome_of_sector(Vector2i(sx, sy))
			_params.append(Vector3(float(b.get("hills", 1.0)), float(b.get("mountains", 0.0)), float(b.get("water", 0.0))))
	var nz: Dictionary = cfg.get("noise", {})
	_setup_noise(_hills, 1, float(nz.get("hills_frequency", 0.011)), FastNoiseLite.FRACTAL_FBM)
	_setup_noise(_detail, 2, 0.05, FastNoiseLite.FRACTAL_NONE)
	_setup_noise(_ridge, 3, float(nz.get("ridge_frequency", 0.009)), FastNoiseLite.FRACTAL_RIDGED)
	_setup_noise(_water, 4, float(nz.get("water_frequency", 0.013)), FastNoiseLite.FRACTAL_FBM)
	_setup_noise(_jitter, 5, 0.025, FastNoiseLite.FRACTAL_FBM)
	_jitter_amount = float(nz.get("border_jitter", 10.0))
	_mountain_height = float(nz.get("mountain_height", 11.0))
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


func _setup_noise(n: FastNoiseLite, salt: int, freq: float, fractal: FastNoiseLite.FractalType) -> void:
	n.seed = hash([seed_value, salt])
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = freq
	n.fractal_type = fractal
	n.fractal_octaves = 3


func is_valid() -> bool:
	return not _letters.is_empty()


# --- sectors and biomes -------------------------------------------------------

func sector_at(pos: Vector3) -> Vector2i:
	return Vector2i(clampi(floori((pos.x - bounds.position.x) / sector_size), 0, sectors.x - 1),
		clampi(floori((pos.z - bounds.position.y) / sector_size), 0, sectors.y - 1))


## Ground rectangle (x, z) of a sector.
func sector_rect(s: Vector2i) -> Rect2:
	return Rect2(bounds.position + Vector2(s) * sector_size, Vector2(sector_size, sector_size))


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


## Biome at a ground point (sector borders are wavy, not straight lines).
func biome_at(pos: Vector3) -> Dictionary:
	var jx := _jitter.get_noise_2d(pos.x, pos.z) * _jitter_amount
	var jz := _jitter.get_noise_2d(pos.z + 913.0, pos.x - 271.0) * _jitter_amount
	return biome_of_sector(sector_at(Vector3(pos.x + jx, 0, pos.z + jz)))


func biome_id_at(pos: Vector3) -> String:
	return str(biome_at(pos).get("id", ""))


## Name key of a biome id ("BIOME_FOREST").
static func biome_key(id: String) -> String:
	return "BIOME_" + id.to_upper()


# --- terrain ------------------------------------------------------------------

## Terrain at (x, z): Vector3(height, mountain 0–1, water 0–1).
func sample(x: float, z: float) -> Vector3:
	var p := _blend_params(x, z)
	var flat := _flatten(x, z) # 0 = keep flat (cities), 1 = free
	var clear := _road_clear(x, z) # 0 = road, 1 = free
	var h := (_hills.get_noise_2d(x, z) * 0.5 + 0.5) * p.x + _detail.get_noise_2d(x, z) * 0.15 * p.x
	h *= flat
	var m := 0.0
	if p.y > 0.0:
		var r := _ridge.get_noise_2d(x, z) * 0.5 + 0.5
		m = clampf((r - (1.0 - p.y)) / 0.28, 0.0, 1.0)
	var e := _edge_distance(x, z)
	var rim: Array = cfg.get("edge_mountains", [6, 20])
	m = maxf(m, 1.0 - smoothstep(float(rim[0]), float(rim[1]), e))
	var wt := 0.0
	if p.z > 0.0:
		var wv := _water.get_noise_2d(x, z) * 0.5 + 0.5
		wt = clampf((wv - (1.0 - p.z)) / 0.08, 0.0, 1.0)
	m *= flat * clear
	wt *= flat * clear
	h += m * m * (3.0 - 2.0 * m) * _mountain_height
	h = lerpf(h, WATER_LEVEL - 1.2, wt)
	return Vector3(h, m, wt)


## Small-scale variation (-1..1) for ground colour patches.
func patch_noise(x: float, z: float) -> float:
	return _detail.get_noise_2d(x * 0.6, z * 0.6)


func height_at(x: float, z: float) -> float:
	return sample(x, z).x


## Whether a ground point can be walked on (not mountain, not water, inside the world).
func is_walkable(pos: Vector3) -> bool:
	if not bounds.has_point(Vector2(pos.x, pos.z)):
		return false
	var s := sample(pos.x, pos.z)
	return s.y < 0.5 and s.z < 0.5


func is_water(x: float, z: float) -> bool:
	return sample(x, z).z >= 0.5


## Terrain parameters blended between sector centres (smooth hills across borders).
func _blend_params(x: float, z: float) -> Vector3:
	var fx := (x - bounds.position.x) / sector_size - 0.5
	var fz := (z - bounds.position.y) / sector_size - 0.5
	var x0 := floori(fx)
	var z0 := floori(fz)
	var tx := fx - x0
	var tz := fz - z0
	var a := _param(x0, z0).lerp(_param(x0 + 1, z0), tx)
	var b := _param(x0, z0 + 1).lerp(_param(x0 + 1, z0 + 1), tx)
	return a.lerp(b, tz)


func _param(sx: int, sz: int) -> Vector3:
	sx = clampi(sx, 0, sectors.x - 1)
	sz = clampi(sz, 0, sectors.y - 1)
	return _params[sz * sectors.x + sx]


func _flatten(x: float, z: float) -> float:
	var r: Array = cfg.get("city_flat_radius", [6, 34])
	var f := 1.0
	for c in _cities:
		var d := maxf(absf(x - c.center.x), absf(z - c.center.z)) - c.half_size
		f = minf(f, smoothstep(float(r[0]), float(r[1]), d))
	return f


func _road_clear(x: float, z: float) -> float:
	var r: Array = cfg.get("road_clear_radius", [3, 9])
	return smoothstep(float(r[0]), float(r[1]), road_distance(Vector2(x, z)))


## Distance (metres) to the nearest road (INF beyond ROAD_REACH).
func road_distance(p: Vector2) -> float:
	var best := INF
	for li in _roads.size():
		if not _road_boxes[li].has_point(p):
			continue
		var line := _roads[li]
		for i in line.size() - 1:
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
		pts.append(to)
		return pts
	if city_a:
		pts.append(_gate(city_a, -3.0))
		a = _gate(city_a, 3.0)
		pts.append(a)
	if city_b:
		b = _gate(city_b, 3.0)
	var mid := _grid_route(a, b)
	for i in range(1, mid.size()):
		pts.append(mid[i])
	if city_b:
		pts.append(_gate(city_b, -3.0))
		pts.append(to)
	elif pts[pts.size() - 1] != to:
		pts.append(to)
	return pts


func _city_containing(p: Vector3) -> CityDef:
	for c in _cities:
		if c.is_inside(p):
			return c
	return null


## Gate point just inside (`offset` < 0) or outside (> 0) the wall.
func _gate(c: CityDef, offset: float) -> Vector3:
	return c.center + c.gate * ((c.half_size + offset) / maxf(1.0, c.gate.length()))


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
	var pts: Array[Vector3] = [a]
	for c in cells:
		pts.append(_cell_center(c))
	pts.append(b)
	var i := 0
	while i < pts.size() - 1:
		var j := pts.size() - 1
		while j > i + 1 and not _line_clear(pts[i], pts[j]):
			j -= 1
		if j > i:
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


func _ensure_grid() -> void:
	if _astar:
		return
	_grid_size = Vector2i(ceili(bounds.size.x / CELL), ceili(bounds.size.y / CELL))
	var key := "%d:%d" % [seed_value, data.get_instance_id()]
	if _grid_cache.has(key):
		_astar = _grid_cache[key]
		return
	_astar = AStarGrid2D.new()
	_astar.region = Rect2i(Vector2i.ZERO, _grid_size)
	_astar.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	_astar.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	_astar.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	_astar.update()
	# Corner lattice: a cell is open only if its centre and all four corners are.
	var corners := PackedByteArray()
	corners.resize((_grid_size.x + 1) * (_grid_size.y + 1))
	for y in _grid_size.y + 1:
		for x in _grid_size.x + 1:
			var s := sample(bounds.position.x + x * CELL, bounds.position.y + y * CELL)
			corners[y * (_grid_size.x + 1) + x] = 1 if s.y >= 0.5 or s.z >= 0.5 else 0
	var row := _grid_size.x + 1
	for y in _grid_size.y:
		for x in _grid_size.x:
			var p := _cell_center(Vector2i(x, y))
			var solid := corners[y * row + x] == 1 or corners[y * row + x + 1] == 1 \
				or corners[(y + 1) * row + x] == 1 or corners[(y + 1) * row + x + 1] == 1
			if not solid:
				var s := sample(p.x, p.z)
				solid = s.y >= 0.5 or s.z >= 0.5
			if not solid:
				for c in _cities:
					if maxf(absf(p.x - c.center.x), absf(p.z - c.center.z)) < c.half_size + 1.5:
						solid = true
			if solid:
				_astar.set_point_solid(Vector2i(x, y), true)
	_close_pockets()
	if _grid_cache.size() > 4:
		_grid_cache.clear()
	_grid_cache[key] = _astar


## Open cells not connected to the first city become solid (no stranded pockets).
func _close_pockets() -> void:
	if _cities.is_empty():
		return
	var start := _nearest_open(_cell_of(_gate(_cities[0], 3.0)))
	if start.x < 0:
		return
	var seen := PackedByteArray()
	seen.resize(_grid_size.x * _grid_size.y)
	var stack: Array[Vector2i] = [start]
	seen[start.y * _grid_size.x + start.x] = 1
	while not stack.is_empty():
		var c: Vector2i = stack.pop_back()
		for d: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var q := c + d
			if q.x < 0 or q.y < 0 or q.x >= _grid_size.x or q.y >= _grid_size.y:
				continue
			var k := q.y * _grid_size.x + q.x
			if seen[k] == 0 and not _astar.is_point_solid(q):
				seen[k] = 1
				stack.append(q)
	for y in _grid_size.y:
		for x in _grid_size.x:
			if seen[y * _grid_size.x + x] == 0:
				_astar.set_point_solid(Vector2i(x, y), true)
