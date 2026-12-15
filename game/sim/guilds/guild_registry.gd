class_name GuildRegistry
extends RefCounted
## Guilds of the world (M11a, data/guilds.json): simulated guilds tied to their home
## city and the player's guild. Once a day every guild takes dues (a share of each
## member's net market income), promotes members and simulated guilds refill from
## guildless residents. The player founds a guild or joins a simulated one, invites
## simulated players (they weigh the guild's renown) and manages the treasury.
##
## Player actions return "" on success or a localization key with the reason.

signal changed
## Something the player should hear about (HUD toast): key + format arguments.
signal notice(key: String, args: Array)

const PLAYER := Guild.PLAYER
const DAY := 86400.0

var data: GameData
var population: AgentPopulation
var markets: Dictionary[StringName, CityMarket]
var player_wallet: Wallet
## Highest tier the player's active character has mastered (1..MAX_TIER); set by the world.
var player_tier: Callable
var guilds: Dictionary[StringName, Guild] = {}
## member id -> guild id
var of_member: Dictionary[StringName, StringName] = {}
## Silver the player earned minus spent on the markets (what the player's dues are taken from).
var player_net: int = 0
## The player cannot join a guild before this time (after leaving one).
var cooldown_until: float = 0.0
## agent id -> time until which it will not listen to another invitation.
var refusals: Dictionary[StringName, float] = {}
var rng := RandomNumberGenerator.new()
## Seats of the guilds: entrance, buildings, storehouse, fast travel (M11b).
var seats: GuildSeats

var _cfg: Dictionary
var _day: int = 0
var _next_id: int = 1


func _init(game_data: GameData, agents: AgentPopulation, city_markets: Dictionary[StringName, CityMarket], wallet: Wallet, world_seed: int) -> void:
	data = game_data
	population = agents
	markets = city_markets
	player_wallet = wallet
	_cfg = game_data.guilds
	rng.seed = hash([world_seed, "guilds"])
	seats = GuildSeats.new(self, game_data)
	for m: CityMarket in markets.values():
		m.player_settled.connect(_on_player_settled)


func _on_player_settled(silver: int, sold: bool) -> void:
	player_net += silver if sold else -silver


# --- Rules from data ---------------------------------------------------------------

func _f(group: String, key: String, default: float) -> float:
	return float(_cfg.get(group, {}).get(key, default))


## Member limit: of a guild (its hall decides), or the highest any guild can reach.
func max_members(g: Guild = null) -> int:
	var top := int(_cfg.get("max_members", 30))
	return mini(top, int(seats.effect(g, "max_members"))) if g else top


## Wage multiplier and free-invitation chance of the player's guild members in the party.
func party_wage_mult() -> float:
	return seats.effect(player_guild(), "party_wage_mult")


func party_free_accept() -> float:
	return seats.effect(player_guild(), "party_free_accept")


func found_cost() -> int:
	return int(_cfg.get("found_cost", 5000))


func max_dues() -> float:
	return _f("dues", "max", 0.1)


func dues_step() -> float:
	return maxf(0.001, _f("dues", "step", 0.01))


func max_officers(g: Guild) -> int:
	return maxi(1, g.members.size() / maxi(1, int(_f("promotion", "members_per_officer", 5.0))))


static func rank_key(rank: int) -> String:
	return "GUILD_RANK_" + ["RECRUIT", "MEMBER", "OFFICER", "MASTER"][clampi(rank, 0, 3)]


## Display name: simulated guilds are localized, the player's guild has a typed name.
static func guild_name(g: Guild) -> String:
	return g.custom_name if not g.custom_name.is_empty() else TranslationServer.translate(g.name_key())


# --- Queries -----------------------------------------------------------------------

func guild_of(member: StringName) -> Guild:
	return guilds.get(of_member.get(member, &""))


func player_guild() -> Guild:
	return guild_of(PLAYER)


## "[TAG]" shown next to a member's name ("" without a guild).
func tag_of(member: StringName) -> String:
	var g := guild_of(member)
	return g.tag if g else ""


func is_guildmate(agent_id: StringName) -> bool:
	var g := player_guild()
	return g != null and g.has(agent_id)


func guilds_of_city(city: StringName) -> Array[Guild]:
	var out: Array[Guild] = []
	for id in GameData.sorted_ids(guilds.keys()):
		if guilds[id].city == city:
			out.append(guilds[id])
	return out


