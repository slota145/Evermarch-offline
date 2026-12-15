class_name AgentPopulation
extends RefCounted
## All simulated players of a world and their decisions (data: agents.json).
##
## Event-driven: every agent has one task that ends at `busy_until`; when it ends,
## its effect is applied and the next task is chosen. Two levels of detail:
## - detailed: gatherers walk to real resource nodes and deplete them (the player
##   sees and competes with them);
## - abstract: during fast-forward (time skip, offline catch-up, world warm-up)
##   a whole gathering trip is one event with a statistically computed result.
## Agents trade through the same market API as the player (real silver and goods).
##
## Professions:
## - gatherers (woodcutter, quarrier, miner): gather raw resources, sell them,
##   buy replacement tools (agent tools wear out);
## - crafters (sawyer, mason, smelter, toolsmith): pick the most profitable recipe
##   by their price beliefs, buy inputs, craft at their station, sell the results.
## Online sessions alternate with offline time, like real players.
##
## - hunters and bandits (kind "hunt"): patrol monster camps (bandits: lawless
##   zones, where they also rob people when PK allows), sell the loot.
## Fights themselves are run by AgentFighters (begin_fight / end_fight).
##
## Also runs the player's inactive characters (owned agents: gather and store, no
## trading) and the party of the active character (members follow the leader and
## gather nodes next to them when the leader stands still).

signal party_changed
## Something happened to a party member (toast): key with one %s for the name.
signal party_event(text_key: String, member_name: String)

const CATCH_UP_GUARD := 20000
## Session end of owned agents (they never log out). JSON-safe "infinity".
const NEVER := 1.0e15

var data: GameData
var agents: Array[Agent] = []
var by_id: Dictionary[StringName, Agent] = {}
var enabled: bool = true
var rng := RandomNumberGenerator.new()
## Counters since the world started (dev view).
var totals: Dictionary = {"upkeep": 0, "wages": 0, "tools_broken": 0, "gathered": 0, "crafted": 0, "hauled": 0, "careers": 0}

var _nodes: Dictionary[String, ResourceNodeState]
var _markets: Dictionary[StringName, CityMarket]
var _cfg: Dictionary
var _reserved: Dictionary[String, StringName] = {}
var _professions: Dictionary[StringName, Dictionary] = {}
var _detailed: bool = true

# Party of the active player character.
var party: Array[StringName] = []
var party_pay: Dictionary[StringName, int] = {} # silver per hour
var party_paid_until: Dictionary[StringName, float] = {}
## Agent id -> time until which it refuses new invitations.
var refusals: Dictionary[StringName, float] = {}
## Pays party wages (the player's account; set by WorldState).
var player_wallet: Wallet
## Guilds (set by the world): guildmates of the player join the party cheaper.
var guilds: GuildRegistry
var leader_pos: Vector3 = Vector3.ZERO
var _leader_moved_at: float = -1.0e9
var _party_cfg: Dictionary = {}
## Danger zones (set by WorldState; null in bare tests).
var zones: ZoneMap
## Open world terrain (routes around water and mountains); null = straight lines.
var map: WorldMap
## Wild monster camps (WorldGen); hunters use those near their city.
var wild_camps: Array[Dictionary] = []
var _camp_cache: Dictionary = {} # city -> Array[Dictionary]
var _reach: Dictionary = {} # city -> {node id: metres} (see gather_reach)
var _reach_nodes: int = -1
var _career_cache: Dictionary = {}
var _plan_cache: Dictionary = {}
var _hunt_cfg: Dictionary = {}


func _init(game_data: GameData, nodes: Dictionary[String, ResourceNodeState], markets: Dictionary[StringName, CityMarket], seed_value: int) -> void:
	data = game_data
	_nodes = nodes
	_markets = markets
	_cfg = game_data.agents
	rng.seed = hash([seed_value, "agents"])
	for p: Dictionary in _cfg.get("professions", []):
		_professions[StringName(str(p["id"]))] = p
	_party_cfg = _cfg.get("party", {})
	_hunt_cfg = _cfg.get("hunt", {})


# --- Creation -----------------------------------------------------------------

## Creates the starting population of every city (deterministic from the seed).
func populate(t: float) -> void:
	for a in agents.duplicate():
		if not a.owned:
			agents.erase(a)
			by_id.erase(a.id)
	var names: Array = _cfg.get("names", [])
	var n := 0
	for city_id in GameData.sorted_ids(_markets.keys()):
		var per_prof: Dictionary[StringName, int] = {}
		for prof: StringName in _profession_plan(_city_agents(city_id), city_id):
			n += 1
			per_prof[prof] = per_prof.get(prof, 0) + 1
			var name := str(names[(n - 1) % names.size()]) if not names.is_empty() else "Agent"
			if names.size() > 0 and n > names.size():
				name += " %d" % ((n - 1) / names.size() + 1)
			var a := _new_agent(StringName("a%d" % n), prof, city_id)
			a.display_name = name
			_start_agent(a, per_prof[prof] - 1, t)


## Simulated players living in a city (outposts can have fewer than the capital).
func _city_agents(city_id: StringName) -> int:
	var c: CityDef = data.cities.get(city_id)
	var base := c.agents if c and c.agents >= 0 else int(_f("per_city", 0))
	var m: CityMarket = _markets.get(city_id)
	return base + (roundi(m.growth.effect("agents")) if m and base > 0 else 0)


## New residents move in after the city grew (houses): professions fill up to the plan.
## Returns how many arrived.
func grow_city(city_id: StringName, t: float) -> int:
	if agents.filter(func(a: Agent) -> bool: return not a.owned).is_empty():
		return 0 # no simulated population in this world
	var have: Dictionary[StringName, int] = {}
	var top := 0
	for a in agents:
		if a.city == city_id and not a.owned:
			have[a.profession] = have.get(a.profession, 0) + 1
		if String(a.id).begins_with("a"):
			top = maxi(top, String(a.id).substr(1).to_int())
	var plan: Dictionary[StringName, int] = {}
	for prof in _profession_plan(_city_agents(city_id), city_id):
		plan[prof] = plan.get(prof, 0) + 1
	var names: Array = _cfg.get("names", [])
	var added := 0
	# Careers (D-370) move people between trades: only the city's total grows.
	var have_total := 0
	for prof: StringName in have:
		have_total += have[prof]
	var room := _city_agents(city_id) - have_total
	for prof: StringName in plan:
		for k in range(have.get(prof, 0), plan[prof]):
			if added >= room:
				break
			top += 1
			var a := _new_agent(StringName("a%d" % top), prof, city_id)
			a.display_name = str(names[(top - 1) % names.size()]) if not names.is_empty() else "Agent"
			_start_agent(a, k, t)
			added += 1
	return added


## Tier, starting silver, tool and first task of a new simulated player
## (`k`: its index among the city's agents of that profession).
func _start_agent(a: Agent, k: int, t: float) -> void:
	var pattern: Array = _cfg.get("tier_pattern", [1])
	# Each profession starts at its own place in the pattern (D-372): the first members of
	# different trades get different tiers, so even a small city has T5–T6 producers.
	var shift := _professions.keys().find(a.profession) * int(_f("tier_shift", 0))
	a.tier = clampi(int(pattern[(k + maxi(0, shift)) % pattern.size()]), 1, GameData.MAX_TIER)
	a.wallet.silver = rng.randi_range(int(_f("start_silver_min", 500)), int(_f("start_silver_max", 1500)))
	var ang := rng.randf() * TAU
	a.spot = Vector3(cos(ang), 0, sin(ang)) * rng.randf_range(3.2, 4.5)
	if a.kind == &"craft":
		# Needs capital for materials; higher tiers need more.
		a.wallet.add(int(_f("crafter_silver_bonus", 0.0) * pow(2.0, a.tier - 1)))
	if a.kind == &"haul":
		# Merchants need capital for a whole caravan load.
		a.wallet.add(int(_f("merchant_silver_bonus", 0.0) * pow(2.0, a.tier - 1)))
	if is_bandit(a):
		a.tier = 3 # outlaws work the dangerous zones
	if a.kind == &"gather" or a.kind == &"hunt":
		var tool := _tool_for(a.tool_type, a.tier)
		if tool != &"":
			a.inventory.add(tool, 1)
			a.tool_uses = rng.randi_range(int(_f("tool_uses", 250)) / 3, int(_f("tool_uses", 250)))
	a.position = _market_pos(a)
	if rng.randf() < 0.6: # most start offline, coming online at different times
		_go_offline(a, t, rng.randf_range(0.0, _f("offline_hours_max", 6.0) * 3600.0))
	else:
		a.online = true
		a.session_end = t + rng.randf_range(0.2, 1.0) * _f("online_hours_max", 3.0) * 3600.0
		_set_task(a, &"trade", t, _f("trade_seconds", 40.0) * rng.randf_range(0.2, 1.0))
	_add(a)


## Professions for `count` agents of `city_id`, in proportion to their weights.
## With a world map, gatherers of what grows near the city get the far ones' share
## (the gatherers' total stays the same): cities specialise by biome (D-368).
func _profession_plan(count: int, city_id: StringName = &"") -> Array[StringName]:
	var out: Array[StringName] = []
	var weights := _plan_weights(city_id)
	var total := 0.0
	for w: float in weights.values():
		total += w
	if total <= 0.0:
		return out
	var acc := 0.0
	for id: StringName in _professions:
		acc += weights[id]
		while out.size() < roundi(count * acc / total):
			out.append(id)
	return out


func _plan_weights(city_id: StringName) -> Dictionary[StringName, float]:
	var out: Dictionary[StringName, float] = {}
	var gather_total := 0.0
	var local_total := 0.0
	for id: StringName in _professions:
		var p: Dictionary = _professions[id]
		var w := float(p.get("weight", 1.0))
		out[id] = w
		if str(p.get("kind", "")) == "gather":
			gather_total += w
			var near := shape_is_local(city_id, StringName(str(p.get("node_shape", ""))))
			out[id] = w * (1.0 if near else _f("far_gatherer_weight", 0.15))
			local_total += out[id]
	if local_total > 0.0 and gather_total > 0.0:
		for id: StringName in out:
			if str(_professions[id].get("kind", "")) == "gather":
				out[id] *= gather_total / local_total
	return out


## True when nodes of `shape` (T1 or T2) grow close to the city (always true without a map).
func shape_is_local(city_id: StringName, shape: StringName) -> bool:
	if _nodes.is_empty() or not data.cities.has(city_id):
		return true
	var near := _f("local_reach", 300.0)
	for n in data.nodes_by_shape(shape):
		if n.tier <= 2 and gather_reach(city_id, n) <= near:
			return true
	return false


