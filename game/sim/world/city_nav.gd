class_name CityNav
extends RefCounted
## Walkable ground inside a city's walls: a 1 m grid with built lots and the wall
## ring blocked. Routes are A* paths shortened by line of sight; results are cached.

const CELL := 1.0
## Clearance kept around buildings (metres).
const MARGIN := 0.45
const CACHE_MAX := 600

var city: CityDef
var size: int = 0
var origin := Vector2.ZERO
var blocked := PackedByteArray()
var _cache: Dictionary = {}


func _init(c: CityDef) -> void:
	city = c
	size = maxi(2, int(ceil(c.half_size * 2.0 / CELL)))
	origin = Vector2(c.center.x - c.half_size, c.center.z - c.half_size)
	rebuild()


## Recomputes blocked cells (after a lot gets built).
func rebuild() -> void:
	blocked.resize(size * size)
	blocked.fill(0)
	_cache.clear()
	var rects: Array[Rect2] = []
	for lot in city.lots:
		if city.lot_built(lot):
			var r: Rect2 = lot["rect"]
			rects.append(Rect2(r.position + Vector2(city.center.x, city.center.z), r.size).grow(MARGIN))
	var wall := city.half_size - 1.0
	var gap := city.gate_width / 2.0 - 0.5
	for y in size:
		for x in size:
			var p := _cell_center(Vector2i(x, y))
			var lx := p.x - city.center.x
			var lz := p.y - city.center.z
			var solid := false
			if absf(lx) > wall or absf(lz) > wall:
				solid = true
				for g in city.gates:
					var along := lx - g.x if absf(g.x) < absf(g.z) else lz - g.z
					if absf(along) < gap and Vector2(lx - g.x, lz - g.z).length() < city.half_size:
						solid = false
			if not solid:
				for r in rects:
					if r.position.x < p.x and p.x < r.end.x and r.position.y < p.y and p.y < r.end.y:
						solid = true
						break
			blocked[y * size + x] = 1 if solid else 0


func is_blocked(p: Vector3) -> bool:
	var c := _cell_of(Vector2(p.x, p.z))
	if c.x < 0 or c.y < 0 or c.x >= size or c.y >= size:
		return false
	return blocked[c.y * size + c.x] == 1


## `p` (flat) if it is walkable, else the centre of the closest open cell.
func nearest_open_point(p: Vector3) -> Vector3:
	if not is_blocked(p):
		return Vector3(p.x, 0, p.z)
	return _point(_nearest_open(_cell_of(Vector2(p.x, p.z))))


## Ground route from `from` to `to` (both inside the walls), avoiding buildings.
func route(from: Vector3, to: Vector3) -> PackedVector3Array:
	from = Vector3(from.x, 0, from.z)
	to = Vector3(to.x, 0, to.z)
	if line_clear(from, to):
		return PackedVector3Array([from, to])
	var a := _nearest_open(_cell_of(Vector2(from.x, from.z)))
	var b := _nearest_open(_cell_of(Vector2(to.x, to.z)))
	var key := a.y * size * size * size + a.x * size * size + b.y * size + b.x
	var mid: PackedVector3Array
	if _cache.has(key):
		mid = _cache[key]
	else:
		mid = _smooth(_astar(a, b))
		if _cache.size() >= CACHE_MAX:
			_cache.clear()
		_cache[key] = mid
	var full := PackedVector3Array([from])
	full.append_array(mid)
	full.append(to)
	return _smooth(full)


## True when the straight walk from `a` to `b` touches no blocked cell.
func line_clear(a: Vector3, b: Vector3) -> bool:
	var d := Vector2(b.x - a.x, b.z - a.z)
	var steps := maxi(1, int(d.length() / (CELL * 0.25)))
	for i in steps + 1:
		var p := Vector2(a.x, a.z) + d * (float(i) / steps)
		var c := _cell_of(p)
		if c.x < 0 or c.y < 0 or c.x >= size or c.y >= size:
			continue
		if blocked[c.y * size + c.x] == 1:
			return false
	return true


func _cell_of(p: Vector2) -> Vector2i:
	return Vector2i(floori((p.x - origin.x) / CELL), floori((p.y - origin.y) / CELL))


func _cell_center(c: Vector2i) -> Vector2:
	return origin + (Vector2(c) + Vector2(0.5, 0.5)) * CELL


func _point(c: Vector2i) -> Vector3:
	var p := _cell_center(c)
	return Vector3(p.x, 0, p.y)