func member_name(member: StringName) -> String:
	if member == PLAYER:
		return TranslationServer.translate("GUILD_YOU")
	var a: Agent = population.by_id.get(member)
	return a.display_name if a else String(member)


func member_tier(member: StringName) -> int:
	if member == PLAYER:
		return clampi(int(player_tier.call()), 1, GameData.MAX_TIER) if player_tier.is_valid() else 1
	var a: Agent = population.by_id.get(member)
	return a.tier if a else 1


## How much a guild counts in the world: members, their tiers, treasury and age.
func renown(g: Guild, t: float = -1.0) -> float:
	var tiers := 0
	for m: StringName in g.members:
		tiers += member_tier(m)
	var silver := minf(_f("renown", "silver_max", 400.0), g.treasury.silver / maxf(1.0, _f("renown", "silver_per_point", 200.0)))
	var now := t if t >= 0.0 else float(_day) * DAY
	var days := clampf((now - g.founded) / DAY, 0.0, _f("renown", "days_max", 30.0))
	return g.members.size() * _f("renown", "per_member", 5.0) + tiers * _f("renown", "per_tier", 3.0) \
		+ silver + days * _f("renown", "per_day", 1.0) + seats.renown(g)


## Silver the player may take back from the treasury: own deposits and dues, not the
## other members' money (that is spent on guild projects).
func player_balance(g: Guild) -> int:
	if g == null or not g.has(PLAYER):
		return 0
	var e := g.members[PLAYER]
	return clampi(int(e["paid"]) - int(e["taken"]), 0, g.treasury.silver)


func total_silver() -> int:
	var s := 0
	for g: Guild in guilds.values():
		s += g.treasury.silver
	return s


# --- Creation ------------------------------------------------------------------------

## Founds the simulated guilds of data/guilds.json from the current population
## (deterministic from the seed). Keeps the player's guild if there is one.
func populate(t: float) -> void:
	for id in guilds.keys():
		if not guilds[id].has(PLAYER):
			_remove(guilds[id])
	_day = floori(t / DAY)
	var per_officer := maxi(1, int(_f("promotion", "members_per_officer", 5.0)))
	var free: Dictionary[StringName, Array] = {} # city -> guildless agents, shuffled
	for a in population.agents:
		if a.owned or of_member.has(a.id):
			continue
		if not free.has(a.city):
			free[a.city] = []
		free[a.city].append(a)
	var totals: Dictionary[StringName, int] = {}
	for city: StringName in free:
		totals[city] = free[city].size()
		_shuffle(free[city])
	for gd: Dictionary in _cfg.get("guilds", []):
		var city := StringName(str(gd.get("city", "")))
		if not markets.has(city) or guilds.has(StringName(str(gd.get("id", "")))):
			continue
		var g := Guild.new()
		g.id = StringName(str(gd["id"]))
		g.tag = str(gd.get("tag", ""))
		g.city = city
		g.founded = t
		g.dues = float(gd.get("dues", _f("dues", "default", 0.03)))
		var pool: Array = free.get(city, [])
		var want := mini(mini(roundi(float(gd.get("share", 0.0)) * int(totals.get(city, 0))), pool.size()), max_members())
		var picked: Array[Agent] = []
		for k in want:
			picked.append(pool.pop_back())
		# Best first: the master, then officers; the newest third are recruits.
		picked.sort_custom(func(x: Agent, y: Agent) -> bool:
			return x.tier > y.tier if x.tier != y.tier else String(x.id).naturalnocasecmp_to(String(y.id)) < 0)
		var officers := picked.size() / per_officer
		for k in picked.size():
			var rank := Guild.MASTER if k == 0 else Guild.OFFICER if k <= officers \
				else Guild.MEMBER if k < picked.size() * 2 / 3 + 1 else Guild.RECRUIT
			_enlist(g, picked[k].id, rank, t)
		g.treasury.silver = roundi(picked.size() * _f("sim", "start_silver_per_member", 300.0))
		seats.fit_start_level(g)
		guilds[g.id] = g
	changed.emit()


func _shuffle(list: Array) -> void:
	for i in range(list.size() - 1, 0, -1):
		var j := rng.randi_range(0, i)
		var tmp: Variant = list[i]
		list[i] = list[j]
		list[j] = tmp