## Distance (m) from the city to where its gatherers find a patch of `node`: the
## `reach_rank`-th nearest node of that kind on the map. Without a map: cities.json
## gather_distance. INF when the kind does not grow within gather_max_reach.
func gather_reach(city_id: StringName, node: NodeDef) -> float:
	var city: CityDef = data.cities.get(city_id)
	if city == null:
		return INF
	if _nodes.is_empty():
		return city.gather_distance[clampi(node.tier, 1, city.gather_distance.size()) - 1]
	if _reach_nodes != _nodes.size():
		_reach.clear()
		_reach_nodes = _nodes.size()
	if not _reach.has(city_id):
		_reach[city_id] = _compute_reach(city)
	return float((_reach[city_id] as Dictionary).get(node.id, INF))


func _compute_reach(city: CityDef) -> Dictionary:
	var dists: Dictionary = {}
	for n: ResourceNodeState in _nodes.values():
		var d := Vector2(n.position.x - city.center.x, n.position.z - city.center.z).length()
		if not dists.has(n.def.id):
			dists[n.def.id] = PackedFloat32Array()
		var arr: PackedFloat32Array = dists[n.def.id]
		arr.append(d)
		dists[n.def.id] = arr
	var rank := int(_f("reach_rank", 8.0))
	var max_reach := _f("gather_max_reach", 1500.0)
	var out: Dictionary = {}
	for id: StringName in dists:
		var arr: PackedFloat32Array = dists[id]
		arr.sort()
		var r := float(arr[mini(rank, arr.size()) - 1])
		if r <= max_reach:
			out[id] = r
	return out


## After the map is made: gatherers of a fresh population move to the professions
## of their city's plan (what grows nearby). Returns how many changed.
func fit_professions_to_map() -> int:
	var changed := 0
	for city_id in GameData.sorted_ids(_markets.keys()):
		var want: Dictionary[StringName, int] = {}
		for prof in _profession_plan(_city_agents(city_id), city_id):
			want[prof] = want.get(prof, 0) + 1
		var spare: Array[Agent] = []
		var have: Dictionary[StringName, int] = {}
		for a in agents:
			if a.city != city_id or a.owned or a.kind != &"gather":
				continue
			have[a.profession] = have.get(a.profession, 0) + 1
			if have[a.profession] > want.get(a.profession, 0):
				spare.append(a)
		for prof: StringName in want:
			if str(_professions[prof].get("kind", "")) != "gather":
				continue
			while have.get(prof, 0) < want[prof] and not spare.is_empty():
				var a: Agent = spare.pop_back()
				_retrain(a, prof)
				have[prof] = have.get(prof, 0) + 1
				changed += 1
	return changed


## Swaps the profession; gatherers and hunters get a tool of the new kind (same tier).
func _retrain(a: Agent, prof: StringName) -> void:
	var old := _best_tool(a) if a.tool_type != &"" else &""
	if old != &"":
		a.inventory.remove(old, a.inventory.count_of(old))
	_apply_profession(a, prof)
	a.gather_pick = 0
	a.plan_recipe = &""
	if a.kind == &"gather" or a.kind == &"hunt":
		var tool := _tool_for(a.tool_type, a.tier)
		if tool != &"":
			a.inventory.add(tool, 1)
			a.tool_uses = int(_f("tool_uses", 250))


# --- Careers (D-370) ------------------------------------------------------------------

## Professions a simulated player may move between (not merchants, bandits, breeders).
func _career_open(prof: StringName) -> bool:
	var p: Dictionary = _professions.get(prof, {})
	return ["gather", "craft", "hunt"].has(str(p.get("kind", ""))) and not bool(p.get("pk", false)) \
		and not bool(p.get("no_career", false))


## How many of `prof` the city's profession plan has.
func _planned(city_id: StringName, prof: StringName) -> int:
	var key := "%s:%d" % [city_id, _city_agents(city_id)]
	if not _plan_cache.has(key):
		var plan: Dictionary = {}
		for p in _profession_plan(_city_agents(city_id), city_id):
			plan[p] = int(plan.get(p, 0)) + 1
		_plan_cache[key] = plan
	return int((_plan_cache[key] as Dictionary).get(prof, 0))


## {profession: [members, avg daily income]} of a city's free simulated players
## (cached for one day).
func career_board(city_id: StringName, t: float) -> Dictionary:
	var day := floori(t / 86400.0)
	var key := "%s@%d" % [city_id, day]
	if _career_cache.has(key):
		return _career_cache[key]
	var out: Dictionary = {}
	for a in agents:
		if a.city != city_id or a.owned or not _career_open(a.profession):
			continue
		var row: Array = out.get(a.profession, [0, 0.0])
		row[0] += 1
		row[1] += float(a.stats.get("income", 0))
		out[a.profession] = row
	for prof in out:
		out[prof][1] = out[prof][1] / out[prof][0]
	_career_cache.clear()
	_career_cache[key] = out
	return out


## A simulated player whose work has paid badly for days moves to the best-paying
## open profession of its city (a gatherer only to resources that grow nearby).
## The last member of a profession stays, so every trade keeps a price signal.
func _consider_career(a: Agent, m: CityMarket, t: float) -> bool:
	if a.owned or party.has(a.id) or not _career_open(a.profession):
		return false
	var day := floori(t / 86400.0)
	if day - int(a.stats.get("career_day", 0)) < int(_f("career_min_days", 4.0)):
		return false
	var board := career_board(a.city, t)
	var mine: Array = board.get(a.profession, [1, 0.0])
	if int(mine[0]) <= maxi(1, ceili(_planned(a.city, a.profession) * _f("career_keep_share", 0.4))):
		return false # every trade keeps a core, so no production chain dies out
	var own := float(a.stats.get("income", 0))
	var best: StringName = &""
	var best_income := -INF
	for prof: StringName in board:
		if prof == a.profession or not _career_open(prof):
			continue
		if str(_professions[prof].get("kind", "")) == "gather" and not shape_is_local(a.city, StringName(str(_professions[prof].get("node_shape", "")))):
			continue
		if float(board[prof][1]) > best_income:
			best_income = float(board[prof][1])
			best = prof
	if best == &"" or best_income < _f("career_min_gain", 300.0) + own * _f("career_gain_ratio", 2.0):
		return false
	if rng.randf() >= _f("career_switch_chance", 0.25):
		a.stats["career_day"] = day # thought about it; asks again in a few days
		return false
	for oid: int in a.orders.keys():
		m.cancel_order(a.id, oid, a.inventory)
	a.orders.clear()
	var old := a.profession
	_retrain(a, best)
	for id in _items_in_bag(a): # stock of the old trade is sold off
		if data.item(id).category != &"tool":
			_dispose(a, m, id, a.inventory.count_of(id), t)
	a.stats["career_day"] = day
	a.stats["income"] = roundi(best_income * 0.5)
	board[old][0] -= 1
	var row: Array = board[best]
	row[0] += 1
	totals["careers"] = int(totals.get("careers", 0)) + 1
	a.add_log(t, "new trade: %s -> %s" % [old, best])
	return true


func _new_agent(id: StringName, prof: StringName, city_id: StringName) -> Agent:
	var a := Agent.new(data, data.rule_int("bag_slots", 30), data.rule_float("bag_capacity", 120.0))
	a.id = id
	a.city = city_id
	_apply_profession(a, prof)
	return a


func _apply_profession(a: Agent, prof: StringName) -> void:
	var p: Dictionary = _professions.get(prof, {})
	a.profession = prof
	a.kind = StringName(str(p.get("kind", "gather")))
	a.station = StringName(str(p.get("station", "")))
	a.node_shape = StringName(str(p.get("node_shape", "")))
	if a.kind == &"gather":
		var defs := data.nodes_by_shape(a.node_shape)
		a.tool_type = defs[0].tool_type if not defs.is_empty() else &""
	elif a.kind == &"hunt": # hides come off a carcass only with a skinning knife (D-345)
		a.tool_type = _knife_type()


func _add(a: Agent) -> void:
	agents.append(a)
	by_id[a.id] = a
	var m := _markets[a.city]
	m.register_account(a.id, a.wallet)
	if not m.account_filled.is_connected(_on_account_filled):
		m.account_filled.connect(_on_account_filled)
	if a.kind == &"haul":
		# Merchants trade in every city and travel with a pack ox of their tier.
		for other: CityMarket in _markets.values():
			other.register_account(a.id, a.wallet)
		var ox := data.item(StringName("ox_t%d" % a.tier))
		a.inventory.bonus_capacity = ox.carry if ox else 0.0


## Fills of resting orders (the agent was away from the market).
func _on_account_filled(owner: StringName, _item: StringName, _amount: int, silver: int, sold: bool) -> void:
	var a: Agent = by_id.get(owner)
	if a:
		a.stats["earned" if sold else "spent"] += silver


# --- Update ---------------------------------------------------------------------

## Runs all agent events up to `t_end`. `detailed` = normal play (agents use real
## nodes); false during fast-forward (abstract trips).
func update(t_end: float, detailed: bool) -> void:
	if not enabled:
		return
	_detailed = detailed
	for a in agents:
		var guard := 0
		while a.busy_until <= t_end and guard < CATCH_UP_GUARD:
			_advance(a, a.busy_until)
			guard += 1


func _advance(a: Agent, t: float) -> void:
	if party.has(a.id):
		_party_step(a, t)
		return
	if a.owned and (a.task == &"rest" or a.task == &"wait" or a.task == &"idle"):
		_owned_plan(a, t)
		return
	match a.task:
		&"offline":
			a.online = true
			a.in_world = true
			a.position = _market_pos(a)
			a.session_end = t + rng.randf_range(_f("online_hours_min", 1.0), _f("online_hours_max", 3.0)) * 3600.0
			a.add_log(t, "online")
			_set_task(a, &"trade", t, _f("trade_seconds", 40.0))
		&"travel":
			a.position = a.route[-1] if a.route.size() > 0 else a.position
			_after_travel(a, t)
		&"gather":
			_finish_gather(a, t)
			_after_gather(a, t)
		&"trip":
			_finish_trip(a, t)
			_set_task(a, &"trade", t, _f("trade_seconds", 40.0))
		&"caravan":
			_caravan_arrive(a, t)
		&"trade":
			_do_market(a, t)
			_after_trade(a, t)
		&"craft":
			_finish_craft(a, t)
			_travel(a, t, _market_pos(a), "market")
		&"patrol":
			_patrol(a, t)
		&"dead":
			_respawn(a, t)
		&"fight": # normally driven by AgentFighters; resume if left hanging
			end_fight(a, t, false)
		&"work":
			var wage := roundi(_f("odd_job_wage_per_hour", 120.0) * (a.task_amount / 3600.0))
			var home: CityMarket = _markets.get(a.city)
			if home: # the city pays the odd jobs from its treasury (D-369)
				wage = home.spend(wage)
			a.wallet.add(wage)
			totals["wages"] += wage
			a.add_log(t, "odd job +%d" % wage)
			_set_task(a, &"trade", t, _f("trade_seconds", 40.0))
		_: # wait, break, idle
			_set_task(a, &"trade", t, _f("trade_seconds", 40.0))