func _open(c: Vector2i) -> bool:
	return c.x >= 0 and c.y >= 0 and c.x < size and c.y < size and blocked[c.y * size + c.x] == 0


func _nearest_open(c: Vector2i) -> Vector2i:
	c = c.clamp(Vector2i.ZERO, Vector2i(size - 1, size - 1))
	if _open(c):
		return c
	for r in range(1, size):
		for dy in range(-r, r + 1):
			for dx in range(-r, r + 1):
				if maxi(absi(dx), absi(dy)) == r and _open(c + Vector2i(dx, dy)):
					return c + Vector2i(dx, dy)
	return c


const _DIRS: Array[Vector2i] = [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1),
	Vector2i(1, 1), Vector2i(-1, 1), Vector2i(1, -1), Vector2i(-1, -1)]


## 8-connected A* (no corner cutting). Returns cell centres from a to b (empty: no path).
func _astar(a: Vector2i, b: Vector2i) -> PackedVector3Array:
	var n := size * size
	var g := PackedFloat32Array()
	g.resize(n)
	g.fill(INF)
	var came := PackedInt32Array()
	came.resize(n)
	came.fill(-1)
	var closed := PackedByteArray()
	closed.resize(n)
	var start := a.y * size + a.x
	var goal := b.y * size + b.x
	g[start] = 0.0
	# Binary heap of [f, index].
	var heap_f := PackedFloat32Array([0.0])
	var heap_i := PackedInt32Array([start])
	while heap_i.size() > 0:
		var cur := heap_i[0]
		_pop(heap_f, heap_i)
		if closed[cur] == 1:
			continue
		if cur == goal:
			break
		closed[cur] = 1
		var cx := cur % size
		var cy := cur / size
		for dv in _DIRS:
			var nx := cx + dv.x
			var ny := cy + dv.y
			if nx < 0 or ny < 0 or nx >= size or ny >= size:
				continue
			var ni := ny * size + nx
			if blocked[ni] == 1 or closed[ni] == 1:
				continue
			if dv.x != 0 and dv.y != 0 and (blocked[cy * size + nx] == 1 or blocked[ny * size + cx] == 1):
				continue
			var ng := g[cur] + (1.4142 if dv.x != 0 and dv.y != 0 else 1.0)
			if ng < g[ni]:
				g[ni] = ng
				came[ni] = cur
				var hx := absi(nx - b.x)
				var hy := absi(ny - b.y)
				_push(heap_f, heap_i, ng + maxi(hx, hy) + 0.4142 * mini(hx, hy), ni)
	var out := PackedVector3Array()
	if came[goal] == -1 and goal != start:
		return out
	var c := goal
	while c != -1:
		out.append(_point(Vector2i(c % size, c / size)))
		c = came[c]
	out.reverse()
	return out


## String pulling: keeps a point only when the line past it is blocked.
func _smooth(pts: PackedVector3Array) -> PackedVector3Array:
	if pts.size() <= 2:
		return pts
	var out := PackedVector3Array([pts[0]])
	var anchor := 0
	var i := 2
	while i < pts.size():
		if not line_clear(pts[anchor], pts[i]):
			out.append(pts[i - 1])
			anchor = i - 1
		i += 1
	out.append(pts[pts.size() - 1])
	return out


static func _push(hf: PackedFloat32Array, hi: PackedInt32Array, f: float, idx: int) -> void:
	hf.append(f)
	hi.append(idx)
	var k := hf.size() - 1
	while k > 0:
		var p := (k - 1) / 2
		if hf[p] <= hf[k]:
			break
		var tf := hf[p]
		hf[p] = hf[k]
		hf[k] = tf
		var ti := hi[p]
		hi[p] = hi[k]
		hi[k] = ti
		k = p


static func _pop(hf: PackedFloat32Array, hi: PackedInt32Array) -> void:
	var last := hf.size() - 1
	hf[0] = hf[last]
	hi[0] = hi[last]
	hf.resize(last)
	hi.resize(last)
	var k := 0
	while true:
		var l := k * 2 + 1
		var r := l + 1
		var m := k
		if l < last and hf[l] < hf[m]:
			m = l
		if r < last and hf[r] < hf[m]:
			m = r
		if m == k:
			break
		var tf := hf[m]
		hf[m] = hf[k]
		hf[k] = tf
		var ti := hi[m]
		hi[m] = hi[k]
		hi[k] = ti
		k = m