func _enlist(g: Guild, member: StringName, rank: int, t: float) -> void:
	g.add_member(member, rank, t, maxi(0, _net(member)))
	of_member[member] = g.id


func _discharge(g: Guild, member: StringName) -> void:
	g.members.erase(member)
	of_member.erase(member)


func _remove(g: Guild) -> void:
	for m: StringName in g.members.keys():
		of_member.erase(m)
	guilds.erase(g.id)


# --- Time --------------------------------------------------------------------------

## Runs the daily round (dues, promotions, comings and goings) for every day that
## ended before `t`.
func update(t: float) -> void:
	var day := floori(t / DAY)
	var guard := 0
	while _day < day and guard < 400:
		_day += 1
		guard += 1
		_daily(float(_day) * DAY)
	if _day < day:
		_day = day
	seats.update(t)


func _daily(t: float) -> void:
	for id in GameData.sorted_ids(guilds.keys()):
		var g := guilds[id]
		_collect(g, t)
		if g.members.is_empty():
			_remove(g)
			continue
		_ensure_master(g, t)
		_promote(g, t)
		_unhappy_leave(g, t)
		seats.daily(g, t)
	_sim_recruit(t)
	changed.emit()


func _net(member: StringName) -> int:
	if member == PLAYER:
		return player_net
	var a: Agent = population.by_id.get(member)
	return int(a.stats["earned"]) - int(a.stats["spent"]) if a else 0


func _wallet(member: StringName) -> Wallet:
	if member == PLAYER:
		return player_wallet
	var a: Agent = population.by_id.get(member)
	return a.wallet if a else null


## A guild that lost its master is taken over by its highest member.
func _ensure_master(g: Guild, t: float) -> void:
	if g.master() != &"" or g.members.is_empty():
		return
	var heir := g.sorted_members()[0]
	g.members[heir]["rank"] = Guild.MASTER
	g.add_log(t, "GUILD_LOG_NEW_MASTER", [member_name(heir)])
	if heir == PLAYER:
		notice.emit("GUILD_NOTE_PROMOTED", [rank_key(Guild.MASTER), guild_name(g)])


## Dues: the guild's share of what each member's net income grew above its best so far.
func _collect(g: Guild, t: float) -> void:
	var sum := 0
	for m: StringName in g.members.keys():
		var w := _wallet(m)
		if w == null: # the simulated player is gone from the world
			_discharge(g, m)
			continue
		var e := g.members[m]
		var net := _net(m)
		if net <= int(e["mark"]):
			continue
		var due := mini(w.silver, roundi((net - int(e["mark"])) * g.dues))
		e["mark"] = net
		if due > 0 and w.pay(due):
			g.treasury.add(due)
			e["paid"] = int(e["paid"]) + due
			g.totals["dues"] += due
			sum += due
			if m == PLAYER:
				notice.emit("GUILD_NOTE_DUES", [due, guild_name(g)])
	if sum > 0:
		g.add_log(t, "GUILD_LOG_DUES", [sum])


func _promote(g: Guild, t: float) -> void:
	var member_days := _f("promotion", "member_days", 2.0)
	var member_paid := int(_f("promotion", "member_paid", 300.0))
	var officer_days := _f("promotion", "officer_days", 7.0)
	var officer_paid := int(_f("promotion", "officer_paid", 3000.0))
	# In a guild led by the player, officers are the player's choice.
	var auto_officers := g.master() != PLAYER
	for m in g.sorted_members():
		var e := g.members[m]
		var days := (t - float(e["joined"])) / DAY
		var rank := int(e["rank"])
		var up := -1
		var given := g.contribution(m)
		if rank == Guild.RECRUIT and days >= member_days and given >= member_paid:
			up = Guild.MEMBER
		elif rank == Guild.MEMBER and auto_officers and days >= officer_days and given >= officer_paid \
				and g.count_rank(Guild.OFFICER) < max_officers(g):
			up = Guild.OFFICER
		if up < 0:
			continue
		e["rank"] = up
		g.add_log(t, "GUILD_LOG_PROMOTED", [member_name(m), rank_key(up)])
		if m == PLAYER:
			notice.emit("GUILD_NOTE_PROMOTED", [rank_key(up), guild_name(g)])


