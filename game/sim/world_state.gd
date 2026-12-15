class_name WorldState
extends RefCounted
## Everything that makes up one saved world: time, the player's characters (slots),
## resource nodes, markets, simulated players.
## Grows with each milestone (markets, agents, cities...). Serialization is
## versioned: bump SAVE_VERSION and add a step in SaveMigrations when the format changes.

const SAVE_VERSION := 7
## Economy (markets, agents) advances in slices of this many seconds, so long
## fast-forwards keep events roughly in time order.
const ECON_SLICE := 60.0
## A gap bigger than this means fast-forward: agents switch to abstract trips.
const DETAIL_MAX_GAP := 5.0
const SPAWN := Vector3(0, 0.1, 6)
const PK_MODES: Array[StringName] = [&"full", &"no_player", &"off"]

var data: GameData
var seed_value: int = 1
var sim_time: float = 0.0
## The player's characters in this world; one is active (controlled), the others
## live on as owned agents. Silver (player_wallet) is shared by all of them.
var characters: Array[PlayerCharacter] = []
var active_id: StringName = &""
## Name of the active character.
var player_name: String:
	get:
		var ch := active_character()
		return ch.display_name if ch else "Wędrowiec"
## Live position of the active character (the world scene writes it every frame).
var player_position: Vector3 = SPAWN
## The player is inside the instanced seat of their guild (M11b; not saved: a loaded
## game starts at the entrance). `player_position` stays at the entrance meanwhile.
var in_hall: bool = false
## Bag of the active character.
var player_inventory: Inventory
var nodes: Dictionary[String, ResourceNodeState] = {}
var player_wallet: Wallet
var markets: Dictionary[StringName, CityMarket] = {}
var population: AgentPopulation
## Players of "other sessions": never in the 3D world, trade on the markets (D-375).
var virtual: VirtualPopulation
## City contracts on the notice boards (M10c).
var contracts: ContractBoard
## Guilds of simulated players and the player's guild (M11a).
var guilds: GuildRegistry
## The player's crafting in progress (M10d): {recipe, station, city, left, done, batch, next_at} or {}.
var craft_job: Dictionary = {}
## Time up to which markets and agents were simulated.
var econ_time: float = 0.0
## Combat: the active character (unit "player") and the monsters.
var combat: CombatSystem
var monsters: MonsterManager
var player_unit: Combatant
## Riding state of the active character (mount in the equipment's mount slot).
var riding := Riding.new()
var _combat_time: float = 0.0
## Simulated players in combat (hunters, bandits, the party, attacked gatherers).
var fighters: AgentFighters
var zones: ZoneMap
## World setting: full (outlaws attack everyone in red/black zones), no_player
## (the player's characters are safe), off (no outlaws; red/black act like yellow).
var pk_mode: StringName = &"full":
	set(v):
		pk_mode = v if PK_MODES.has(v) else &"full"
		if combat:
			combat.pk_mode = pk_mode
## Open world terrain, sectors and paths (null without data/world.json).
var map: WorldMap
## Resource node ids per sector (Vector2i -> PackedStringArray), from WorldGen.
var sector_nodes: Dictionary = {}
## Node uids per chunk (Vector2i -> PackedStringArray): what the streamer shows with a chunk.
var chunk_nodes: Dictionary = {}
## Big rock formations placed by WorldGen in rock-rich ground far from cliffs, per chunk
## (Vector2i -> PackedFloat32Array of x, z, yaw, model index, scale). Deposits sit around them.
var rock_sites: Dictionary = {}
## Rocky ground patches per chunk (Vector2i -> PackedFloat32Array of x, z, radius):
## under formations and stone / ore deposits. Read by the terrain builder.
var rock_ground: Dictionary = {}
## Soft ground patches under clusters of plants (fiber, herbs), per chunk like rock_ground.
var soil_ground: Dictionary = {}
## Monster camps in the wilds (WorldGen): {monster, tier, pos, count, wild}.
var wild_camps: Array[Dictionary] = []
## Dropped bags: {id, pos, items (id -> count), owner, expires}.
var sacks: Array[Dictionary] = []
var _next_sack: int = 1
## Animals the player killed, lying with their hides until skinned (Skinning; not saved, like
## monsters): {id, unit, monster, tier, pos, items (id -> count), skin_time, expires}.
var carcasses: Array[Dictionary] = []
var _carcass_by_unit: Dictionary[StringName, Dictionary] = {}
var _next_carcass: int = 1
var _next_node_check: float = 0.0
var _node_list: Array[ResourceNodeState] = []
const NODE_CHECK := 3.0
var _node_cursor: int = 0

## The active character died (respawn with respawn_player()). `info`: {zone,
## durability_loss, sack (bool), killer (display name)}.
signal player_died(info: Dictionary)
## Sacks appeared / disappeared / changed.
signal sacks_changed
## Carcasses appeared / were skinned / rotted away.
signal carcasses_changed
## A city finished a building (M10b) and reached `level`.
signal city_grew(city: StringName, project: StringName, level: int)
## Goods were delivered to a city's construction.
signal city_progressed(city: StringName)
## A workshop of a city reached `level` (M10d).
signal station_upgraded(city: StringName, station: StringName, level: int)
## The player's crafting (M10d): one batch done / the job ended ("" = finished).
signal crafted(item: StringName, count: int, returned: int)
signal craft_stopped(reason: String)
## The player picked up a sack (items: id -> count taken).
signal sack_picked(items: Dictionary)
## A simulated player (or own character) fell: name, killer's name.
signal agent_fell(name: String, killer: String, owned: bool)
## Loot from a monster the player killed (items: id -> count actually added, lost: didn't fit).
signal player_looted(items: Dictionary, silver: int, lost: int)


