class_name Agent
extends RefCounted
## State of one simulated player. Decisions live in AgentPopulation; this class is
## data + helpers (position along the current route, save/load, activity log).

const LOG_SIZE := 10

var id: StringName
var display_name: String = ""
var profession: StringName
var kind: StringName # gather | craft | hunt | haul (merchant)
var node_shape: StringName # gatherers: tree | rock | ore
var tool_type: StringName # gatherers: axe | pickaxe
var station: StringName # crafters
var tier: int = 1 # highest tier the agent can gather / craft
## Gatherers: tier chosen at the last market visit (best silver per hour; 0 = highest possible).
var gather_pick: int = 0
var city: StringName
## One of the player's own (inactive) characters: no market account, gathers and
## stores into the player's town storage. Its inventory is the character's bag.
var owned: bool = false
## Personal spot around buildings (so agents don't stand inside each other).
var spot: Vector3 = Vector3.ZERO
var wallet := Wallet.new()
var inventory: Inventory
## Believed fair price per item (silver); learned from trading.
var beliefs: Dictionary[StringName, float] = {}
## Own open orders in the home market (runtime references).
var orders: Dictionary[int, MarketOrder] = {}
var tool_uses: int = 0
var online: bool = true
var session_end: float = 0.0
var last_upkeep_day: int = 0
var plan_recipe: StringName = &""

# Current task (ends at busy_until).
var task: StringName = &"idle"
var task_info: String = ""
var task_amount: int = 0
var busy_until: float = 0.0
## False while offline or on an abstract (off-screen) trip.
var in_world: bool = true
var route := PackedVector3Array()
var route_start: float = 0.0
var route_end: float = 0.0
var position: Vector3 = Vector3.ZERO

var stats: Dictionary = {"earned": 0, "spent": 0, "gathered": 0, "crafted": 0, "trips": 0}
var log_lines: Array[String] = []


func _init(game_data: GameData, slots: int, capacity: float) -> void:
	inventory = Inventory.new(game_data, slots, capacity)


## Position at time `t`, interpolated along the current route while walking.
func position_at(t: float) -> Vector3:
	if route.size() < 2 or t >= route_end:
		return position
	if t <= route_start:
		return route[0]
	var total := route_length()
	var dist := total * (t - route_start) / maxf(0.001, route_end - route_start)
	for i in route.size() - 1:
		var seg := route[i].distance_to(route[i + 1])
		if dist <= seg:
			return route[i].lerp(route[i + 1], dist / maxf(0.001, seg))
		dist -= seg
	return route[-1]


## Direction of movement at `t` (zero when standing).
func heading_at(t: float) -> Vector3:
	if route.size() < 2 or t >= route_end or t < route_start:
		return Vector3.ZERO
	var a := position_at(t)
	var b := position_at(minf(t + 0.25, route_end))
	return (b - a).normalized() if a.distance_to(b) > 0.001 else Vector3.ZERO


func route_length() -> float:
	var total := 0.0
	for i in route.size() - 1:
		total += route[i].distance_to(route[i + 1])
	return total


func is_walking(t: float) -> bool:
	return task == &"travel" and t < route_end


func add_log(t: float, text: String) -> void:
	var day := floori(t / 86400.0)
	var secs := fposmod(t, 86400.0)
	log_lines.append("d%d %02d:%02d %s" % [day, floori(secs / 3600.0), floori(fmod(secs, 3600.0) / 60.0), text])
	while log_lines.size() > LOG_SIZE:
		log_lines.pop_front()


func to_dict() -> Dictionary:
	var b := {}
	for k: StringName in beliefs:
		b[String(k)] = snappedf(beliefs[k], 0.01)
	var route_arr := []
	for p in route:
		route_arr.append([snappedf(p.x, 0.01), snappedf(p.z, 0.01)])
	return {
		"id": String(id), "owned": owned, "name": display_name, "profession": String(profession), "tier": tier,
		"city": String(city), "spot": [spot.x, spot.z], "silver": wallet.silver,
		"inventory": inventory.to_dict(), "beliefs": b, "orders": orders.keys(),
		"tool_uses": tool_uses, "online": online, "session_end": session_end,
		"last_upkeep_day": last_upkeep_day, "plan": String(plan_recipe),
		"task": String(task), "task_info": task_info, "task_amount": task_amount,
		"busy_until": busy_until, "in_world": in_world, "route": route_arr,
		"route_start": route_start, "route_end": route_end, "pos": [position.x, position.z],
		"stats": stats.duplicate(), "log": log_lines.duplicate(),
	}


## Restores saved state. Profession details (kind, station...) are set by the caller
## from data before this. Order references are resolved through `book`.
func load_dict(d: Dictionary, book: OrderBook) -> void:
	display_name = str(d.get("name", display_name))
	tier = clampi(int(d.get("tier", tier)), 1, GameData.MAX_TIER)
	var sp: Array = d.get("spot", [0, 0])
	spot = Vector3(float(sp[0]), 0, float(sp[1]))
	wallet.silver = int(d.get("silver", 0))
	inventory.load_dict(d.get("inventory", {}))
	var b: Dictionary = d.get("beliefs", {})
	for k: String in b:
		beliefs[StringName(k)] = float(b[k])
	orders.clear()
	for oid: Variant in d.get("orders", []):
		var o := book.get_order(int(oid)) if book else null
		if o and o.owner == id:
			orders[o.id] = o
	tool_uses = int(d.get("tool_uses", 0))
	online = bool(d.get("online", true))
	session_end = float(d.get("session_end", 0.0))
	last_upkeep_day = int(d.get("last_upkeep_day", 0))
	plan_recipe = StringName(str(d.get("plan", "")))
	task = StringName(str(d.get("task", "idle")))
	task_info = str(d.get("task_info", ""))
	task_amount = int(d.get("task_amount", 0))
	busy_until = float(d.get("busy_until", 0.0))
	in_world = bool(d.get("in_world", true))
	route = PackedVector3Array()
	for p: Array in d.get("route", []):
		route.append(Vector3(float(p[0]), 0, float(p[1])))
	route_start = float(d.get("route_start", 0.0))
	route_end = float(d.get("route_end", 0.0))
	var pos: Array = d.get("pos", [0, 0])
	position = Vector3(float(pos[0]), 0, float(pos[1]))
	var st: Dictionary = d.get("stats", {})
	for k: String in st:
		stats[k] = int(st[k])
	log_lines.assign(d.get("log", []))