## Simulated members leave a guild whose dues are above what they tolerate.
func _unhappy_leave(g: Guild, t: float) -> void:
	var over := g.dues - _f("dues", "tolerance", 0.05)
	if over <= 0.0:
		return
	var chance := over * _f("dues", "leave_per_point", 3.0)
	for m in g.sorted_members():
		if m == PLAYER or g.rank_of(m) == Guild.MASTER:
			continue
		if rng.randf() < chance:
			var who := member_name(m)
			_discharge(g, m)
			g.add_log(t, "GUILD_LOG_LEFT_DUES", [who])
			if g.has(PLAYER):
				notice.emit("GUILD_NOTE_LEFT_DUES", [who])


## Guildless residents join a simulated guild of their city while the city's share of
## guild members is under the target (the player's guild recruits by invitation only).
func _sim_recruit(t: float) -> void:
	var target := _f("sim", "member_share", 0.5)
	var chance := _f("sim", "join_per_day", 0.05)
	var total: Dictionary[StringName, int] = {}
	var inside: Dictionary[StringName, int] = {}
	for a in population.agents:
		if a.owned:
			continue
		total[a.city] = total.get(a.city, 0) + 1
		if of_member.has(a.id):
			inside[a.city] = inside.get(a.city, 0) + 1
	for a in population.agents:
		if a.owned or of_member.has(a.id) or inside.get(a.city, 0) >= target * total.get(a.city, 0):
			continue
		if rng.randf() >= chance:
			continue
		# Renown draws recruits, but a small guild still gets some.
		var open_guilds: Array[Guild] = []
		var weights := PackedFloat32Array()
		for g in guilds_of_city(a.city):
			if g.master() != PLAYER and g.master() != &"" and g.members.size() < max_members(g):
				open_guilds.append(g)
				weights.append(maxf(1.0, renown(g, t)))
		var best: Guild = open_guilds[rng.rand_weighted(weights)] if not open_guilds.is_empty() else null
		if best:
			_enlist(best, a.id, Guild.RECRUIT, t)
			best.add_log(t, "GUILD_LOG_JOINED", [a.display_name])
			inside[a.city] = inside.get(a.city, 0) + 1
			if best.has(PLAYER):
				notice.emit("GUILD_NOTE_JOINED", [a.display_name])


# --- The player --------------------------------------------------------------------

## Founds the player's guild in `city` (the player becomes its master). `site`: where the
## player stands; when an entrance can stand there, the seat's entrance is placed at once.
func found(guild_name_text: String, tag: String, city: StringName, t: float, site: Vector3 = Vector3.INF) -> String:
	if player_guild():
		return "GUILD_ERR_IN_GUILD"
	if not markets.has(city):
		return "GUILD_ERR_CITY"
	var name_text := guild_name_text.strip_edges()
	var tag_text := tag.strip_edges().to_upper()
	var nl: Array = _cfg.get("name_length", [3, 24])
	var tl: Array = _cfg.get("tag_length", [2, 4])
	if name_text.length() < int(nl[0]) or name_text.length() > int(nl[1]):
		return "GUILD_ERR_NAME"
	if tag_text.length() < int(tl[0]) or tag_text.length() > int(tl[1]):
		return "GUILD_ERR_TAG"
	for g: Guild in guilds.values():
		if g.tag.to_upper() == tag_text or guild_name(g).to_lower() == name_text.to_lower():
			return "GUILD_ERR_TAKEN"
	if not player_wallet.pay(found_cost()):
		return "GUILD_ERR_SILVER"
	markets[city].fund(found_cost()) # the charter is paid to the city
	var g := Guild.new()
	g.id = StringName("p%d" % _next_id)
	_next_id += 1
	g.custom_name = name_text
	g.tag = tag_text
	g.city = city
	g.founded = t
	g.by_player = true
	g.dues = _f("dues", "default", 0.03)
	guilds[g.id] = g
	_enlist(g, PLAYER, Guild.MASTER, t)
	g.add_log(t, "GUILD_LOG_FOUNDED", [])
	if site.is_finite() and seats.site_error(g, site).is_empty():
		g.entrance = Vector3(site.x, 0.0, site.z)
		g.has_entrance = true
	changed.emit()
	return ""