func _init(game_data: GameData) -> void:
	data = game_data
	player_inventory = Inventory.new(data, data.rule_int("bag_slots", 30), data.rule_float("bag_capacity", 100.0))
	player_wallet = Wallet.new()
	_create_markets()


func _create_markets() -> void:
	markets.clear()
	for id in GameData.sorted_ids(data.cities.keys()):
		markets[id] = CityMarket.new(data.cities[id], data, player_wallet, seed_value)
		markets[id].growth.completed.connect(_on_city_grew.bind(id))
		markets[id].growth.progressed.connect(func() -> void: city_progressed.emit(id))
		markets[id].growth.station_upgraded.connect(func(st: StringName, lvl: int) -> void: station_upgraded.emit(id, st, lvl))
	population = AgentPopulation.new(data, nodes, markets, seed_value)
	population.player_wallet = player_wallet
	virtual = VirtualPopulation.new(data, population, markets, seed_value)
	contracts = ContractBoard.new(data, markets, seed_value)
	contracts.resident_name = _resident_name
	guilds = GuildRegistry.new(data, population, markets, player_wallet, seed_value)
	guilds.player_tier = player_tier
	population.guilds = guilds
	zones = ZoneMap.new(data)
	population.zones = zones
	_create_combat()


func _create_combat() -> void:
	combat = CombatSystem.new(data)
	combat.pk_mode = pk_mode
	monsters = MonsterManager.new(data, combat, seed_value)
	monsters.killed.connect(_on_monster_killed)
	combat.event.connect(_on_combat_event)
	player_unit = Combatant.new()
	player_unit.id = &"player"
	player_unit.team = &"player"
	combat.add(player_unit)
	for id: StringName in markets:
		monsters.spawn_camps(data.cities[id], sim_time)
	_attach_map()
	fighters = AgentFighters.new(data, population, combat, monsters, zones)
	fighters.character_of = character
	fighters.agent_died.connect(_on_agent_died)
	_combat_time = sim_time
	refresh_player_unit()


## Builds the open world (terrain, nodes, wild camps) from the seed. Call once
## before apply_dict / before playing; tests without it get a world without nodes.
func generate_world() -> void:
	map = WorldMap.new(data, seed_value) if not data.world.is_empty() else null
	zones.map = map
	WorldGen.populate(self)
	_attach_map()
	# Fresh population: gatherers settle where their resource grows (a loaded save
	# replaces the agents right after this anyway).
	population.fit_professions_to_map()
	virtual.populate(econ_time) # groups follow the biomes too


## Hands the map and the wild camps to the systems that move units around.
func _attach_map() -> void:
	zones.map = map
	population.map = map
	population.wild_camps = wild_camps
	guilds.seats.map = map
	guilds.seats.fit_entrances()
	monsters.map = map
	if not wild_camps.is_empty() and not monsters.has_wild:
		monsters.spawn_list(wild_camps, sim_time)
		monsters.has_wild = true


## Recomputes the player's combat stats and skills from the active character's gear.
func refresh_player_unit() -> void:
	var ch := active_character()
	if ch == null or player_unit == null:
		return
	var eq := ch.equipment
	var st := Loadout.stats(data, eq, ch.mastery)
	var ratio := player_unit.hp_ratio() if player_unit.max_hp > 0.0 else 1.0
	var u := player_unit
	u.display_name = ch.display_name
	u.max_hp = st["max_hp"]
	u.hp = clampf(u.max_hp * ratio, 1.0, u.max_hp) if u.alive else 0.0
	u.max_energy = st["max_energy"]
	u.energy = minf(u.energy, u.max_energy)
	u.energy_regen = st["energy_regen"]
	u.hp_regen = st["hp_regen"]
	u.hp_regen_ooc = float(data.combat.get("player", {}).get("hp_regen_ooc", 30.0))
	u.armor = st["armor"]
	u.resist = st["resist"]
	u.damage_pct = st["damage_pct"]
	u.speed_pct = st["speed_pct"]
	u.auto_skill = Loadout.auto_skill(data, eq)
	u.power = Loadout.weapon_power(data, eq)
	u.skill_power.clear()
	for sid in Loadout.buttons(data, eq, ch.skill_choices) + [u.auto_skill]:
		if sid != &"":
			u.skill_power[sid] = Loadout.skill_power(data, eq, data.skills[sid])


## The six skill buttons of the active character.
func player_skills() -> Array[StringName]:
	var ch := active_character()
	return Loadout.buttons(data, ch.equipment, ch.skill_choices) if ch else ([] as Array[StringName])


func respawn_player(t: float) -> void:
	player_unit.restore()
	combat.now = t
	# Respawn in the nearest city.
	var city: CityDef = data.cities.get(nearest_city(player_position))
	if city:
		player_position = market_spot(city)
	player_unit.position = player_position


func _on_combat_event(e: Dictionary) -> void:
	if (e["type"] == "damage" and e["id"] == &"player" and int(e.get("amount", 0)) > 0) \
			or (e["type"] == "cast" and e["id"] == &"player"):
		riding.reset() # thrown off by a hit; skills are used on foot
	if e["type"] == "death" and e["id"] == &"player":
		_on_player_death(e.get("killer", &""))
	elif e["type"] == "dash" and e["id"] == &"player":
		player_position = Vector3(e["to"].x, player_position.y, e["to"].z)


func _on_monster_killed(unit: Combatant, killer: StringName, loot: Dictionary, silver: int, skins: Dictionary) -> void:
	var p0 := Perf.now()
	_monster_killed(unit, killer, loot, silver, skins)
	Perf.add("zabicie potwora (łup, sława)", p0)