func _after_travel(a: Agent, t: float) -> void:
	match a.task_info:
		"market":
			_set_task(a, &"trade", t, _f("trade_seconds", 40.0))
		"station":
			_start_craft(a, t)
		_ when a.task_info.begins_with("hunt:"):
			_set_task(a, &"patrol", t, _hf("patrol_wait", 12.0) * rng.randf_range(0.5, 1.5), a.task_info, a.task_amount)
		_: # a node uid
			_start_gather_at(a, t, a.task_info)


func _after_trade(a: Agent, t: float) -> void:
	if a.owned:
		_owned_plan(a, t)
		return
	if t >= a.session_end:
		_go_offline(a, t, rng.randf_range(_f("offline_hours_min", 2.0), _f("offline_hours_max", 6.0)) * 3600.0)
		return
	if rng.randf() < _f("break_chance", 0.3):
		_set_task(a, &"break", t, rng.randf_range(_f("break_minutes_min", 5.0), _f("break_minutes_max", 25.0)) * 60.0)
		return
	if _is_stuck(a):
		_set_task(a, &"work", t, 3600.0, "", 3600) # odd job in town: a small, steady wage
		return
	if a.kind == &"hunt":
		_start_hunt(a, t)
	elif a.kind == &"haul":
		_start_caravan(a, t)
	elif a.kind == &"gather":
		# Prices near the bottom: not worth the trip, some take a town job instead
		# (supply drops and the price recovers).
		var low := _f("low_price_ratio", 0.6)
		var ratio := _price_ratio(a, _markets[a.city])
		if ratio < low and rng.randf() < clampf((low - ratio) / low * 1.2, 0.0, 0.9):
			_set_task(a, &"work", t, 3600.0, "", 3600)
			return
		if _best_tool(a) == &"" or _free_units(a, _gather_item(a)) < 5:
			_set_task(a, &"wait", t, _f("wait_seconds", 240.0))
		elif _detailed and _has_world_nodes(a):
			_go_to_next_node(a, t)
		else:
			_start_trip(a, t)
	else:
		var r: RecipeDef = data.recipes.get(a.plan_recipe)
		if r and Crafting.max_craftable(a.inventory, r) > 0:
			_travel(a, t, _station_pos(a), "station")
		else:
			_set_task(a, &"wait", t, _f("wait_seconds", 240.0))


## Out of silver and unable to work (no tool / nothing to craft): needs an odd job.
func _is_stuck(a: Agent) -> bool:
	if a.kind == &"hunt":
		# A broke hunter with a full bag can't pay a listing fee nor carry more (D-372).
		return a.orders.is_empty() and a.wallet.silver < 150 \
				and a.inventory.load_ratio() > _hf("bag_return_ratio", 0.7)
	if not a.orders.is_empty() and a.kind != &"craft":
		return false
	# Crafters need the price of one craft, not just pocket money: without it they
	# would sit idle forever (D-371).
	var need := 150.0
	if a.kind == &"craft" and _markets.has(a.city):
		need = maxf(need, _cheapest_craft(a, _markets[a.city]) * 1.2)
	if a.wallet.silver >= need:
		return false
	if a.kind == &"gather":
		return _best_tool(a) == &"" or _free_units(a, _gather_item(a)) < 5
	var r: RecipeDef = data.recipes.get(a.plan_recipe)
	return r == null or Crafting.max_craftable(a.inventory, r) == 0


## Silver for the inputs of the agent's cheapest recipe at its believed prices.
func _cheapest_craft(a: Agent, m: CityMarket) -> float:
	var best := INF
	for r in data.recipes_for_station(a.station):
		if data.item(r.outputs.keys()[0]).tier > a.tier:
			continue
		var cost := 0.0
		for id: StringName in r.inputs:
			cost += _belief(a, m, id) * r.inputs[id]
		best = minf(best, cost)
	return best if best < INF else 0.0


func _go_offline(a: Agent, t: float, seconds: float) -> void:
	a.online = false
	a.in_world = false
	a.route = PackedVector3Array()
	a.add_log(t, "offline")
	_set_task(a, &"offline", t, seconds)


func _set_task(a: Agent, task: StringName, t: float, seconds: float, info: String = "", amount: int = 0) -> void:
	a.task = task
	a.task_info = info
	a.task_amount = amount
	a.busy_until = t + maxf(1.0, seconds)
	if task != &"travel":
		a.route = PackedVector3Array()


func _travel(a: Agent, t: float, to: Vector3, info: String) -> void:
	a.route = _route(a, to)
	a.in_world = true
	var length := a.route_length()
	var dur := maxf(1.0, length / _f("move_speed", 4.5))
	a.route_start = t
	a.route_end = t + dur
	a.task = &"travel"
	a.task_info = info
	a.busy_until = a.route_end
	a.position = to # final position; position_at() interpolates while walking


# --- Gathering ------------------------------------------------------------------

func _gather_tier(a: Agent) -> int:
	var tool := _best_tool(a)
	if tool == &"":
		return 0
	var cap := mini(a.tier, data.item(tool).tier)
	return mini(cap, a.gather_pick) if a.gather_pick > 0 else cap


func _gather_item(a: Agent) -> StringName:
	var tier := maxi(1, _gather_tier(a))
	for n in data.nodes_by_shape(a.node_shape):
		if n.tier == tier:
			return n.item
	return &""


func _has_world_nodes(a: Agent) -> bool:
	for n: ResourceNodeState in _nodes.values():
		if n.def.shape == a.node_shape:
			return true
	return false


func _go_to_next_node(a: Agent, t: float) -> void:
	var tier := _gather_tier(a)
	var best: ResourceNodeState = null
	var best_score := INF
	for n: ResourceNodeState in _nodes.values():
		if n.def.shape != a.node_shape or n.def.tier > tier or n.is_depleted() or _reserved.has(n.uid):
			continue
		if _near_camp(a, n.position):
			continue
		var score := a.position.distance_to(n.position) + (tier - n.def.tier) * 40.0 # prefer own tier
		if score < best_score:
			best_score = score
			best = n
	if best == null:
		if data.cities[a.city].is_inside(a.position):
			_set_task(a, &"wait", t, 60.0)
		else:
			_travel(a, t, _market_pos(a), "market")
		return
	_reserved[best.uid] = a.id
	var to := best.position + (a.position - best.position).normalized() * 1.4
	_travel(a, t, to, best.uid)


func _start_gather_at(a: Agent, t: float, uid: String) -> void:
	var n: ResourceNodeState = _nodes.get(uid)
	var tool := _best_tool(a)
	if n == null or n.is_depleted() or tool == &"":
		_reserved.erase(uid)
		_after_gather(a, t)
		return
	var units := mini(n.charges, _free_units(a, n.def.item) / n.def.yield_count)
	if units <= 0:
		_reserved.erase(uid)
		_travel(a, t, _market_pos(a), "market")
		return
	var gt := Gathering.gather_time(n.def, data.item(tool), data.rule_float("tool_tier_speed_bonus", 0.15))
	_set_task(a, &"gather", t, gt * units, uid, units)


func _finish_gather(a: Agent, t: float) -> void:
	var n: ResourceNodeState = _nodes.get(a.task_info)
	_reserved.erase(a.task_info)
	if n == null:
		return
	var got := 0
	for i in a.task_amount:
		if not n.harvest(t):
			break
		got += n.roll_yield(rng.randf())
	if got > 0:
		a.inventory.add(n.def.item, got)
		_on_gathered(a, got)


func _after_gather(a: Agent, t: float) -> void:
	if t < a.session_end and _detailed and _free_units(a, _gather_item(a)) >= 3 and _best_tool(a) != &"":
		_go_to_next_node(a, t)
	else:
		_travel(a, t, _market_pos(a), "market")


## The kind an abstract trip goes for: the agent's tier, else the highest lower tier
## that grows within reach of its city (null when none does).
func _trip_node(a: Agent) -> NodeDef:
	var tier := _gather_tier(a)
	var best: NodeDef = null
	for n in data.nodes_by_shape(a.node_shape):
		if n.tier <= tier and (best == null or n.tier > best.tier) and gather_reach(a.city, n) < INF:
			best = n
	return best


## Abstract trip: walk out, gather until the bag is full, come back. One event.
func _start_trip(a: Agent, t: float) -> void:
	var node := _trip_node(a)
	var tool := _best_tool(a)
	if node == null or tool == &"":
		_set_task(a, &"wait", t, _f("wait_seconds", 240.0))
		return
	var units := _free_units(a, node.item)
	units -= units % node.yield_count
	units = mini(units, maxi(node.yield_count, a.tool_uses))
	if units <= 0:
		_set_task(a, &"wait", t, _f("wait_seconds", 240.0))
		return
	var speed := _f("move_speed", 4.5)
	var dist := gather_reach(a.city, node) * _f("trip_detour", 1.25)
	var gathers := float(units) / node.yield_count
	var gt := Gathering.gather_time(node, data.item(tool), data.rule_float("tool_tier_speed_bonus", 0.15))
	var walking := 2.0 * dist / speed + gathers / node.charges * 10.0 / speed
	a.in_world = false
	_set_task(a, &"trip", t, gathers * gt + walking, String(node.item), units)


func _finish_trip(a: Agent, t: float) -> void:
	a.in_world = true
	a.position = _market_pos(a)
	var item := StringName(a.task_info)
	if data.items.has(item) and a.task_amount > 0:
		var left := a.inventory.add(item, a.task_amount)
		_on_gathered(a, a.task_amount - left)
	a.stats["trips"] += 1


func _on_gathered(a: Agent, units: int) -> void:
	a.stats["gathered"] += units
	totals["gathered"] += units
	if a.owned:
		return # the player's tools don't wear out (yet)
	_wear_tool(a, units)


## The agent's tool wears by `units` of work and breaks when used up.
func _wear_tool(a: Agent, units: int) -> void:
	if a.owned:
		return # the player's tools don't wear out (yet)
	a.tool_uses -= units
	if a.tool_uses <= 0:
		var tool := _best_tool(a)
		if tool != &"":
			a.inventory.remove(tool, 1)
			totals["tools_broken"] += 1
			a.add_log(a.busy_until, "broke %s" % tool)
		a.tool_uses = int(_f("tool_uses", 250)) if _best_tool(a) != &"" else 0


