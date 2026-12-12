class_name SectorStreamer
extends Node3D
## Loads the sectors around the player and frees far ones. Heavy work (terrain
## sampling, decor placement) runs on worker threads; finished sectors are turned
## into nodes one per frame, so walking across the world doesn't stutter.

signal sector_loaded(s: Vector2i)

## Sectors whose rectangle comes this close to the player are loaded...
const LOAD_DIST := 70.0
## ...and freed once they are this far away.
const UNLOAD_DIST := 115.0
const MAX_TASKS := 2

var world: WorldState
var focus: Node3D
var loaded: Dictionary = {} # Vector2i -> Node3D
var _tasks: Dictionary = {} # Vector2i -> WorkerThreadPool task id
var _results: Dictionary = {} # Vector2i -> computed data
var _mutex := Mutex.new()
var _decor_colors: Dictionary = {}
var _check_left: float = 0.0
## Sectors still getting resource node views: Vector2i -> next uid index.
var _pending_views: Dictionary = {}
## Node views created per frame (each is a few meshes + a collider).
const VIEWS_PER_FRAME := 8


func setup(w: WorldState, player: Node3D) -> void:
	world = w
	focus = player
	_decor_colors = world.data.world.get("decor_colors", {})


## Loads the sectors around `pos` right away (start, teleport, respawn).
func load_around_now(pos: Vector3) -> void:
	# Compute the missing sectors in parallel, then build them.
	for s in _wanted(pos):
		_mutex.lock()
		var ready := _results.has(s)
		_mutex.unlock()
		if not loaded.has(s) and not _tasks.has(s) and not ready:
			_start(s)
	for s in _wanted(pos):
		if loaded.has(s):
			continue
		if _tasks.has(s):
			WorkerThreadPool.wait_for_task_completion(_tasks[s])
			_tasks.erase(s)
		var data: Dictionary = _take_result(s)
		if data.is_empty():
			data = SectorBuilder.compute(world.map, world.zones, s, _decor_colors, world.seed_value, SectorBuilder.chunk_extras(world, s))
		_add(s, data)
	_add_pending_views(1 << 30)


func _process(delta: float) -> void:
	var p0 := Perf.now()
	_timed_process(delta)
	Perf.add("sektory", p0)


func _timed_process(delta: float) -> void:
	if world == null or world.map == null or focus == null:
		return
	_add_pending_views(VIEWS_PER_FRAME)
	# Finished tasks: build at most one sector per frame.
	for s: Vector2i in _tasks.keys():
		if WorkerThreadPool.is_task_completed(_tasks[s]):
			WorkerThreadPool.wait_for_task_completion(_tasks[s])
			_tasks.erase(s)
			var data := _take_result(s)
			if not data.is_empty() and _is_near(s, focus.global_position, UNLOAD_DIST):
				_add(s, data)
				break
	_check_left -= delta
	if _check_left > 0.0:
		return
	_check_left = 0.25
	var pos := focus.global_position
	for s in _wanted(pos):
		if not loaded.has(s) and not _tasks.has(s) and _tasks.size() < MAX_TASKS:
			_start(s)
	for s: Vector2i in loaded.keys():
		if not _is_near(s, pos, UNLOAD_DIST):
			(loaded[s] as Node3D).queue_free()
			loaded.erase(s)
			_pending_views.erase(s)


func _wanted(pos: Vector3) -> Array[Vector2i]:
	var out: Array[Vector2i] = []
	var c := world.map.chunk_at(pos)
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var s := c + Vector2i(dx, dy)
			if s.x < 0 or s.y < 0 or s.x >= world.map.chunks.x or s.y >= world.map.chunks.y:
				continue
			if _is_near(s, pos, LOAD_DIST):
				out.append(s)
	out.sort_custom(func(a: Vector2i, b: Vector2i) -> bool:
		return world.map.chunk_rect(a).get_center().distance_to(Vector2(pos.x, pos.z)) \
			< world.map.chunk_rect(b).get_center().distance_to(Vector2(pos.x, pos.z)))
	return out


func _is_near(s: Vector2i, pos: Vector3, dist: float) -> bool:
	var r := world.map.chunk_rect(s)
	var p := Vector2(pos.x, pos.z)
	var q := Vector2(clampf(p.x, r.position.x, r.end.x), clampf(p.y, r.position.y, r.end.y))
	return p.distance_to(q) <= dist


func _start(s: Vector2i) -> void:
	var map := world.map
	var zones := world.zones
	var colors := _decor_colors
	var seed_value := world.seed_value
	var extras := SectorBuilder.chunk_extras(world, s)
	_tasks[s] = WorkerThreadPool.add_task(func() -> void:
		var data := SectorBuilder.compute(map, zones, s, colors, seed_value, extras)
		_mutex.lock()
		_results[s] = data
		_mutex.unlock())


func _take_result(s: Vector2i) -> Dictionary:
	_mutex.lock()
	var data: Dictionary = _results.get(s, {})
	_results.erase(s)
	_mutex.unlock()
	return data


func _add(s: Vector2i, data: Dictionary) -> void:
	if loaded.has(s):
		return
	var node := SectorBuilder.build(data, world, _decor_colors)
	add_child(node)
	loaded[s] = node
	_pending_views[s] = 0
	sector_loaded.emit(s)


## Adds up to `budget` resource node views to loaded sectors (nearest first).
func _add_pending_views(budget: int) -> void:
	if _pending_views.is_empty():
		return
	var pos := focus.global_position if focus else Vector3.ZERO
	var order: Array = _pending_views.keys()
	order.sort_custom(func(a: Vector2i, b: Vector2i) -> bool:
		return world.map.chunk_rect(a).get_center().distance_to(Vector2(pos.x, pos.z)) \
			< world.map.chunk_rect(b).get_center().distance_to(Vector2(pos.x, pos.z)))
	for s: Vector2i in order:
		if budget <= 0:
			return
		var uids: PackedStringArray = world.chunk_nodes.get(s, PackedStringArray())
		var from: int = _pending_views[s]
		var next := SectorBuilder.add_node_views(loaded[s], world, uids, from, budget)
		budget -= next - from
		if next >= uids.size():
			_pending_views.erase(s)
		else:
			_pending_views[s] = next


func _exit_tree() -> void:
	for s: Vector2i in _tasks:
		WorkerThreadPool.wait_for_task_completion(_tasks[s])
	_tasks.clear()