func _monster_killed(unit: Combatant, killer: StringName, loot: Dictionary, silver: int, skins: Dictionary) -> void:
	var mult := zones.loot_mult(zones.zone_at(unit.position))
	if mult != 1.0:
		for id: StringName in loot:
			loot[id] = ceili(int(loot[id]) * mult)
		for id: StringName in skins:
			skins[id] = ceili(int(skins[id]) * mult)
	_award_fame(killer, Mastery.kill_fame(data, monsters.def_of(unit.id).fame, monsters.tier_of(unit.id)))
	if killer == &"player":
		contracts.on_kill(monsters.def_of(unit.id).id, monsters.tier_of(unit.id))
	if killer != &"player":
		var a: Agent = population.by_id.get(killer)
		if a:
			for id: StringName in loot:
				a.inventory.add(id, int(loot[id]))
			a.wallet.add(silver)
			population.take_skins(a, skins, monsters.tier_of(unit.id))
		return
	if not skins.is_empty():
		add_carcass(unit.id, unit.position, monsters.def_of(unit.id), monsters.tier_of(unit.id), skins)
	var got := {}
	var lost := 0
	for id: StringName in loot:
		var left := player_inventory.add(id, int(loot[id]))
		lost += left
		if int(loot[id]) - left > 0:
			got[id] = int(loot[id]) - left
	if silver > 0:
		player_wallet.add(silver)
	player_looted.emit(got, silver, lost)


## Specialization fame for the active character: its own kills, and kills by
## party members while the player fights too.
func _award_fame(killer: StringName, fame: float) -> void:
	var ch := active_character()
	if ch == null or fame <= 0.0:
		return
	var share_s := float(data.combat.get("mastery", {}).get("party_share_seconds", 10.0))
	if killer == &"player" or (population.party.has(killer) and player_unit.in_combat(combat.now, share_s)):
		ch.mastery.award(ch.equipment, fame)
		refresh_player_unit()


# --- Death, zones and sacks ------------------------------------------------------------

func zone_at(pos: Vector3) -> StringName:
	return zones.zone_at(pos)


## Penalties for the active character's death: worn items lose durability (more
## in dangerous zones); in red/black zones the bag drops as a sack (unless PK is off).
func _on_player_death(killer: StringName) -> void:
	var ch := active_character()
	var zone := zones.zone_at(player_position)
	var loss := zones.durability_loss(zone)
	var info := {"zone": zone, "durability_loss": loss, "sack": false, "killer": _unit_name(killer), "mount_lost": &""}
	riding.reset()
	if ch:
		ch.equipment.damage_all(loss)
		if zones.bag_loss(zone, pk_mode) and ch.equipment.item_in(&"mount") != &"":
			info["mount_lost"] = ch.equipment.lose(&"mount") # the mount runs off in lawless lands
		if zones.bag_loss(zone, pk_mode) and player_inventory.used_slots() > 0:
			var sack := drop_sack(player_position, player_inventory, ch.id)
			info["sack"] = true
			_robbed_by(killer, sack)
	player_died.emit(info)


func _on_agent_died(a: Agent, killer: StringName, pos: Vector3) -> void:
	var zone := zones.zone_at(pos)
	var ch := character(a.id) if a.owned else null
	if ch:
		ch.equipment.damage_all(zones.durability_loss(zone))
	if zones.bag_loss(zone, pk_mode) and a.inventory.used_slots() > 0:
		_robbed_by(killer, drop_sack(pos, a.inventory, a.id))
	if a.owned or population.party.has(a.id) or killer == &"player":
		agent_fell.emit(a.display_name, _unit_name(killer), a.owned)
	if killer == &"player" and population.is_bandit(a):
		_award_fame(&"player", float(data.combat.get("mastery", {}).get("pk_fame", 60.0)) * a.tier)


## An outlaw who killed someone takes what fits from the dropped sack.
func _robbed_by(killer: StringName, sack: Dictionary) -> void:
	var b: Agent = population.by_id.get(killer)
	if b == null or not population.is_bandit(b) or sack.is_empty():
		return
	take_from_sack(sack, b.inventory)
	b.add_log(combat.now, "robbed someone")


func _unit_name(id: StringName) -> String:
	var u := combat.get_unit(id)
	if u == null:
		return ""
	var def := monsters.def_of(id)
	return tr_monster(def) if def else u.display_name


## Monster name key (translated by the presentation).
static func tr_monster(def: MonsterDef) -> String:
	return def.name_key()


## Moves everything from `inv` into a new sack on the ground. Returns the sack.
func drop_sack(pos: Vector3, inv: Inventory, owner: StringName) -> Dictionary:
	var items := {}
	for slot in inv.slots:
		if not slot.is_empty():
			items[slot["id"]] = int(items.get(slot["id"], 0)) + int(slot["count"])
	if items.is_empty():
		return {}
	inv.clear()
	var minutes := float(data.rules.get("zones", {}).get("sack_minutes", 30.0))
	var sack := {"id": _next_sack, "pos": Vector3(pos.x, 0.0, pos.z), "items": items, "owner": owner,
		"expires": sim_time + minutes * 60.0}
	_next_sack += 1
	sacks.append(sack)
	sacks_changed.emit()
	return sack


## A dead animal with hides on it lies at `pos` for skinning.carcass_seconds.
func add_carcass(unit_id: StringName, pos: Vector3, def: MonsterDef, tier: int, items: Dictionary) -> Dictionary:
	var c := {"id": _next_carcass, "unit": unit_id, "monster": def.id, "tier": tier,
		"pos": Vector3(pos.x, 0.0, pos.z), "items": items, "skin_time": maxf(0.5, def.skin_time),
		"expires": sim_time + float(data.rules.get("skinning", {}).get("carcass_seconds", 90.0))}
	_next_carcass += 1
	carcasses.append(c)
	if unit_id != &"":
		_carcass_by_unit[unit_id] = c
	carcasses_changed.emit()
	return c


## The carcass of a dead monster, or {} (none, skinned or rotted away).
func carcass_of(unit_id: StringName) -> Dictionary:
	return _carcass_by_unit.get(unit_id, {})