## Item tool_type of skinning knives (rules.json skinning.tool_type).
func _knife_type() -> StringName:
	return StringName(str(data.rules.get("skinning", {}).get("tool_type", "skinning_knife")))


## Tier of the agent's best tool (0 = none).
func _tool_tier(a: Agent) -> int:
	var tool := _best_tool(a)
	return data.item(tool).tier if tool != &"" else 0


## A hunter (or anyone) killed an animal: its hides (id -> count) go to the bag only with a
## skinning knife of at least the animal's tier, which wears like a gatherer's tool. Returns
## the hides taken.
func take_skins(a: Agent, skins: Dictionary, tier: int) -> int:
	if skins.is_empty():
		return 0
	var knife := _knife_type()
	var inv_knife := Skinning.best_knife(a.inventory, knife, tier)
	if inv_knife == null:
		return 0
	var n := 0
	for id: StringName in skins:
		n += int(skins[id]) - a.inventory.add(id, int(skins[id]))
	if a.tool_type == knife:
		_wear_tool(a, n)
	return n


## Units of `item` that still fit (slots and weight).
func _free_units(a: Agent, item: StringName) -> int:
	var def := data.item(item)
	if def == null:
		return 0
	var by_weight := floori((a.inventory.total_capacity() - a.inventory.total_weight()) / maxf(0.01, def.weight))
	return maxi(0, mini(a.inventory.space_for(item), by_weight))


func _best_tool(a: Agent) -> StringName:
	var best: StringName = &""
	var best_tier := 0
	for slot in a.inventory.slots:
		if slot.is_empty():
			continue
		var def := data.item(slot["id"])
		if def.tool_type == a.tool_type and a.tool_type != &"" and def.tier > best_tier:
			best = def.id
			best_tier = def.tier
	return best


func _tool_for(tool_type: StringName, tier: int) -> StringName:
	for def: ItemDef in data.items.values():
		if def.tool_type == tool_type and def.tier == tier:
			return def.id
	return &""


# --- Crafting --------------------------------------------------------------------

func _start_craft(a: Agent, t: float) -> void:
	var r: RecipeDef = data.recipes.get(a.plan_recipe)
	var n := Crafting.max_craftable(a.inventory, r) if r else 0
	n = mini(n, int(_f("max_batch", 12)) * 2)
	if n <= 0:
		_travel(a, t, _market_pos(a), "market")
		return
	var mult := _markets[a.city].growth.time_mult(r.station) if _markets.has(a.city) else 1.0
	_set_task(a, &"craft", t, n * maxf(2.0, r.time * 2.0) * mult, String(r.id), n)


func _finish_craft(a: Agent, t: float) -> void:
	var r: RecipeDef = data.recipes.get(StringName(a.task_info))
	if r == null:
		return
	var n := mini(a.task_amount, Crafting.max_craftable(a.inventory, r))
	var m: CityMarket = _markets.get(a.city)
	var rate := m.growth.craft_return(r.station) if m else 0.0
	if n > 0 and Crafting.craft(a.inventory, r, n, rate, rng.randf()).is_empty():
		if m:
			m.charge_station(a.wallet, r, n, true)
		var made: int = r.outputs.values()[0] * n
		a.stats["crafted"] += made
		totals["crafted"] += made
		a.add_log(t, "crafted %d× %s" % [made, r.outputs.keys()[0]])


# --- Trading ------------------------------------------------------------------------

## Everything an agent does during a market visit.
func _do_market(a: Agent, t: float) -> void:
	var m: CityMarket = _markets[a.city]
	if a.owned:
		_owned_deposit(a, m, t)
		return
	m.take_claims_of(a.id, a.inventory)
	_review_orders(a, m, t)
	_pay_upkeep(a, t)
	_consider_career(a, m, t)
	if a.kind == &"gather":
		_gatherer_market(a, m, t)
	elif a.kind == &"hunt":
		_sell_resources(a, m, t)
		_buy_tool(a, m, t)
	elif a.kind == &"haul":
		for id in _items_in_bag(a): # what came back unsold from the last trip
			_dispose(a, m, id, a.inventory.count_of(id), t)
	else:
		_crafter_market(a, m, t)


# --- Merchants: trade between cities --------------------------------------------

## Items merchants carry between cities.
var _haul_items: Array[StringName] = []


func _haul_candidates() -> Array[StringName]:
	if _haul_items.is_empty():
		for id: StringName in data.items:
			if [&"resource", &"refined", &"mount"].has(data.item(id).category):
				_haul_items.append(id)
	return _haul_items


## Seconds of an abstract caravan trip between two cities (road detours, pack-ox pace, loading).
func _haul_seconds(from: StringName, to: StringName) -> float:
	if not data.cities.has(from) or not data.cities.has(to):
		return _f("haul_load_seconds", 120.0)
	var a: Vector3 = data.cities[from].center
	var b: Vector3 = data.cities[to].center
	var dist := Vector2(a.x - b.x, a.z - b.z).length() * _f("haul_road_factor", 1.3)
	return dist / (_f("move_speed", 4.5) * _f("haul_speed", 1.1)) + _f("haul_load_seconds", 120.0)


## Best load to buy in `from` and sell to bids in one of `dests`:
## {item, dest, amount, limit (highest price to pay), profit} or {} when nothing pays.
func _best_haul(a: Agent, from: CityMarket, dests: Array[StringName]) -> Dictionary:
	var free_kg := a.inventory.total_capacity() - a.inventory.total_weight()
	var budget := a.wallet.silver * _f("haul_budget_share", 0.7)
	var min_margin := _f("haul_min_margin", 0.15)
	var best := {}
	var best_profit := 0.0
	for id in _haul_candidates():
		var ask := from.book.best_sell(id)
		if ask <= 0 or _open_orders(a, id, false) > 0:
			continue
		var def := data.item(id)
		var units := mini(floori(free_kg / maxf(0.05, def.weight)), floori(budget / ask))
		units = mini(units, a.inventory.space_for(id))
		if units <= 0:
			continue
		for d in dests:
			var dm: CityMarket = _markets[d]
			var net := 1.0 - dm.sales_tax
			var bid := dm.book.best_buy(id)
			if bid * net < ask * (1.0 + min_margin):
				continue
			var limit := floori(bid * net / (1.0 + min_margin))
			var qb := from.book.quote(id, true, units, limit)
			var n := int(qb["amount"])
			if n <= 0:
				continue
			var avg := float(qb["total"]) / n
			var qs := dm.book.quote(id, false, n, ceili(avg * (1.0 + min_margin) / net))
			n = mini(n, int(qs["amount"]))
			if n <= 0:
				continue
			var profit := float(qs["total"]) * net - avg * n
			if profit > best_profit:
				best_profit = profit
				best = {"item": id, "dest": d, "amount": n, "limit": limit, "profit": profit}
	return best


## Buys a load at the merchant's current market and sets off. Returns true if it left.
func _load_caravan(a: Agent, from_id: StringName, dests: Array[StringName], t: float) -> bool:
	var m: CityMarket = _markets[from_id]
	var plan := _best_haul(a, m, dests)
	if plan.is_empty() or plan["profit"] < _f("haul_min_profit", 200.0):
		return false
	var r := m.buy(a.id, a.inventory, plan["item"], plan["amount"], plan["limit"], true)
	var got := int(r["filled"])
	if got <= 0:
		return false
	a.stats["spent"] += int(r["silver"])
	var paid := float(r["silver"]) / got
	_learn(a, plan["item"], paid)
	a.add_log(t, "bought %d× %s in %s for %s" % [got, plan["item"], from_id, plan["dest"]])
	var to_home: bool = plan["dest"] == a.city
	a.in_world = false
	_set_task(a, &"caravan", t, _haul_seconds(from_id, plan["dest"]), "home" if to_home else String(plan["dest"]), ceili(paid))
	return true


## At home: looks for a profitable load for another city.
func _start_caravan(a: Agent, t: float) -> void:
	var dests: Array[StringName] = []
	for id in GameData.sorted_ids(_markets.keys()):
		if id != a.city:
			dests.append(id)
	if dests.is_empty() or not _load_caravan(a, a.city, dests, t):
		_set_task(a, &"wait", t, _f("wait_seconds", 240.0) * 2.0)


## Caravan arrived: in a foreign city it sells the load to bids (not below the
## cost plus tax) and heads home with a return load if one pays; at home it
## goes to the market as usual (unsold goods are put up for sale there).
func _caravan_arrive(a: Agent, t: float) -> void:
	if a.task_info == "home":
		a.in_world = true
		a.position = _market_pos(a)
		a.stats["trips"] += 1
		_set_task(a, &"trade", t, _f("trade_seconds", 40.0))
		return
	var here := StringName(a.task_info)
	var dm: CityMarket = _markets.get(here)
	if dm:
		var floor_price := maxi(1, ceili(a.task_amount / (1.0 - dm.sales_tax)))
		for id in _items_in_bag(a):
			var r := dm.sell(a.id, a.inventory, id, a.inventory.count_of(id), floor_price, true)
			if int(r["filled"]) > 0:
				a.stats["earned"] += int(r["silver"])
				totals["hauled"] += int(r["filled"])
				a.add_log(t, "sold %d× %s in %s" % [int(r["filled"]), id, here])
	var home: Array[StringName] = [a.city]
	if dm == null or not _load_caravan(a, here, home, t):
		a.in_world = false
		_set_task(a, &"caravan", t, _haul_seconds(here, a.city), "home")


## Sells everything gathered / looted.
func _sell_resources(a: Agent, m: CityMarket, t: float) -> void:
	for id in _items_in_bag(a):
		var def := data.item(id)
		if def.category == &"resource" or (a.kind == &"hunt" and def.category == &"refined"):
			_dispose(a, m, id, a.inventory.count_of(id), t)


func _gatherer_market(a: Agent, m: CityMarket, t: float) -> void:
	_sell_resources(a, m, t)
	_buy_tool(a, m, t)
	a.gather_pick = _best_gather_tier(a, m)