## The player joins a simulated guild as a recruit. `city` = where the player stands
## (must be the guild's home city; empty = not checked).
func join(guild_id: StringName, t: float, city: StringName = &"") -> String:
	var g: Guild = guilds.get(guild_id)
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if player_guild():
		return "GUILD_ERR_IN_GUILD"
	if city != &"" and g.city != city:
		return "GUILD_ERR_CITY"
	if t < cooldown_until:
		return "GUILD_ERR_COOLDOWN"
	if g.members.size() >= max_members(g):
		return "GUILD_ERR_FULL"
	_enlist(g, PLAYER, Guild.RECRUIT, t)
	g.add_log(t, "GUILD_LOG_JOINED", [member_name(PLAYER)])
	changed.emit()
	return ""


## The player leaves. A master must hand the guild over first (or disband it), unless alone.
func leave(t: float) -> String:
	var g := player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if g.rank_of(PLAYER) == Guild.MASTER:
		return disband(t) if g.members.size() == 1 else "GUILD_ERR_MASTER"
	_discharge(g, PLAYER)
	g.add_log(t, "GUILD_LOG_LEFT", [member_name(PLAYER)])
	cooldown_until = t + float(_cfg.get("rejoin_hours", 24.0)) * 3600.0
	changed.emit()
	return ""


## The master dissolves the guild: own deposits come back, the rest goes to the city.
func disband(_t: float) -> String:
	var g := player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if g.rank_of(PLAYER) != Guild.MASTER:
		return "GUILD_ERR_RANK"
	var back := player_balance(g)
	player_wallet.add(back)
	var home: CityMarket = markets.get(g.city)
	if home:
		home.fund(g.treasury.silver - back)
	_remove(g)
	changed.emit()
	return ""


## The master passes the guild to another member and stays as an officer.
func hand_over(member: StringName, t: float) -> String:
	var g := player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if g.rank_of(PLAYER) != Guild.MASTER:
		return "GUILD_ERR_RANK"
	if member == PLAYER or not g.has(member):
		return "GUILD_ERR_NO_ONE"
	g.members[member]["rank"] = Guild.MASTER
	g.members[PLAYER]["rank"] = Guild.OFFICER
	g.add_log(t, "GUILD_LOG_NEW_MASTER", [member_name(member)])
	changed.emit()
	return ""


## Chance (0..1) that simulated player `a` accepts an invitation to the player's guild.
func invite_chance(a: Agent, t: float = -1.0) -> float:
	var g := player_guild()
	if g == null or a == null or a.owned or g.has(a.id):
		return 0.0
	var mine := renown(g, t)
	var other := guild_of(a.id)
	if other:
		if other.rank_of(a.id) == Guild.MASTER or mine < renown(other, t) * _f("invite", "poach_ratio", 1.25):
			return 0.0
	var needs: Array = _cfg.get("invite", {}).get("need_per_tier", [10])
	var need := float(needs[clampi(a.tier, 1, needs.size()) - 1])
	var ratio := mine / maxf(1.0, need)
	if ratio < _f("invite", "min_ratio", 0.5):
		return 0.0
	return minf(1.0, ratio) * _f("invite", "max_chance", 0.9)


## Invites a simulated player to the player's guild (officers and the master).
func invite(agent_id: StringName, t: float) -> String:
	var g := player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if g.rank_of(PLAYER) < Guild.OFFICER:
		return "GUILD_ERR_RANK"
	var a: Agent = population.by_id.get(agent_id)
	if a == null or a.owned:
		return "GUILD_ERR_NO_ONE"
	if g.has(agent_id):
		return "GUILD_ERR_ALREADY"
	if g.members.size() >= max_members(g):
		return "GUILD_ERR_FULL"
	if not a.online:
		return "GUILD_ERR_AWAY"
	if refusals.get(agent_id, -1.0) > t:
		return "GUILD_ERR_ASKED"
	if rng.randf() >= invite_chance(a, t):
		refusals[agent_id] = t + _f("invite", "refuse_hours", 6.0) * 3600.0
		a.add_log(t, "refused guild")
		return "GUILD_ERR_REFUSED"
	var old := guild_of(agent_id)
	if old:
		_discharge(old, agent_id)
		old.add_log(t, "GUILD_LOG_LEFT", [a.display_name])
	_enlist(g, agent_id, Guild.RECRUIT, t)
	g.add_log(t, "GUILD_LOG_JOINED", [a.display_name])
	a.add_log(t, "joined guild %s" % g.tag)
	changed.emit()
	return ""