## Skins `c` into `inv` (call Skinning.check first): its hides move to the bag and the carcass
## is gone. Returns the items taken.
func skin_carcass(c: Dictionary, inv: Inventory) -> Dictionary:
	var taken := {}
	var items: Dictionary = c["items"]
	for id: StringName in items:
		var moved := int(items[id]) - inv.add(id, int(items[id]))
		if moved > 0:
			taken[id] = moved
	_remove_carcass(c)
	return taken


func _remove_carcass(c: Dictionary) -> void:
	carcasses.erase(c)
	if _carcass_by_unit.get(c["unit"], {}) == c:
		_carcass_by_unit.erase(c["unit"])
	carcasses_changed.emit()


func clear_carcasses() -> void:
	if carcasses.is_empty():
		return
	carcasses.clear()
	_carcass_by_unit.clear()
	carcasses_changed.emit()


func _update_carcasses(now: float) -> void:
	for c in carcasses.duplicate():
		if c["expires"] <= now:
			_remove_carcass(c)


## Moves what fits from a sack into `inv`; empty sacks disappear. Returns items taken.
func take_from_sack(sack: Dictionary, inv: Inventory) -> Dictionary:
	var taken := {}
	var items: Dictionary = sack["items"]
	for id: StringName in items.keys():
		var n := int(items[id])
		var moved := n - inv.add(id, n)
		if moved > 0:
			taken[id] = moved
			if moved >= n:
				items.erase(id)
			else:
				items[id] = n - moved
	if items.is_empty():
		sacks.erase(sack)
	sacks_changed.emit()
	return taken


func _update_sacks(now: float) -> void:
	var before := sacks.size()
	sacks.assign(sacks.filter(func(s: Dictionary) -> bool: return s["expires"] > now))
	var changed := sacks.size() != before
	if player_unit and player_unit.alive:
		var r := float(data.rules.get("zones", {}).get("sack_pickup_range", 1.8))
		for s in sacks.duplicate():
			var p: Vector3 = s["pos"]
			if Vector2(p.x - player_position.x, p.z - player_position.z).length() <= r:
				var taken := take_from_sack(s, player_inventory)
				if not taken.is_empty():
					sack_picked.emit(taken)
				changed = false # take_from_sack already signalled
	if changed:
		sacks_changed.emit()


## Repairs everything the active character wears, paying from shared silver.
## Returns "" or an error key.
func repair_gear() -> String:
	var ch := active_character()
	if ch == null:
		return "REPAIR_NOTHING"
	var cost := ch.equipment.repair_cost_all()
	if cost <= 0:
		return "REPAIR_NOTHING"
	if not player_wallet.can_pay(cost):
		return "REPAIR_NO_SILVER"
	player_wallet.pay(cost)
	ch.equipment.repair_all()
	refresh_player_unit()
	return ""


## Fresh world with one character (`look`: creator choices, see PlayerCharacter).
static func create_new(game_data: GameData, world_seed: int = 1, look: Dictionary = {}) -> WorldState:
	var w := WorldState.new(game_data)
	w.seed_value = world_seed
	w._create_markets() # reseed traders
	w.player_wallet.silver = game_data.rule_int("start_silver", 0)
	w._warm_up(0.0)
	w._activate(w.create_character(look, 0.0))
	w.refresh_player_unit()
	return w


## Highest tier of gear the active character has mastered (any weapon or tool line).
func player_tier() -> int:
	var ch := active_character()
	if ch == null:
		return 1
	var best := 0
	for type in Mastery.types(data):
		best = maxi(best, ch.mastery.level(type))
	var tier := 1
	for k in range(2, GameData.MAX_TIER + 1):
		if Mastery.required_level(data, k) <= best:
			tier = k
	return tier


# --- Characters ---------------------------------------------------------------------

func max_characters() -> int:
	return int(data.rules.get("characters", {}).get("max_slots", 4))


func active_character() -> PlayerCharacter:
	return character(active_id)


func character(id: StringName) -> PlayerCharacter:
	for ch in characters:
		if ch.id == id:
			return ch
	return null


## City whose walls contain `pos` (&"" = none).
func city_at(pos: Vector3) -> StringName:
	for id: StringName in markets:
		if data.cities[id].is_inside(pos):
			return id
	return &""


## Nearest city (by its centre) to `pos`.
func nearest_city(pos: Vector3) -> StringName:
	var best: StringName = home_city()
	var best_d := INF
	for id: StringName in markets:
		var c: Vector3 = data.cities[id].center
		var d := Vector2(pos.x - c.x, pos.z - c.z).length()
		if d < best_d:
			best_d = d
			best = id
	return best


## Market of the city the player is in (or the nearest one).
func local_market() -> CityMarket:
	return market(nearest_city(player_position))


# --- City growth (M10b) and contracts (M10c) ------------------------------------------

func _resident_name(city: StringName) -> String:
	var list := population.agents.filter(func(a: Agent) -> bool: return a.city == city and not a.owned)
	if list.is_empty():
		return ""
	return (list[contracts.rng.randi() % list.size()] as Agent).display_name


# --- Crafting with time (M10d) ---------------------------------------------------------

## Crafting time multiplier and return share of a workshop in the city the player is in.
func workshop_time_mult(station: StringName) -> float:
	var m := local_market()
	return m.growth.time_mult(station) if m and data.cities[m.city.id].is_inside(player_position) else 1.0


func workshop_level(station: StringName) -> int:
	var m := local_market()
	return m.growth.station_level(station) if m and data.cities[m.city.id].is_inside(player_position) else 1


func workshop_return(station: StringName) -> float:
	var m := local_market()
	return m.growth.craft_return(station) if m and data.cities[m.city.id].is_inside(player_position) else 0.0