## Tool (gatherers; hunters' skinning knife): without one the agent can't work, so it buys
## the best it can afford right away (city shop included). With a tool it upgrades only when
## clearly rich.
func _buy_tool(a: Agent, m: CityMarket, t: float) -> void:
	var have := _best_tool(a)
	var have_tier := data.item(have).tier if have != &"" else 0
	var bought := false
	for tier in range(a.tier, have_tier, -1):
		var tool := _tool_for(a.tool_type, tier)
		var ask := m.book.best_sell(tool)
		var budget := a.wallet.silver if have == &"" else roundi(a.wallet.silver * 0.6)
		if tool == &"" or ask <= 0 or ask > budget:
			continue
		_cancel_buys(a, m, tool)
		var r := m.buy(a.id, a.inventory, tool, 1, ask, true)
		if int(r["filled"]) > 0:
			a.stats["spent"] += int(r["silver"])
			_learn(a, tool, float(r["silver"]))
			a.add_log(t, "bought %s for %d" % [tool, r["silver"]])
			a.tool_uses = int(_f("tool_uses", 250))
			bought = true
			break
	if have == &"" and not bought:
		_acquire(a, m, _tool_for(a.tool_type, 1), 1, t, true)
	elif not bought and have_tier < a.tier:
		# Order the tool of its own tier so toolsmiths see the demand.
		var want := _tool_for(a.tool_type, a.tier)
		if want != &"" and a.wallet.silver >= _belief(a, m, want) * 1.3:
			_acquire(a, m, want, 1, t, true)
	if a.tool_uses <= 0 and _best_tool(a) != &"":
		a.tool_uses = int(_f("tool_uses", 250))


## The tier (up to what the agent and its tool allow) that earns the most silver per
## hour at the agent's believed prices: crashed prices push gatherers to other tiers.
func _best_gather_tier(a: Agent, m: CityMarket) -> int:
	var tool := _best_tool(a)
	if tool == &"":
		return 0
	var cap := mini(a.tier, data.item(tool).tier)
	var speed := _f("move_speed", 4.5)
	var best := cap
	var best_rate := 0.0
	for n in data.nodes_by_shape(a.node_shape):
		var reach := gather_reach(a.city, n)
		if n.tier > cap or reach == INF:
			continue
		var per_unit := Gathering.gather_time(n, data.item(tool), data.rule_float("tool_tier_speed_bonus", 0.15)) / n.yield_count
		per_unit += 2.0 * reach * _f("trip_detour", 1.25) / speed / 40.0 # walking, ~40 units a trip
		var rate := _belief(a, m, n.item) / per_unit
		if rate > best_rate:
			best_rate = rate
			best = n.tier
	return best


## Price of the agent's goods compared to the base price (1 = normal).
func _price_ratio(a: Agent, m: CityMarket) -> float:
	var item := _gather_item(a)
	if item == &"":
		return 1.0
	return _belief(a, m, item) / data.cities[a.city].base_price(data.item(item))


func _crafter_market(a: Agent, m: CityMarket, t: float) -> void:
	var r := _choose_recipe(a, m)
	a.plan_recipe = r.id if r else &""
	# Sell products not needed for the plan.
	for id in _items_in_bag(a):
		var keep := 0
		if r and r.inputs.has(id):
			keep = r.inputs[id] * int(_f("max_batch", 12))
		var extra := a.inventory.count_of(id) - keep
		if extra > 0:
			_dispose(a, m, id, extra, t)
	if r == null:
		return
	var unit_cost := float(m.station_fee_for(r))
	for id: StringName in r.inputs:
		unit_cost += _belief(a, m, id) * r.inputs[id]
	var batch := mini(int(_f("max_batch", 12)), floori(a.wallet.silver * 0.8 / maxf(1.0, unit_cost)))
	# A very profitable recipe lets the crafter pay more than it believes the inputs
	# cost, keeping a margin (D-371): scarce inputs get bid up instead of never bought.
	var out_id: StringName = r.outputs.keys()[0]
	var value := maxf(_belief(a, m, out_id), m.book.best_buy(out_id)) * r.outputs[out_id]
	var stretch := value / maxf(1.0, unit_cost) / (1.0 + _f("craft_min_margin", 0.15))
	for id: StringName in r.inputs:
		var need := r.inputs[id] * batch - a.inventory.count_of(id)
		if need > 0:
			_acquire(a, m, id, need, t, true, _belief(a, m, id) * stretch if stretch > 1.0 else 0.0)


## Most profitable affordable recipe of the agent's station (null = none).
## Score = profit per craft × how many crafts the agent can afford (max_batch).
## Outputs are valued at the agent's belief or the best current bid, whichever is higher.
func _choose_recipe(a: Agent, m: CityMarket) -> RecipeDef:
	var best: RecipeDef = null
	var best_score := 0.0
	for r in data.recipes_for_station(a.station):
		var out_id: StringName = r.outputs.keys()[0]
		if data.item(out_id).tier > a.tier:
			continue
		var value := maxf(_belief(a, m, out_id), m.book.best_buy(out_id)) * r.outputs[out_id]
		# Silver already stuck in unsold stock of the product: make something else (D-372).
		var stock_cap := maxf(_f("craft_stock_value", 5000.0), a.wallet.silver * _f("craft_stock_share", 0.5))
		var unsold := _unsold(a, out_id)
		if unsold >= 2 and unsold * value / r.outputs[out_id] > stock_cap:
			continue
		var cost := float(m.station_fee_for(r))
		for id: StringName in r.inputs:
			cost += _belief(a, m, id) * r.inputs[id]
		var batch := mini(int(_f("max_batch", 12)), floori(a.wallet.silver * 0.8 / maxf(1.0, cost)))
		batch = maxi(batch, Crafting.max_craftable(a.inventory, r)) # already has the inputs
		# A little noise so agents of one profession don't all make the same thing.
		var score := (value - cost) * batch * rng.randf_range(0.85, 1.15)
		if score > best_score:
			best_score = score
			best = r
	return best


## Looks at the agent's open orders: learns from fills, reprices stale ones.
func _review_orders(a: Agent, m: CityMarket, t: float) -> void:
	for oid: int in a.orders.keys():
		var o := a.orders[oid]
		var in_book := m.book.get_order(oid) != null
		if o.amount <= 0:
			_nudge(a, o.item, 1.04 if not o.is_buy() else 0.97)
			a.orders.erase(oid)
		elif not in_book:
			_nudge(a, o.item, 0.93 if not o.is_buy() else _f("rebid_up", 1.1))
			a.orders.erase(oid)
		elif t - o.created > _f("reprice_seconds", 1500.0):
			var filled_part := o.amount < o.initial
			m.cancel_order(a.id, oid, a.inventory)
			if not filled_part:
				_nudge(a, o.item, 0.94 if not o.is_buy() else _f("rebid_up", 1.1))
			a.orders.erase(oid)


## Sells `count` of an item: to good bids right away, the rest as a sell order.
func _dispose(a: Agent, m: CityMarket, item: StringName, count: int, t: float) -> void:
	count = mini(count, a.inventory.count_of(item))
	if count <= 0 or _open_orders(a, item, false) >= 2:
		return
	if guilds: # a share of what the guild's buildings need goes to its storehouse
		count -= guilds.seats.agent_gift(a, item, count)
		if count <= 0:
			return
	var b := maxf(_belief(a, m, item), _min_ask(a, m, item))
	var bid := m.book.best_buy(item)
	if bid >= b * 0.97:
		var r := m.sell(a.id, a.inventory, item, count, maxi(1, roundi(b * 0.97)), true)
		if int(r["filled"]) > 0:
			a.stats["earned"] += int(r["silver"])
			_learn(a, item, float(r["silver"]) / r["filled"] / (1.0 - m.sales_tax))
			count -= int(r["filled"])
	if count <= 0:
		return
	var price := maxi(1, roundi(b))
	var ask := m.book.best_sell(item)
	if ask > 0 and ask <= price:
		price = maxi(maxi(1, roundi(b * 0.9)), ask - 1)
	if not a.wallet.can_pay(m.fee_for(price * count)):
		# No silver for the order fee: take whatever reasonable bids there are, then
		# list as much as the fee allows (a poor gatherer with a bag of T4 still sells).
		var floor_price := maxi(1, roundi(maxf(b * 0.6, _min_ask(a, m, item))))
		var r2 := m.sell(a.id, a.inventory, item, count, floor_price, true)
		a.stats["earned"] += int(r2["silver"])
		count -= int(r2["filled"])
		while count > 0 and not a.wallet.can_pay(m.fee_for(price * count)):
			count = count / 2
		if count <= 0:
			return
	var res := m.sell(a.id, a.inventory, item, count, price, false, _f("order_hours", 6.0) * 3600.0)
	if res["order"]:
		a.orders[res["order"].id] = res["order"]
	a.stats["earned"] += int(res["silver"])


## Lowest price a gatherer or hunter takes for its raw goods (D-371): below it the
## work does not pay, so it keeps the goods (and may change trade, D-370).
func _min_ask(a: Agent, m: CityMarket, item: StringName) -> float:
	if a.kind == &"craft":
		return _input_cost(a, m, item) * _f("craft_min_ask", 1.0)
	if a.kind != &"gather" and a.kind != &"hunt":
		return 0.0
	var def := data.item(item)
	if def == null or def.category != &"resource":
		return 0.0
	return data.cities[a.city].base_price(def) * _f("min_ask_ratio", 0.5)


## What the inputs of one unit of `item` cost the crafter at its beliefs (0 = it
## doesn't make it): a crafter does not sell its work below that (D-372).
func _input_cost(a: Agent, m: CityMarket, item: StringName) -> float:
	for r in data.recipes_for_station(a.station):
		if not r.outputs.has(item):
			continue
		var cost := float(m.station_fee_for(r))
		for id: StringName in r.inputs:
			cost += _belief(a, m, id) * r.inputs[id]
		return cost / maxf(1.0, r.outputs[item])
	return 0.0


## Units of `item` the agent still has to sell (in the bag and listed).
func _unsold(a: Agent, item: StringName) -> int:
	var n := a.inventory.count_of(item)
	for o: MarketOrder in a.orders.values():
		if o.item == item and not o.is_buy():
			n += o.amount
	return n


## Buys `need` units: cheap asks right away, the rest as a buy order (if `order`).
## Returns true if anything was bought or ordered.
func _acquire(a: Agent, m: CityMarket, item: StringName, need: int, t: float, order: bool, max_price: float = 0.0) -> bool:
	if need <= 0 or _open_orders(a, item, true) > 0:
		return false
	var b := _belief(a, m, item)
	# `max_price`: what the input is still worth to a crafter (D-371); asks up to it are taken.
	var limit := maxi(1, ceili(maxf(b * 1.08, max_price)))
	var q := m.book.quote(item, true, need, limit)
	var got := 0
	if int(q["amount"]) > 0 and a.wallet.can_pay(q["total"]):
		var r := m.buy(a.id, a.inventory, item, q["amount"], q["worst_price"], true)
		got = int(r["filled"])
		if got > 0:
			a.stats["spent"] += int(r["silver"])
			_learn(a, item, float(r["silver"]) / got)
	var rest := need - got
	if rest > 0 and order:
		var price := maxi(1, roundi(b * 0.97))
		var bid := m.book.best_buy(item)
		if bid > 0 and bid >= price:
			price = mini(bid + 1, maxi(1, roundi(b * 1.05)))
		if max_price > 0.0: # a profitable recipe bids closer to what the input is worth
			price = maxi(price, mini(roundi(max_price * _f("craft_bid_share", 0.85)), bid + 1 if bid > 0 else roundi(max_price)))
		if a.wallet.can_pay(price * rest + m.fee_for(price * rest)):
			var res := m.buy(a.id, a.inventory, item, rest, price, false, _f("order_hours", 6.0) * 3600.0)
			if res["order"]:
				a.orders[res["order"].id] = res["order"]
				return true
	return got > 0