## The master removes a member.
func kick(member: StringName, t: float) -> String:
	var g := player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if g.rank_of(PLAYER) != Guild.MASTER:
		return "GUILD_ERR_RANK"
	if member == PLAYER or not g.has(member):
		return "GUILD_ERR_NO_ONE"
	var who := member_name(member)
	_discharge(g, member)
	g.add_log(t, "GUILD_LOG_KICKED", [who])
	changed.emit()
	return ""


## The master sets a member's rank (recruit, member or officer).
func set_rank(member: StringName, rank: int, t: float) -> String:
	var g := player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if g.rank_of(PLAYER) != Guild.MASTER:
		return "GUILD_ERR_RANK"
	if member == PLAYER or not g.has(member) or rank < Guild.RECRUIT or rank > Guild.OFFICER:
		return "GUILD_ERR_NO_ONE"
	if rank == g.rank_of(member):
		return ""
	if rank == Guild.OFFICER and g.count_rank(Guild.OFFICER) >= max_officers(g):
		return "GUILD_ERR_OFFICERS"
	g.members[member]["rank"] = rank
	g.add_log(t, "GUILD_LOG_PROMOTED", [member_name(member), rank_key(rank)])
	changed.emit()
	return ""


## The master sets the dues (0..max, in steps).
func set_dues(rate: float) -> String:
	var g := player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if g.rank_of(PLAYER) != Guild.MASTER:
		return "GUILD_ERR_RANK"
	g.dues = clampf(snappedf(rate, dues_step()), 0.0, max_dues())
	changed.emit()
	return ""


func deposit(amount: int, t: float) -> String:
	var g := player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if amount <= 0 or not player_wallet.pay(amount):
		return "GUILD_ERR_SILVER"
	g.treasury.add(amount)
	g.members[PLAYER]["paid"] = int(g.members[PLAYER]["paid"]) + amount
	g.totals["deposits"] += amount
	g.add_log(t, "GUILD_LOG_DEPOSIT", [member_name(PLAYER), amount])
	changed.emit()
	return ""


## The master takes back own silver (deposits and dues), never the members' dues.
func withdraw(amount: int, t: float) -> String:
	var g := player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if g.rank_of(PLAYER) != Guild.MASTER:
		return "GUILD_ERR_RANK"
	if amount <= 0 or amount > player_balance(g) or not g.treasury.pay(amount):
		return "GUILD_ERR_WITHDRAW"
	player_wallet.add(amount)
	g.members[PLAYER]["taken"] = int(g.members[PLAYER]["taken"]) + amount
	g.totals["withdrawn"] += amount
	g.add_log(t, "GUILD_LOG_WITHDRAW", [member_name(PLAYER), amount])
	changed.emit()
	return ""


# --- Save --------------------------------------------------------------------------

func to_dict() -> Dictionary:
	var list := []
	for id in GameData.sorted_ids(guilds.keys()):
		list.append(guilds[id].to_dict())
	var ref := {}
	for id: StringName in refusals:
		ref[String(id)] = refusals[id]
	return {"guilds": list, "day": _day, "next_id": _next_id, "player_net": player_net,
		"cooldown": cooldown_until, "refusals": ref, "rng_state": str(rng.state), "travel_ready": seats.travel_ready_at}


## Restores the guilds (call after the population was loaded: members that no longer
## exist are dropped).
func load_dict(d: Dictionary) -> void:
	guilds.clear()
	of_member.clear()
	refusals.clear()
	for gd: Dictionary in d.get("guilds", []):
		var g := Guild.from_dict(gd)
		if g.id == &"" or not markets.has(g.city):
			continue
		for m: StringName in g.members.keys():
			if (m != PLAYER and not population.by_id.has(m)) or of_member.has(m):
				g.members.erase(m)
			else:
				of_member[m] = g.id
		if g.members.is_empty():
			for m: StringName in g.members.keys():
				of_member.erase(m)
			continue
		guilds[g.id] = g
	_day = int(d.get("day", 0))
	_next_id = int(d.get("next_id", 1))
	player_net = int(d.get("player_net", 0))
	cooldown_until = float(d.get("cooldown", 0.0))
	seats.travel_ready_at = float(d.get("travel_ready", 0.0))
	var ref: Dictionary = d.get("refusals", {})
	for k: String in ref:
		refusals[StringName(k)] = float(ref[k])
	if d.has("rng_state"):
		rng.state = str(d["rng_state"]).to_int()
	changed.emit()