## Starts crafting `times` batches of a recipe at its station (one batch per recipe
## time x the workshop's multiplier). Returns "" or an error key.
## Silver the local station charges for one batch of a recipe (D-379).
func station_fee(recipe_id: StringName, times: int = 1) -> int:
	var m: CityMarket = markets.get(nearest_city(player_position))
	return m.station_fee_for(data.recipes.get(recipe_id), times) if m else 0


func start_craft(recipe_id: StringName, times: int, t: float) -> String:
	var r: RecipeDef = data.recipes.get(recipe_id)
	if r == null or times <= 0:
		return "CRAFT_ERR_NOTHING"
	if Crafting.max_craftable(player_inventory, r) < 1:
		return "CRAFT_ERR_MISSING"
	if not player_wallet.can_pay(station_fee(recipe_id)):
		return "CRAFT_ERR_NO_FEE"
	var batch := maxf(0.2, r.time * workshop_time_mult(r.station))
	craft_job = {"recipe": recipe_id, "station": r.station, "city": nearest_city(player_position), "left": times,
		"done": 0, "batch": batch, "next_at": t + batch}
	return ""


func cancel_craft(reason: String = "CRAFT_STOPPED") -> void:
	if craft_job.is_empty():
		return
	craft_job = {}
	craft_stopped.emit(reason)


## 0..1 progress of the current batch.
func craft_fraction(t: float) -> float:
	if craft_job.is_empty():
		return 0.0
	return clampf(1.0 - (float(craft_job["next_at"]) - t) / float(craft_job["batch"]), 0.0, 1.0)


func _update_craft(now: float) -> void:
	if craft_job.is_empty():
		return
	var city: CityDef = data.cities.get(craft_job["city"])
	if city and city.station_pos(craft_job["station"]).distance_to(Vector3(player_position.x, 0, player_position.z)) > data.rule_float("station_range", 4.0) + 2.5:
		cancel_craft("CRAFT_STOPPED_AWAY")
		return
	var r: RecipeDef = data.recipes[craft_job["recipe"]]
	var rate := workshop_return(r.station)
	var m: CityMarket = markets.get(craft_job["city"])
	while not craft_job.is_empty() and now >= float(craft_job["next_at"]):
		if m and not player_wallet.can_pay(m.station_fee_for(r)):
			cancel_craft("CRAFT_ERR_NO_FEE")
			return
		var before := {}
		for id: StringName in r.inputs:
			before[id] = player_inventory.count_of(id)
		var err := Crafting.craft(player_inventory, r, 1, rate, randf())
		if not err.is_empty():
			cancel_craft(err)
			return
		if m:
			m.charge_station(player_wallet, r)
		var back := 0
		for id: StringName in r.inputs:
			back += player_inventory.count_of(id) - (int(before[id]) - r.inputs[id])
		var out_id: StringName = r.outputs.keys()[0]
		crafted.emit(out_id, r.outputs[out_id], back)
		craft_job["done"] = int(craft_job["done"]) + 1
		craft_job["left"] = int(craft_job["left"]) - 1
		if int(craft_job["left"]) <= 0:
			craft_job = {}
			craft_stopped.emit("")
			return
		craft_job["next_at"] = float(craft_job["next_at"]) + float(craft_job["batch"])


## Accepts / turns in a contract at the local city's board.
func accept_contract(id: int) -> String:
	return contracts.accept(id, sim_time)


func turn_in_contract(id: int) -> Dictionary:
	return contracts.turn_in(id, nearest_city(player_position), player_inventory, player_wallet)


func _on_city_grew(project: StringName, city_id: StringName) -> void:
	var g := markets[city_id].growth
	population.grow_city(city_id, econ_time)
	city_grew.emit(city_id, project, g.level())


## Effect of the buildings of the city the player stands in (`default` outside the walls).
func town_effect(key: String, default: float) -> float:
	var id := nearest_city(player_position)
	if not data.cities[id].is_inside(player_position):
		return default
	return markets[id].growth.effect(key)


## Delivers up to `amount` of `item` from the bag to the local city's construction.
## Result: {error, delivered, silver}.
func deliver_to_project(item: StringName, amount: int) -> Dictionary:
	var m := local_market()
	if m == null or m.growth.current().is_empty():
		return {"error": "BUILD_ERR_NOTHING", "delivered": 0, "silver": 0}
	var n := mini(mini(amount, player_inventory.count_of(item)), m.growth.remaining(item))
	if n <= 0:
		return {"error": "BUILD_ERR_NOT_NEEDED", "delivered": 0, "silver": 0}
	var unit := m.growth.price(item)
	player_inventory.remove(item, n)
	player_wallet.add(unit * n)
	m.treasury -= unit * n # the city pays (D-369)
	m.growth.deliver(item, n)
	return {"error": "", "delivered": n, "silver": unit * n}


## The starting city (new characters, the default spawn): rules "start_city", else
## the first city by id.
func home_city() -> StringName:
	var start := StringName(str(data.rules.get("start_city", "")))
	if markets.has(start):
		return start
	var ids := GameData.sorted_ids(markets.keys())
	return ids[0] if not ids.is_empty() else &""


## Where a new character of `city` appears: the classic spawn in the start city,
## else in front of the city's market (D-384).
func start_position(city: StringName) -> Vector3:
	var def: CityDef = data.cities.get(city)
	if def == null or city == home_city():
		return SPAWN
	return market_spot(def)


## On the market square, a few metres in front of the market's door (markets of
## turned layouts face other ways; a fixed +z offset stood inside the building).
func market_spot(city: CityDef) -> Vector3:
	var front: Vector3 = city.station_front.get(&"market", Vector3(0, 0, 1))
	return city.station_pos(&"market") + front * 6.0 + Vector3(0, SPAWN.y, 0)