func _cancel_buys(a: Agent, m: CityMarket, item: StringName) -> void:
	for oid: int in a.orders.keys():
		var o := a.orders[oid]
		if o.item == item and o.is_buy():
			m.cancel_order(a.id, oid, a.inventory)
			a.orders.erase(oid)


func _open_orders(a: Agent, item: StringName, buy_side: bool) -> int:
	var n := 0
	for o: MarketOrder in a.orders.values():
		if o.item == item and o.is_buy() == buy_side and o.amount > 0:
			n += 1
	return n


## The agent's believed price; starts near the market price and follows it a little.
func _belief(a: Agent, m: CityMarket, item: StringName) -> float:
	var ref := m.reference_price(item)
	if not a.beliefs.has(item):
		a.beliefs[item] = ref * rng.randf_range(0.85, 1.15)
	else:
		a.beliefs[item] = lerpf(a.beliefs[item], ref, 0.05)
	return _clamp_belief(item, a.city, a.beliefs[item])


func _nudge(a: Agent, item: StringName, factor: float) -> void:
	if a.beliefs.has(item):
		a.beliefs[item] = _clamp_belief(item, a.city, a.beliefs[item] * factor)


func _learn(a: Agent, item: StringName, paid: float) -> void:
	if a.beliefs.has(item) and paid > 0.0:
		a.beliefs[item] = _clamp_belief(item, a.city, lerpf(a.beliefs[item], paid, 0.3))


func _clamp_belief(item: StringName, city: StringName, v: float) -> float:
	var base := data.cities[city].base_price(data.item(item))
	return clampf(v, base * 0.15, base * 6.0)


func _pay_upkeep(a: Agent, t: float) -> void:
	var day := floori(t / 86400.0)
	if day <= a.last_upkeep_day:
		return
	var days := day - a.last_upkeep_day
	a.last_upkeep_day = day
	var luxury := maxf(0.0, a.wallet.silver - _f("luxury_threshold", 4000.0)) * _f("luxury_rate_per_day", 0.05)
	var cost := mini(a.wallet.silver, roundi((_f("upkeep_per_day", 80.0) + luxury) * days))
	a.wallet.pay(cost)
	totals["upkeep"] += cost
	# Daily income (silver earned minus spent), smoothed: what careers are judged by.
	var net: int = int(a.stats["earned"]) - int(a.stats["spent"])
	var today := float(net - int(a.stats.get("net_mark", net))) / days
	a.stats["net_mark"] = net
	var keep := pow(1.0 - _f("career_income_weight", 0.3), days)
	a.stats["income"] = roundi(float(a.stats.get("income", today)) * keep + today * (1.0 - keep))
	var home: CityMarket = _markets.get(a.city)
	if home: # upkeep (food, rent, luxury) is spent in town and taxed into the treasury
		home.fund(roundi(cost * _f("upkeep_to_treasury", 1.0)))


func _items_in_bag(a: Agent) -> Array[StringName]:
	var out: Array[StringName] = []
	for slot in a.inventory.slots:
		if not slot.is_empty() and not out.has(slot["id"]):
			out.append(slot["id"])
	return out


func _market_pos(a: Agent) -> Vector3:
	return data.cities[a.city].market_spot(a.spot)


func _station_pos(a: Agent) -> Vector3:
	return data.cities[a.city].station_spot(a.station, clampf(a.spot.x / 4.5, -1.0, 1.0))


func _f(key: String, default: float) -> float:
	return float(_cfg.get(key, default))


# --- Info / dev ------------------------------------------------------------------------

## One-line status for lists.
func describe_task(a: Agent) -> String:
	match a.task:
		&"travel":
			var where := "TASK_TO_NODE"
			if a.task_info == "market":
				where = "TASK_TO_MARKET"
			elif a.task_info == "station":
				where = "TASK_TO_STATION"
			return _t(where)
		&"gather":
			return _t("TASK_GATHER") % a.task_amount
		&"trip":
			return _t("TASK_TRIP") % [a.task_amount, _item_label(StringName(a.task_info))]
		&"craft":
			return _t("TASK_CRAFT") % [a.task_amount, _recipe_label(StringName(a.task_info))]
		&"caravan":
			var dest := a.city if a.task_info == "home" else StringName(a.task_info)
			return _t("TASK_CARAVAN") % _city_label(dest)
		&"rest":
			return _t("TASK_NO_TOOL" if a.task_info == "no_tool" else "TASK_REST")
		&"patrol":
			return _t("TASK_LURK" if is_bandit(a) else "TASK_HUNT")
		&"trade", &"offline", &"break", &"wait", &"work", &"follow", &"fight", &"dead":
			return _t("TASK_" + String(a.task).to_upper())
	return String(a.task)


func _t(key: String) -> String:
	return TranslationServer.translate(key)


func _item_label(id: StringName) -> String:
	var def := data.item(id)
	return _t(def.name_key()) if def else String(id)


## Craft tasks store the recipe id: name its first output.
func _recipe_label(id: StringName) -> String:
	var r: RecipeDef = data.recipes.get(id)
	if r and not r.outputs.is_empty():
		return _item_label(r.outputs.keys()[0])
	return _item_label(id)


func _city_label(id: StringName) -> String:
	var c: CityDef = data.cities.get(id)
	return _t(c.name_key()) if c else String(id)


## Multi-line report for the dev inspector.
func describe(a: Agent, now: float) -> String:
	var lines := PackedStringArray()
	lines.append("%s (%s) – %s T%d, %s" % [a.display_name, a.id, a.profession, a.tier, "online" if a.online else "offline"])
	lines.append("Zadanie: %s (koniec za %d s)" % [describe_task(a), roundi(a.busy_until - now)])
	lines.append("Srebro: %d · zarobił %d · wydał %d · zebrał %d · wytworzył %d" % [
		a.wallet.silver, a.stats["earned"], a.stats["spent"], a.stats["gathered"], a.stats["crafted"]])
	if a.kind == &"gather":
		lines.append("Narzędzie: %s (zostało %d użyć)" % [_best_tool(a), a.tool_uses])
	else:
		lines.append("Plan: %s" % a.plan_recipe)
	var inv := PackedStringArray()
	for id in _items_in_bag(a):
		inv.append("%s×%d" % [id, a.inventory.count_of(id)])
	lines.append("Torba (%.0f/%.0f kg): %s" % [a.inventory.total_weight(), a.inventory.capacity, ", ".join(inv) if not inv.is_empty() else "—"])
	var ords := PackedStringArray()
	for o: MarketOrder in a.orders.values():
		ords.append("%s %s %d×%d" % ["K" if o.is_buy() else "S", o.item, o.amount, o.price])
	lines.append("Zlecenia: %s" % (", ".join(ords) if not ords.is_empty() else "—"))
	var bel := PackedStringArray()
	for k in GameData.sorted_ids(a.beliefs.keys()):
		bel.append("%s %.0f" % [k, a.beliefs[k]])
	lines.append("Ceny w głowie: %s" % ", ".join(bel))
	lines.append("Dziennik:")
	for l in a.log_lines:
		lines.append("  " + l)
	return "\n".join(lines)


func total_silver() -> int:
	var s := 0
	for a in agents:
		s += a.wallet.silver
	return s


# --- Save ------------------------------------------------------------------------------

func to_dict() -> Dictionary:
	var list := []
	for a in agents:
		list.append(a.to_dict())
	var members := []
	for id in party:
		members.append({"id": String(id), "pay": party_pay.get(id, 0), "paid_until": party_paid_until.get(id, 0.0)})
	return {"agents": list, "rng_state": str(rng.state), "totals": totals.duplicate(), "party": members}


## Restores agents (call after markets were loaded: order references are resolved).
func load_dict(d: Dictionary) -> void:
	agents.clear()
	by_id.clear()
	_reserved.clear()
	party.clear()
	party_pay.clear()
	party_paid_until.clear()
	for ad: Dictionary in d.get("agents", []):
		var prof := StringName(str(ad.get("profession", "")))
		var city_id := StringName(str(ad.get("city", "")))
		if not _markets.has(city_id):
			continue
		var a: Agent
		if bool(ad.get("owned", false)):
			a = Agent.new(data, 1, 1.0) # bag is linked to the character by WorldState
			a.id = StringName(str(ad["id"]))
			a.owned = true
			a.city = city_id
			_apply_owned_activity(a, prof)
			a.load_dict(ad, null)
			agents.append(a)
			by_id[a.id] = a
		else:
			if not _professions.has(prof):
				continue
			a = _new_agent(StringName(str(ad["id"])), prof, city_id)
			a.load_dict(ad, _markets[city_id].book)
			_add(a)
		if a.task == &"fight": # fights are not saved: carry on
			a.task = &"idle"
			a.busy_until = 0.0
		if a.task == &"gather" or (a.task == &"travel" and _nodes.has(a.task_info)):
			_reserved[a.task_info] = a.id
	if d.has("rng_state"):
		rng.state = str(d["rng_state"]).to_int()
	var tot: Dictionary = d.get("totals", {})
	for k: String in tot:
		totals[k] = int(tot[k])
	for m: Dictionary in d.get("party", []):
		var id := StringName(str(m.get("id", "")))
		if by_id.has(id):
			party.append(id)
			party_pay[id] = int(m.get("pay", 0))
			party_paid_until[id] = float(m.get("paid_until", 0.0))


# --- Player's own characters (owned agents) ---------------------------------------

## Puts an inactive player character into the world as an owned agent.
func add_owned(ch: PlayerCharacter, city_id: StringName, t: float) -> Agent:
	var a := Agent.new(data, 1, 1.0)
	a.id = ch.id
	a.owned = true
	a.city = city_id
	a.tier = 3 # limited by the tools in the bag
	a.inventory = ch.inventory
	a.display_name = ch.display_name
	a.position = Vector3(ch.position.x, 0.0, ch.position.z)
	a.session_end = NEVER
	a.online = true
	a.in_world = true
	var ang := rng.randf() * TAU
	a.spot = Vector3(cos(ang), 0, sin(ang)) * rng.randf_range(3.2, 4.5)
	agents.append(a)
	by_id[a.id] = a
	set_activity(a, ch.activity, t)
	return a


## Takes an owned agent out of the simulation (the player switches to it).
func remove_owned(id: StringName, t: float) -> Agent:
	var a: Agent = by_id.get(id)
	if a == null or not a.owned:
		return null
	if party.has(id):
		leave_party(id, t)
	a.position = a.position_at(t)
	_release(a)
	agents.erase(a)
	by_id.erase(id)
	return a


func set_activity(a: Agent, activity: StringName, t: float) -> void:
	_apply_owned_activity(a, activity)
	if not party.has(a.id):
		a.position = a.position_at(t)
		_release(a)
		_owned_plan(a, t)


func _apply_owned_activity(a: Agent, activity: StringName) -> void:
	a.profession = activity
	if activity == &"rest" or data.nodes_by_shape(activity).is_empty():
		a.kind = &"rest"
		a.node_shape = &""
		a.tool_type = &""
	else:
		a.kind = &"gather"
		a.node_shape = activity
		a.tool_type = data.nodes_by_shape(activity)[0].tool_type


## Next task of an owned agent: gather until the bag is full, store at the market.
func _owned_plan(a: Agent, t: float) -> void:
	a.in_world = true
	if a.kind != &"gather":
		_set_task(a, &"rest", t, 3600.0)
		return
	if _best_tool(a) == &"":
		_set_task(a, &"rest", t, 600.0, "no_tool")
		return
	if _free_units(a, _gather_item(a)) < 3:
		_travel(a, t, _market_pos(a), "market")
	elif _detailed and _has_world_nodes(a):
		_go_to_next_node(a, t)
	else:
		_start_trip(a, t)


## Owned agents put gathered resources into the player's storage at the market.
func _owned_deposit(a: Agent, m: CityMarket, t: float) -> void:
	var moved := 0
	for id in _items_in_bag(a):
		if data.item(id).category != &"resource":
			continue
		var n := a.inventory.count_of(id)
		a.inventory.remove(id, n)
		m.deposit(MarketOrder.PLAYER, id, n)
		moved += n
	if moved > 0:
		a.add_log(t, "stored %d" % moved)


func _release(a: Agent) -> void:
	if _reserved.get(a.task_info, &"") == a.id:
		_reserved.erase(a.task_info)


# --- Party -------------------------------------------------------------------------

## Leader (active player character) position; call before update().
func set_leader(pos: Vector3, t: float) -> void:
	var p := Vector3(pos.x, 0.0, pos.z)
	if p.distance_to(leader_pos) > 0.25:
		_leader_moved_at = t
	leader_pos = p


func _pf(key: String, default: float) -> float:
	return float(_party_cfg.get(key, default))


## Hourly wage an agent expects for joining (silver).
func expected_wage(a: Agent) -> int:
	var wages: Array = _party_cfg.get("wage_per_tier", [100, 200, 350, 550, 800, 1100])
	var wage := int(wages[clampi(a.tier, 1, wages.size()) - 1]) if not wages.is_empty() else 100
	if guilds and guilds.is_guildmate(a.id):
		wage = roundi(wage * guilds.party_wage_mult())
	return wage


func max_party_size() -> int:
	return int(_pf("max_size", 5))


## Invites agent `id` (pay = silver per hour, 0 = free). Returns "" when it joined,
## otherwise a localization key with the reason.
func invite(id: StringName, pay: int, t: float) -> String:
	var a: Agent = by_id.get(id)
	if a == null:
		return "PARTY_NO_ONE"
	if party.has(id):
		return "PARTY_ALREADY"
	if party.size() + 1 >= max_party_size():
		return "PARTY_FULL"
	if a.owned:
		_join(a, 0, t)
		return ""
	if not a.online or not a.in_world:
		return "PARTY_AWAY"
	if a.task == &"craft":
		return "PARTY_BUSY"
	if refusals.get(id, -1.0) > t:
		return "PARTY_REFUSED"
	if pay > 0 and (player_wallet == null or not player_wallet.can_pay(pay)):
		return "PARTY_NO_SILVER"
	var free := _pf("free_accept", 0.3)
	if guilds and guilds.is_guildmate(id):
		free = maxf(free, guilds.party_free_accept())
	var chance := free + (1.0 - free) * clampf(float(pay) / maxf(1.0, expected_wage(a)), 0.0, 1.0)
	if rng.randf() >= chance:
		refusals[id] = t + _pf("refuse_minutes", 20.0) * 60.0
		a.add_log(t, "refused party")
		return "PARTY_REFUSED"
	_join(a, pay, t)
	return ""


func _join(a: Agent, pay: int, t: float) -> void:
	a.position = a.position_at(t)
	_release(a)
	party.append(a.id)
	party_pay[a.id] = pay
	if pay > 0:
		_pay_wage(a, pay)
		party_paid_until[a.id] = t + 3600.0
	a.in_world = true
	a.online = true
	_set_task(a, &"follow", t, 1.0)
	a.busy_until = t
	a.add_log(t, "joined party" + (" (%d/h)" % pay if pay > 0 else ""))
	party_changed.emit()


func _pay_wage(a: Agent, pay: int) -> void:
	player_wallet.pay(pay)
	a.wallet.add(pay)
	a.stats["earned"] += pay


func leave_party(id: StringName, t: float, reason_key: String = "") -> void:
	var a: Agent = by_id.get(id)
	if a == null or not party.has(id):
		return
	party.erase(id)
	party_pay.erase(id)
	party_paid_until.erase(id)
	a.position = a.position_at(t)
	_release(a)
	a.add_log(t, "left party")
	if a.owned:
		_owned_plan(a, t)
	else:
		_travel(a, t, _market_pos(a), "market")
	if not reason_key.is_empty():
		party_event.emit(reason_key, a.display_name)
	party_changed.emit()


func dissolve_party(t: float) -> void:
	for id in party.duplicate():
		leave_party(id, t)


func _party_step(a: Agent, t: float) -> void:
	a.position = a.position_at(t)
	if a.task == &"gather":
		_finish_gather(a, t)
	if not a.owned:
		var pay: int = party_pay.get(a.id, 0)
		if pay > 0 and t >= party_paid_until.get(a.id, t):
			if player_wallet and player_wallet.can_pay(pay):
				_pay_wage(a, pay)
				party_paid_until[a.id] = party_paid_until.get(a.id, t) + 3600.0
			else:
				leave_party(a.id, t, "PARTY_LEFT_UNPAID")
				return
		elif pay == 0 and t >= a.session_end:
			leave_party(a.id, t, "PARTY_LEFT_TIME")
			return
	var slot := _party_slot(a)
	if not _detailed: # fast-forward: just stay with the leader
		a.route = PackedVector3Array()
		a.position = slot
		_set_task(a, &"follow", t, 30.0)
		return
	if a.task == &"travel" and _nodes.has(a.task_info):
		var uid := a.task_info
		if _nodes[uid].position.distance_to(leader_pos) <= _pf("gather_radius", 10.0) + 2.0 and _party_gather_at(a, t, uid):
			return
		_reserved.erase(uid)
	if a.kind == &"gather" and t - _leader_moved_at > _pf("leader_still_seconds", 1.5) \
			and _best_tool(a) != &"" and _free_units(a, _gather_item(a)) > 0:
		var node := _party_node(a)
		if node:
			_reserved[node.uid] = a.id
			var to := node.position + (a.position - node.position).normalized() * 1.4
			_walk(a, t, to, node.uid, -1.0)
			return
	if Vector2(a.position.x - slot.x, a.position.z - slot.z).length() > 0.8:
		_walk(a, t, slot, "", _pf("replan_seconds", 0.5))
	else:
		a.route = PackedVector3Array()
		_set_task(a, &"follow", t, 1.0)
		a.busy_until = t + _pf("replan_seconds", 0.5)


## Party walk at follow speed. `replan` > 0 ends the step early (keeps following).
func _walk(a: Agent, t: float, to: Vector3, info: String, replan: float) -> void:
	a.route = _route(a, to)
	var dur := maxf(0.1, a.route_length() / _pf("follow_speed", 6.5))
	a.route_start = t
	a.route_end = t + dur
	a.task = &"travel" if not info.is_empty() else &"follow"
	a.task_info = info
	a.position = to
	a.busy_until = t + (minf(dur, replan) if replan > 0.0 else dur)


func _party_gather_at(a: Agent, t: float, uid: String) -> bool:
	var n: ResourceNodeState = _nodes.get(uid)
	var tool := _best_tool(a)
	if n == null or n.is_depleted() or tool == &"":
		return false
	var units := mini(mini(n.charges, int(_pf("gather_burst", 2))), _free_units(a, n.def.item) / n.def.yield_count)
	if units <= 0:
		return false
	var gt := Gathering.gather_time(n.def, data.item(tool), data.rule_float("tool_tier_speed_bonus", 0.15))
	_set_task(a, &"gather", t, gt * units, uid, units)
	return true


## Closest free node the member can work, near the leader.
func _party_node(a: Agent) -> ResourceNodeState:
	var tier := _gather_tier(a)
	var best: ResourceNodeState = null
	var best_d := INF
	var radius := _pf("gather_radius", 10.0)
	for n: ResourceNodeState in _nodes.values():
		if n.def.shape != a.node_shape or n.def.tier > tier or n.is_depleted() or _reserved.has(n.uid):
			continue
		if n.position.distance_to(leader_pos) > radius:
			continue
		var d := n.position.distance_to(a.position)
		if d < best_d:
			best_d = d
			best = n
	return best


## Formation spot around the leader.
func _party_slot(a: Agent) -> Vector3:
	var i := party.find(a.id)
	var ang := 2.4 + i * TAU / float(maxi(1, max_party_size() - 1))
	return leader_pos + Vector3(cos(ang), 0.0, sin(ang)) * _pf("follow_distance", 2.2)


## Price the member asks for one unit from its bag (own characters: free).
func member_price(a: Agent, item: StringName) -> int:
	if a.owned:
		return 0
	var m: CityMarket = _markets[a.city]
	var ref := m.reference_price(item)
	return maxi(1, roundi(maxf(float(a.beliefs.get(item, ref)), ref)))


## Moves up to `amount` of `item` from a party member's bag into `inv`, paying the
## member's price from `wallet`. Returns {error, moved, silver}.
func take_from_member(id: StringName, item: StringName, amount: int, inv: Inventory, wallet: Wallet) -> Dictionary:
	var a: Agent = by_id.get(id)
	if a == null or not party.has(id):
		return {"error": "PARTY_NO_ONE", "moved": 0, "silver": 0}
	var n := mini(amount, a.inventory.count_of(item))
	var price := member_price(a, item)
	if price > 0:
		n = mini(n, wallet.silver / price)
		if n <= 0:
			return {"error": "PARTY_NO_SILVER", "moved": 0, "silver": 0}
	if n <= 0:
		return {"error": "PARTY_NOTHING", "moved": 0, "silver": 0}
	var moved := n - inv.add(item, n)
	if moved <= 0:
		return {"error": "PARTY_BAG_FULL", "moved": 0, "silver": 0}
	a.inventory.remove(item, moved)
	var silver := moved * price
	if silver > 0:
		wallet.pay(silver)
		a.wallet.add(silver)
		a.stats["earned"] += silver
		_learn(a, item, float(price))
	return {"error": "", "moved": moved, "silver": silver}