## New character with the start kit at the spawn point of the chosen city (look "city"). While another character
## is active, the new one starts living in the world (resting). Null if slots are full.
func create_character(look: Dictionary, t: float) -> PlayerCharacter:
	if characters.size() >= max_characters():
		return null
	var ch := PlayerCharacter.new(data)
	var n := 1
	while character(StringName("c%d" % n)) != null:
		n += 1
	ch.id = StringName("c%d" % n)
	ch.apply_look(look)
	var city := StringName(str(look.get("city", "")))
	ch.home = city if markets.has(city) else home_city()
	ch.position = start_position(ch.home) + Vector3(n - 1, 0, 0)
	ch.created_at = t
	for e: Dictionary in data.rules.get("start_kit", []):
		ch.inventory.add(StringName(e["item"]), int(e.get("count", 1)))
	ch.wear_start_gear(data)
	characters.append(ch)
	if active_id != &"":
		population.add_owned(ch, nearest_city(ch.position), t)
	return ch


## Makes character `id` the controlled one; the previous one stays in the world as
## an owned agent where it stood. The party is dissolved.
func switch_to(id: StringName, t: float) -> bool:
	var ch := character(id)
	if ch == null or id == active_id:
		return false
	population.dissolve_party(t)
	var old := active_character()
	if old:
		old.position = player_position
		population.add_owned(old, nearest_city(old.position), t)
	var a := population.remove_owned(id, t)
	if a:
		ch.position = Vector3(a.position.x, SPAWN.y, a.position.z)
	_activate(ch)
	return true


func _activate(ch: PlayerCharacter) -> void:
	riding.reset()
	active_id = ch.id
	player_inventory = ch.inventory
	player_position = ch.position
	if player_unit:
		player_unit.restore()
		refresh_player_unit()
		player_unit.hp = player_unit.max_hp
		player_unit.position = player_position


## Deletes an inactive character; its bag goes to the town storage.
func delete_character(id: StringName, t: float) -> bool:
	var ch := character(id)
	if ch == null or id == active_id:
		return false
	population.remove_owned(id, t)
	var m := market(nearest_city(ch.position))
	for slot in ch.inventory.slots:
		if not slot.is_empty() and m:
			m.deposit(MarketOrder.PLAYER, slot["id"], int(slot["count"]))
	characters.erase(ch)
	return true


func set_activity(id: StringName, activity: StringName, t: float) -> void:
	var ch := character(id)
	if ch == null or not PlayerCharacter.ACTIVITIES.has(activity):
		return
	ch.activity = activity
	var a: Agent = population.by_id.get(id)
	if a and a.owned:
		population.set_activity(a, activity, t)


## Rows for character lists: {id, name, color, activity, active, status}.
func character_summaries() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for ch in characters:
		var a: Agent = population.by_id.get(ch.id)
		out.append({
			"id": ch.id, "name": ch.display_name, "color": ch.color, "activity": ch.activity,
			"active": ch.id == active_id, "status": population.describe_task(a) if a else "",
			"height": ch.height, "build": ch.build, "portrait": ch.portrait, "equipment": ch.equipment.to_dict(),
		})
	return out