# --- Hunting and fights ------------------------------------------------------------

func _hf(key: String, default: float) -> float:
	return float(_hunt_cfg.get(key, default))


## Outlaw profession (agents.json "pk": true).
func is_bandit(a: Agent) -> bool:
	return bool(_professions.get(a.profession, {}).get("pk", false)) and not a.owned


func _route(a: Agent, to: Vector3) -> PackedVector3Array:
	if map:
		return map.route(a.position, to)
	return data.cities[a.city].route(a.position, to)


## Monster camps of a city: its own (cities.json) plus wild camps within reach.
func _camps(city: StringName) -> Array[Dictionary]:
	var key := "%s:%d" % [city, wild_camps.size()]
	if _camp_cache.has(key):
		return _camp_cache[key]
	var c: CityDef = data.cities[city]
	var out: Array[Dictionary] = []
	out.append_array(c.camps)
	var reach := _hf("wild_camp_radius", 300.0)
	for w in wild_camps:
		var p: Vector3 = w["pos"]
		if Vector2(p.x - c.center.x, p.z - c.center.z).length() <= reach:
			out.append(w)
	_camp_cache[key] = out
	return out


## Gatherers keep away from monster camps (hunters handle those).
func _near_camp(a: Agent, p: Vector3) -> bool:
	var r := _hf("camp_avoid_radius", 9.0)
	for camp in _camps(a.city):
		var c: Vector3 = camp["pos"]
		if Vector2(p.x - c.x, p.z - c.z).length() < r:
			return true
	return false


## Camps an agent hunts at: hunters their own tier (or lower), bandits any camp in
## a lawless zone (where they also wait for victims).
func _hunt_camps(a: Agent) -> Array[int]:
	var camps := _camps(a.city)
	var out: Array[int] = []
	var bandit := is_bandit(a)
	# Hunters go where their skinning knife still takes the hides (their own tier at most).
	var want := clampi(_tool_tier(a), 1, a.tier) if a.tool_type != &"" else a.tier
	var m: CityMarket = _markets.get(a.city)
	var best_value := 0.0
	for i in camps.size():
		var c: Dictionary = camps[i]
		if bandit:
			if zones == null or zones.is_lawless(zones.zone_at(c["pos"])):
				out.append(i)
		elif int(c["tier"]) <= want and m:
			# Hunters go where the loot is worth most at their believed prices (D-371).
			var v := _camp_value(a, m, c)
			if v > best_value * 1.05:
				best_value = v
				out = [i]
			elif v >= best_value * 0.95:
				out.append(i)
		elif int(c["tier"]) == want:
			out.append(i)
	if out.is_empty() and not bandit:
		for i in camps.size():
			if int(camps[i]["tier"]) <= want:
				out.append(i)
	return out


## Expected silver of one kill at a camp: loot at the agent's beliefs plus coins.
func _camp_value(a: Agent, m: CityMarket, c: Dictionary) -> float:
	var def: MonsterDef = data.monsters.get(c["monster"])
	if def == null:
		return 0.0
	var tier := int(c["tier"])
	var v := (def.silver_min + def.silver_max) * 0.5 * tier
	for l: Dictionary in def.loot:
		var id := StringName("%s_t%d" % [l["item"], tier])
		if data.items.has(id):
			# Tanners' bids count (D-372); a pile the hunter can't sell is worth little.
			var price := maxf(_belief(a, m, id), m.book.best_buy(id))
			if _unsold(a, id) > int(_hf("stock_cap", 200)):
				price *= 0.1
			v += price * (float(l.get("min", 1)) + float(l.get("max", 1))) * 0.5
	return v * _kill_rate(def)


## Kills per trip compared with an average monster: weak game dies faster.
func _kill_rate(def: MonsterDef) -> float:
	return clampf(_hf("ref_hp", 500.0) / maxf(1.0, def.hp), _hf("kill_rate_min", 0.4), _hf("kill_rate_max", 3.0))


func _start_hunt(a: Agent, t: float) -> void:
	var camps := _hunt_camps(a)
	if camps.is_empty() or a.inventory.load_ratio() > _hf("bag_return_ratio", 0.7):
		_set_task(a, &"wait", t, _f("wait_seconds", 240.0))
		return
	var i := camps[rng.randi() % camps.size()]
	if not _detailed:
		_start_hunt_trip(a, t, i)
		return
	a.task_amount = rng.randi_range(int(_hf("patrol_legs_min", 3)), int(_hf("patrol_legs_max", 7)))
	_hunt_leg(a, t, i)


func _hunt_leg(a: Agent, t: float, camp_index: int) -> void:
	var c: Vector3 = _camps(a.city)[camp_index]["pos"]
	var ang := rng.randf() * TAU
	var r := rng.randf_range(13.0, 19.0) if is_bandit(a) else rng.randf_range(4.0, 9.0)
	var to := c + Vector3(cos(ang), 0.0, sin(ang)) * r
	if map and not map.is_walkable(to):
		to = c
	var legs := a.task_amount
	_travel(a, t, to, "hunt:%d" % camp_index)
	a.task_amount = legs


## End of a patrol stop: next leg, or home when done / the bag is full / time is up.
func _patrol(a: Agent, t: float) -> void:
	a.task_amount -= 1
	var parts := a.task_info.split(":")
	var camps := _camps(a.city)
	var i := int(parts[1]) if parts.size() > 1 else -1
	if a.task_amount <= 0 or i < 0 or i >= camps.size() or t >= a.session_end \
			or a.inventory.load_ratio() > _hf("bag_return_ratio", 0.7):
		_travel(a, t, _market_pos(a), "market")
		return
	_hunt_leg(a, t, i)


## Abstract hunt (fast-forward): a few kills worth of loot, as one trip event.
func _start_hunt_trip(a: Agent, t: float, camp_index: int) -> void:
	var camp: Dictionary = _camps(a.city)[camp_index]
	var def: MonsterDef = data.monsters.get(camp["monster"])
	if def == null or (def.loot.is_empty() and def.silver_max <= 0):
		_set_task(a, &"wait", t, _f("wait_seconds", 240.0))
		return
	var kills := maxi(1, roundi(rng.randi_range(int(_hf("trip_kills_min", 2)), int(_hf("trip_kills_max", 7))) * _kill_rate(def)))
	# Humanoids drop only coins (no cloth since D-383).
	var l: Dictionary = def.loot[0] if not def.loot.is_empty() else {}
	var item := StringName("%s_t%d" % [l["item"], camp["tier"]]) if not l.is_empty() else &""
	var count := 0
	if not l.is_empty():
		for k in kills:
			count += rng.randi_range(int(l.get("min", 1)), int(l.get("max", 1)))
		count = mini(count, _free_units(a, item))
	if bool(l.get("skin", false)): # hides need a skinning knife of the camp's tier
		if Skinning.best_knife(a.inventory, _knife_type(), int(camp["tier"])) == null:
			count = 0
		else:
			_wear_tool(a, count)
	var silver := 0
	for k in kills:
		silver += rng.randi_range(def.silver_min, def.silver_max) * int(camp["tier"])
	a.wallet.add(silver)
	a.stats["earned"] += silver
	a.in_world = false
	var minutes := rng.randf_range(_hf("trip_minutes_min", 20.0), _hf("trip_minutes_max", 45.0))
	_set_task(a, &"trip", t, minutes * 60.0, String(item), count)


## Called by AgentFighters when the agent starts fighting.
func begin_fight(a: Agent, t: float) -> void:
	a.position = a.position_at(t)
	if a.task == &"gather" or a.task == &"travel":
		_release(a)
	a.route = PackedVector3Array()
	a.task = &"fight"
	a.busy_until = NEVER


## Fight over: resume plans (`retreat`: badly hurt, go back to town).
func end_fight(a: Agent, t: float, retreat: bool) -> void:
	a.route = PackedVector3Array()
	if party.has(a.id):
		a.task = &"follow"
		a.task_info = ""
		a.busy_until = t
		return
	if retreat:
		_travel(a, t, _market_pos(a), "market")
		return
	if a.owned:
		_owned_plan(a, t)
	elif a.kind == &"hunt" and a.task_info.begins_with("hunt:"):
		_patrol(a, t)
	elif a.kind == &"gather":
		_after_gather(a, t)
	else:
		_travel(a, t, _market_pos(a), "market")


## The agent was killed: out of the world for a while, back in town afterwards.
func agent_died(a: Agent, t: float) -> void:
	if party.has(a.id):
		leave_party(a.id, t, "PARTY_LEFT_DIED")
	_release(a)
	a.add_log(t, "died")
	a.in_world = false
	_set_task(a, &"dead", t, float(data.combat.get("agent_combat", {}).get("respawn_seconds", 90.0)))


func _respawn(a: Agent, t: float) -> void:
	a.in_world = true
	a.online = true
	a.position = _market_pos(a)
	if a.owned:
		_owned_plan(a, t)
	else:
		_set_task(a, &"trade", t, _f("trade_seconds", 40.0))


## Adds missing professions to an older world (e.g. hunters after an update).
func ensure_professions(t: float) -> void:
	var have: Dictionary[String, int] = {} # "city:profession" -> count
	var top := 0
	for a in agents:
		var key := "%s:%s" % [a.city, a.profession]
		have[key] = have.get(key, 0) + 1
		if String(a.id).begins_with("a"):
			top = maxi(top, String(a.id).substr(1).to_int())
	if agents.filter(func(a: Agent) -> bool: return not a.owned).is_empty():
		return
	var names: Array = _cfg.get("names", [])
	for city_id in GameData.sorted_ids(_markets.keys()):
		var plan: Dictionary[StringName, int] = {}
		for prof in _profession_plan(_city_agents(city_id), city_id):
			plan[prof] = plan.get(prof, 0) + 1
		for prof: StringName in plan:
			if have.get("%s:%s" % [city_id, prof], 0) > 0:
				continue
			for k in plan[prof]:
				top += 1
				var a := _new_agent(StringName("a%d" % top), prof, city_id)
				a.display_name = str(names[(top - 1) % names.size()]) if not names.is_empty() else "Agent"
				_start_agent(a, k, t)