## The same rows read from a save file (main menu, no world loaded).
static func summaries_from_save(d: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var active := str(d.get("player", {}).get("active", ""))
	for cd: Dictionary in d.get("characters", []):
		out.append({
			"id": StringName(str(cd.get("id", ""))), "name": str(cd.get("name", "?")),
			"color": Color.from_string(str(cd.get("color", "3d6fb6")), Color("3d6fb6")),
			"activity": StringName(str(cd.get("activity", "rest"))),
			"active": str(cd.get("id", "")) == active, "status": "",
			"height": float(cd.get("height", 1.0)), "build": float(cd.get("build", 1.0)),
			"portrait": clampi(int(cd.get("portrait", 1)), 1, PlayerCharacter.PORTRAITS),
			"equipment": (cd.get("equipment", {}) as Dictionary).duplicate(),
			"home": StringName(str(cd.get("home", ""))),
		})
	return out


## Owned agents must match the inactive characters (after loading or old saves).
func _sync_owned(t: float) -> void:
	for a in population.agents.duplicate():
		if a.owned and (a.id == active_id or character(a.id) == null):
			population.remove_owned(a.id, t)
	for ch in characters:
		if ch.id == active_id:
			continue
		var a: Agent = population.by_id.get(ch.id)
		if a and a.owned:
			a.inventory = ch.inventory
			a.display_name = ch.display_name
		else:
			population.add_owned(ch, nearest_city(ch.position), t)


func add_node(uid: String, def: NodeDef, pos: Vector3) -> ResourceNodeState:
	var n := ResourceNodeState.new(uid, def, pos)
	n.bonus = zones.gather_bonus(zones.zone_at(pos))
	nodes[uid] = n
	_node_list.clear()
	return n


## Advance world-level timers (respawns). Called on sim ticks.
func update(now: float) -> void:
	sim_time = now
	# Respawns: each node is checked every NODE_CHECK seconds, a slice per tick
	# (thousands of nodes in the open world).
	if _node_list.size() != nodes.size():
		_node_list.assign(nodes.values())
		_node_cursor = 0
	var dt := clampf(now - _next_node_check, 0.0, 1.0)
	_next_node_check = now
	var count := mini(_node_list.size(), ceili(_node_list.size() * dt / NODE_CHECK) + 1) if not _node_list.is_empty() else 0
	var p0 := Perf.now()
	for k in count:
		_node_cursor = (_node_cursor + 1) % _node_list.size()
		(_node_list[_node_cursor] as ResourceNodeState).update(now)
	Perf.add("sim: węzły", p0)
	var detailed := now - econ_time <= DETAIL_MAX_GAP
	population.set_leader(player_position, now)
	_update_riding(now)
	_update_craft(now)
	_update_combat(now)
	_update_sacks(now)
	_update_carcasses(now)
	var p1 := Perf.now()
	var t := econ_time
	while t < now:
		t = minf(t + ECON_SLICE, now)
		for m: CityMarket in markets.values():
			m.update(t)
		population.update(t, detailed)
		virtual.update(t)
		guilds.update(t)
	contracts.update(now)
	Perf.add("sim: gospodarka i agenci", p1)
	econ_time = maxf(econ_time, now)


# --- Potions ---------------------------------------------------------------------------

## Drinks the potion in quick slot `index` (0/1) from the bag. Returns "" or an error key.
func drink_potion(index: int, t: float) -> String:
	var ch := active_character()
	if ch == null or not player_unit.alive or index < 0 or index >= ch.equipment.potions.size():
		return "POTION_EMPTY"
	var id := ch.equipment.potions[index]
	if id == &"":
		return "POTION_EMPTY"
	if player_inventory.count_of(id) <= 0:
		return "POTION_NONE_LEFT"
	if potion_cooldown_left(index, t) > 0.0:
		return "POTION_COOLDOWN"
	var def := data.item(id)
	var cfg: Dictionary = data.combat.get("potions", {})
	var effects: Array = cfg.get("types", {}).get(String(def.gear_type), [])
	player_inventory.remove(id, 1)
	combat.now = maxf(combat.now, t)
	combat.apply_self(player_unit, effects, Loadout.tier_mult(data, def.tier),
		1.0 + float(cfg.get("buff_per_tier", 0.1)) * (def.tier - 1))
	player_unit.cooldowns[StringName("potion_%d" % index)] = t + float(cfg.get("cooldown", 30.0))
	return ""


func potion_cooldown_left(index: int, t: float) -> float:
	return player_unit.cooldown_left(StringName("potion_%d" % index), t)


# --- Riding ----------------------------------------------------------------------------

## The active character's usable mount, or null.
func player_mount() -> ItemDef:
	var ch := active_character()
	return ch.equipment.mount_def() if ch else null


## Mount button: starts getting on (short cast) or gets off. Returns "" or an error key.
func toggle_mount(t: float) -> String:
	if in_hall:
		return "MOUNT_NONE"
	if riding.mounted or riding.casting():
		riding.reset()
		return ""
	if player_mount() == null:
		return "MOUNT_NONE"
	if not player_unit.alive:
		return "MOUNT_NONE"
	if player_unit.in_combat(t, float(data.rules.get("mount_combat_lock", 4.0))):
		return "MOUNT_IN_COMBAT"
	riding.start(t, player_position)
	return ""


# --- Guild seat (M11b) -------------------------------------------------------------

## Why the player cannot walk into the seat of their guild now ("" = can).
func guild_enter_error() -> String:
	var g := guilds.player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if not g.has_entrance:
		return "GUILD_SEAT_ERR_NO_ENTRANCE"
	if not player_unit.alive:
		return "GUILD_SEAT_ERR_FAR"
	if Vector2(player_position.x - g.entrance.x, player_position.z - g.entrance.z).length() > guilds.seats.enter_range() + 1.5:
		return "GUILD_SEAT_ERR_FAR"
	if player_unit.in_combat(sim_time, guilds.seats.combat_lock()):
		return "GUILD_SEAT_ERR_COMBAT"
	return ""


## The player walks through the entrance: inside the seat nothing of the world can
## reach them (the simulation keeps them at the door).
func guild_enter() -> String:
	var err := guild_enter_error()
	if not err.is_empty():
		return err
	riding.reset()
	if not craft_job.is_empty():
		cancel_craft()
	in_hall = true
	player_unit.hidden = true
	player_unit.target = &""
	return ""


func guild_leave() -> void:
	in_hall = false
	if player_unit:
		player_unit.hidden = false


## Fast travel to the entrance of the player's guild. Returns "" (the player now
## stands at the entrance) or the reason key.
func guild_travel(t: float) -> String:
	var g := guilds.player_guild()
	if in_hall:
		return "GUILD_TRAVEL_ERR_INSIDE"
	if not player_unit.alive:
		return "GUILD_TRAVEL_ERR_COMBAT"
	if player_unit.in_combat(t, guilds.seats.combat_lock()):
		return "GUILD_TRAVEL_ERR_COMBAT"
	var err := guilds.seats.travel(g, player_position, player_inventory, player_wallet, t)
	if not err.is_empty():
		return err
	riding.reset()
	if not craft_job.is_empty():
		cancel_craft()
	player_position = guild_door_spot(g)
	player_unit.position = player_position
	return ""


## Where the player stands in front of a guild's entrance.
func guild_door_spot(g: Guild) -> Vector3:
	var p := g.entrance + Vector3(0, 0, 2.2)
	if map:
		p = map.nearest_open(p)
	return Vector3(p.x, player_position.y, p.z)


## Movement multiplier from riding (1 on foot).
func ride_speed() -> float:
	var m := player_mount()
	return m.ride_speed if riding.mounted and m else 1.0


func _update_riding(now: float) -> void:
	if (riding.mounted or riding.casting()) and player_mount() == null:
		riding.reset() # mount taken off or broken
	riding.update(now, player_position)


func _update_combat(now: float) -> void:
	var dt := now - _combat_time
	_combat_time = now
	if dt > DETAIL_MAX_GAP or dt < 0.0: # fast-forward / time jump: no fights
		combat.pending.clear()
		combat.now = now
		monsters.reset_all()
		fighters.reset_all(now)
		clear_carcasses() # the animals are back on their feet
		if player_unit.alive:
			player_unit.hp = player_unit.max_hp
		return
	player_unit.position = player_position
	var rest := guilds.seats.effect(guilds.player_guild(), "seat_regen_mult") if in_hall else town_effect("hp_regen_ooc_mult", 1.0)
	player_unit.hp_regen_ooc = float(data.combat.get("player", {}).get("hp_regen_ooc", 30.0)) * rest
	var p0 := Perf.now()
	combat.update(now)
	Perf.add("sim: walka (z reakcjami)", p0)
	p0 = Perf.now()
	monsters.update(now, dt)
	Perf.add("sim: potwory", p0)
	p0 = Perf.now()
	fighters.update(now, dt)
	Perf.add("sim: walczący", p0)


## New population that has already lived a few hours before `at` (abstract mode),
## so the market has orders and price history from the start.
func _warm_up(at: float) -> void:
	var hours := float(data.agents.get("warmup_hours", 0.0))
	var start := at - hours * 3600.0
	for m: CityMarket in markets.values():
		m.traders.next_step = start
		m.buyer.next_step = start
		m.growth.next_step = start
		m.now = start
	population.populate(start)
	virtual.populate(start)
	guilds.populate(start)
	econ_time = start
	update(at)


func market(city: StringName) -> CityMarket:
	return markets.get(city)


func to_dict() -> Dictionary:
	var node_states := {}
	for uid: String in nodes:
		var n := nodes[uid]
		if n.charges != n.def.charges: # only store changed nodes
			node_states[uid] = n.to_dict()
	var ch := active_character()
	if ch:
		ch.position = player_position
	var char_list := []
	for c in characters:
		char_list.append(c.to_dict())
	var market_states := {}
	for id: StringName in markets:
		market_states[String(id)] = markets[id].to_dict()
	return {
		"version": SAVE_VERSION,
		"seed": seed_value,
		"sim_time": sim_time,
		"player": {"silver": player_wallet.silver, "active": String(active_id)},
		"characters": char_list,
		"nodes": node_states,
		"markets": market_states,
		"agents": population.to_dict(),
		"virtual": virtual.to_dict(),
		"contracts": contracts.to_dict(),
		"guilds": guilds.to_dict(),
		"econ_time": econ_time,
		"world": {"pk_mode": String(pk_mode)},
		"sacks": _sacks_to_list(),
	}


func _sacks_to_list() -> Array:
	var out := []
	for s in sacks:
		var items := {}
		for id: StringName in s["items"]:
			items[String(id)] = s["items"][id]
		out.append({"pos": [snappedf(s["pos"].x, 0.01), snappedf(s["pos"].z, 0.01)], "items": items,
			"owner": String(s["owner"]), "expires": s["expires"]})
	return out


func _sacks_from_list(list: Array) -> void:
	sacks.clear()
	for sd: Dictionary in list:
		var items := {}
		var raw: Dictionary = sd.get("items", {})
		for k: String in raw:
			if data.items.has(StringName(k)) and int(raw[k]) > 0:
				items[StringName(k)] = int(raw[k])
		if items.is_empty():
			continue
		var p: Array = sd.get("pos", [0, 0])
		sacks.append({"id": _next_sack, "pos": Vector3(float(p[0]), 0.0, float(p[1])), "items": items,
			"owner": StringName(str(sd.get("owner", ""))), "expires": float(sd.get("expires", 0.0))})
		_next_sack += 1
	sacks_changed.emit()


## Applies saved data on top of a world whose nodes were already placed
## (node placement is deterministic from the seed). Input must be migrated.
func apply_dict(d: Dictionary) -> void:
	var old_seed := seed_value
	seed_value = int(d.get("seed", seed_value))
	if seed_value != old_seed:
		_create_markets()
	sim_time = float(d.get("sim_time", 0.0))
	clear_carcasses()
	pk_mode = StringName(str(d.get("world", {}).get("pk_mode", "full")))
	_sacks_from_list(d.get("sacks", []))
	_combat_time = sim_time
	combat.now = sim_time
	var p: Dictionary = d.get("player", {})
	characters.clear()
	for cd: Dictionary in d.get("characters", []):
		var c := PlayerCharacter.new(data)
		c.load_dict(cd)
		characters.append(c)
	if characters.is_empty():
		var c := PlayerCharacter.new(data)
		c.id = &"c1"
		characters.append(c)
	var active := character(StringName(str(p.get("active", ""))))
	_activate(active if active else characters[0])
	var home: CityDef = data.cities.get(nearest_city(player_position))
	if home and home.is_inside(player_position) and home.nav().is_blocked(player_position):
		player_position = market_spot(home) # saved inside a (new) building
	player_unit.position = player_position
	player_wallet.silver = int(p.get("silver", 0))
	player_wallet.changed.emit()
	var saved_markets: Dictionary = d.get("markets", {})
	for id: StringName in markets:
		if saved_markets.has(String(id)):
			markets[id].load_dict(saved_markets[String(id)])
	var saved_agents: Dictionary = d.get("agents", {})
	if saved_agents.get("agents", []).is_empty():
		_warm_up(sim_time) # older world: simulated players move in now
	else:
		population.load_dict(saved_agents)
		econ_time = float(d.get("econ_time", sim_time))
		virtual.load_dict(d.get("virtual", {}), econ_time)
		population.ensure_professions(econ_time)
	var saved_nodes: Dictionary = d.get("nodes", {})
	for uid: String in nodes:
		if saved_nodes.has(uid):
			nodes[uid].load_dict(saved_nodes[uid])
		else:
			nodes[uid].refill()
	_sync_owned(econ_time)
	contracts.next_refresh = sim_time # older save: the boards fill up now
	contracts.load_dict(d.get("contracts", {}))
	var saved_guilds: Dictionary = d.get("guilds", {})
	if saved_guilds.get("guilds", []).is_empty():
		guilds.populate(econ_time) # older save: the simulated guilds are founded now
	else:
		guilds.load_dict(saved_guilds)
	guilds.seats.fit_entrances() # save from before the seats (M11b)
	guild_leave()
