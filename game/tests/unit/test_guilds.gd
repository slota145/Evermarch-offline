extends TestCase
## M11a: guilds of simulated players and the player's guild.

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _world() -> WorldState:
	var w := WorldState.create_new(gd, 4)
	w.population.enabled = false
	w.virtual.enabled = false
	return w


func _free_agent(w: WorldState, city: StringName, tier: int = 0) -> Agent:
	for a in w.population.agents:
		if a.city == city and not a.owned and w.guilds.guild_of(a.id) == null and (tier == 0 or a.tier == tier):
			return a
	return null


func test_world_starts_with_guilds_from_data() -> void:
	var w := _world()
	var list: Array = gd.guilds["guilds"]
	assert_eq(w.guilds.guilds.size(), list.size())
	for city: StringName in w.markets:
		assert_eq(w.guilds.guilds_of_city(city).size(), 2, "%s has two guilds" % city)
	var residents := 0
	var members := 0
	for a in w.population.agents:
		if a.city == &"dawnhold":
			residents += 1
			if w.guilds.guild_of(a.id):
				members += 1
	assert_eq(members, roundi(residents * 0.3) + roundi(residents * 0.2), "about half of the city is in a guild")
	for g: Guild in w.guilds.guilds.values():
		assert_eq(g.count_rank(Guild.MASTER), 1, "%s has one master" % g.id)
		assert_true(g.treasury.silver > 0)
		assert_true(g.count_rank(Guild.OFFICER) <= w.guilds.max_officers(g))
		var top := 0
		for m: StringName in g.members:
			top = maxi(top, w.population.by_id[m].tier)
			assert_eq(w.guilds.guild_of(m), g)
		assert_eq(w.population.by_id[g.master()].tier, top, "the best member leads")


func test_dues_come_from_net_income_above_the_best() -> void:
	var w := _world()
	var g: Guild = w.guilds.guilds[&"dawn_wardens"]
	g.dues = 0.1
	var a: Agent = w.population.by_id[g.sorted_members()[1]]
	a.wallet.silver = 5000
	var before := g.treasury.silver
	var base: int = int(a.stats["earned"]) - int(a.stats["spent"])
	g.members[a.id]["mark"] = base
	var paid := int(g.members[a.id]["paid"])
	a.stats["earned"] = int(a.stats["earned"]) + 2000
	a.stats["spent"] = int(a.stats["spent"]) + 500
	w.guilds._collect(g, DAY)
	assert_eq(a.wallet.silver, 5000 - 150, "10% of 1500 net")
	assert_eq(int(g.members[a.id]["paid"]), paid + 150)
	# A loss, then a gain that only makes up for it: nothing is due.
	a.stats["spent"] = int(a.stats["spent"]) + 1000
	w.guilds._collect(g, DAY * 2)
	a.stats["earned"] = int(a.stats["earned"]) + 900
	w.guilds._collect(g, DAY * 3)
	assert_eq(a.wallet.silver, 5000 - 150)
	a.stats["earned"] = int(a.stats["earned"]) + 300
	w.guilds._collect(g, DAY * 4)
	assert_eq(a.wallet.silver, 5000 - 150 - 20, "only what is above the best so far")
	assert_true(g.treasury.silver >= before + 170)


const DAY := 86400.0


func test_player_founds_a_guild() -> void:
	var w := _world()
	w.player_wallet.silver = 1000
	assert_eq(w.guilds.found("Wilcze Kły", "WK", &"dawnhold", 0.0), "GUILD_ERR_SILVER")
	w.player_wallet.silver = 6000
	assert_eq(w.guilds.found("W", "WK", &"dawnhold", 0.0), "GUILD_ERR_NAME")
	assert_eq(w.guilds.found("Wilcze Kły", "W", &"dawnhold", 0.0), "GUILD_ERR_TAG")
	assert_eq(w.guilds.found("Wilcze Kły", "swt", &"dawnhold", 0.0), "GUILD_ERR_TAKEN")
	var city_before := w.markets[&"dawnhold"].treasury
	assert_eq(w.guilds.found("Wilcze Kły", "wk", &"dawnhold", 0.0), "")
	assert_eq(w.player_wallet.silver, 6000 - w.guilds.found_cost())
	assert_eq(w.markets[&"dawnhold"].treasury, city_before + w.guilds.found_cost(), "the charter is paid to the city")
	var g := w.guilds.player_guild()
	assert_eq(g.tag, "WK")
	assert_eq(g.rank_of(Guild.PLAYER), Guild.MASTER)
	assert_eq(w.guilds.tag_of(Guild.PLAYER), "WK")
	assert_eq(w.guilds.found("Inna", "IN", &"dawnhold", 0.0), "GUILD_ERR_IN_GUILD")


func test_treasury_gives_back_only_own_silver() -> void:
	var w := _world()
	w.player_wallet.silver = 10000
	w.guilds.found("Wilcze Kły", "WK", &"dawnhold", 0.0)
	var g := w.guilds.player_guild()
	assert_eq(w.guilds.deposit(2000, 0.0), "")
	g.treasury.add(900) # dues of other members
	assert_eq(w.guilds.player_balance(g), 2000)
	assert_eq(w.guilds.withdraw(2500, 0.0), "GUILD_ERR_WITHDRAW")
	assert_eq(w.guilds.withdraw(1500, 0.0), "")
	assert_eq(w.player_wallet.silver, 10000 - 5000 - 2000 + 1500)
	assert_eq(g.treasury.silver, 1400)
	assert_eq(w.guilds.player_balance(g), 500)
	# Disbanding: own silver back, the rest to the city.
	var city_before := w.markets[&"dawnhold"].treasury
	assert_eq(w.guilds.disband(0.0), "")
	assert_eq(w.player_wallet.silver, 10000 - 5000 - 2000 + 1500 + 500)
	assert_eq(w.markets[&"dawnhold"].treasury, city_before + 900)
	assert_true(w.guilds.player_guild() == null)


func test_invitations_weigh_renown() -> void:
	var w := _world()
	w.player_wallet.silver = 100000
	w.guilds.found("Wilcze Kły", "WK", &"dawnhold", 0.0)
	var g := w.guilds.player_guild()
	var low := _free_agent(w, &"dawnhold", 1)
	var high := _free_agent(w, &"dawnhold", 6)
	assert_true(low != null and high != null)
	assert_true(w.guilds.invite_chance(low, 0.0) > 0.5, "a beginner listens to a new guild")
	assert_eq(w.guilds.invite_chance(high, 0.0), 0.0, "a veteran does not")
	var member: Agent = w.population.by_id[w.guilds.guilds[&"dawn_wardens"].sorted_members()[2]]
	assert_eq(w.guilds.invite_chance(member, 0.0), 0.0, "members of a stronger guild stay")
	low.online = true
	var joined := false
	for i in 40: # refusals block the next try for a while: move the clock on
		if w.guilds.invite(low.id, i * 8.0 * 3600.0) == "":
			joined = true
			break
	assert_true(joined)
	assert_eq(w.guilds.guild_of(low.id), g)
	assert_eq(g.rank_of(low.id), Guild.RECRUIT)
	assert_eq(w.guilds.invite(low.id, 0.0), "GUILD_ERR_ALREADY")
	# A rich treasury raises the renown: better players start to listen.
	var mid := _free_agent(w, &"dawnhold", 3)
	var before := w.guilds.invite_chance(mid, 0.0)
	w.guilds.deposit(60000, 0.0)
	assert_true(w.guilds.invite_chance(mid, 0.0) > before)
	# Guildmates join the party for half the wage.
	var full := int(gd.agents["party"]["wage_per_tier"][0])
	assert_eq(w.population.expected_wage(low), roundi(full * float(gd.guild_buildings["base_effects"]["party_wage_mult"])))


func test_master_manages_ranks_and_dues() -> void:
	var w := _world()
	w.player_wallet.silver = 100000
	w.guilds.found("Wilcze Kły", "WK", &"dawnhold", 0.0)
	var g := w.guilds.player_guild()
	var ids: Array[StringName] = []
	for a in w.population.agents:
		if ids.size() < 3 and a.city == &"dawnhold" and w.guilds.guild_of(a.id) == null:
			w.guilds._enlist(g, a.id, Guild.RECRUIT, 0.0)
			ids.append(a.id)
	assert_eq(w.guilds.set_rank(ids[0], Guild.OFFICER, 0.0), "")
	assert_eq(w.guilds.set_rank(ids[1], Guild.OFFICER, 0.0), "GUILD_ERR_OFFICERS", "one officer per five members")
	assert_eq(w.guilds.set_rank(ids[1], Guild.MEMBER, 0.0), "")
	assert_eq(w.guilds.set_dues(0.5), "")
	assert_almost_eq(g.dues, w.guilds.max_dues())
	assert_eq(w.guilds.kick(ids[2], 0.0), "")
	assert_true(w.guilds.guild_of(ids[2]) == null)
	# Too high dues drive simulated members away, day after day.
	for d in range(1, 40):
		w.guilds._unhappy_leave(g, d * DAY)
	assert_eq(g.members.size(), 1, "only the master is left")
	# A master cannot walk away from members; alone, leaving dissolves the guild.
	w.guilds._enlist(g, ids[0], Guild.MEMBER, 0.0)
	assert_eq(w.guilds.leave(0.0), "GUILD_ERR_MASTER")
	assert_eq(w.guilds.hand_over(ids[0], 0.0), "")
	assert_eq(g.master(), ids[0])
	assert_eq(w.guilds.leave(0.0), "")
	assert_true(w.guilds.player_guild() == null)
	assert_true(w.guilds.guilds.has(g.id), "the guild lives on")


func test_player_joins_a_simulated_guild_and_rises() -> void:
	var w := _world()
	w.player_wallet.silver = 20000
	assert_eq(w.guilds.join(&"dawn_wardens", 0.0, &"sunreach"), "GUILD_ERR_CITY")
	assert_eq(w.guilds.join(&"dawn_wardens", 0.0, &"dawnhold"), "")
	var g := w.guilds.player_guild()
	assert_eq(g.rank_of(Guild.PLAYER), Guild.RECRUIT)
	assert_eq(w.guilds.invite(_free_agent(w, &"dawnhold").id, 0.0), "GUILD_ERR_RANK")
	assert_eq(w.guilds.withdraw(10, 0.0), "GUILD_ERR_RANK")
	assert_eq(w.guilds.deposit(400, 0.0), "")
	w.guilds._promote(g, DAY)
	assert_eq(g.rank_of(Guild.PLAYER), Guild.RECRUIT, "too early")
	w.guilds._promote(g, DAY * 2)
	assert_eq(g.rank_of(Guild.PLAYER), Guild.MEMBER)
	# The player's dues: a share of what the markets paid.
	g.dues = 0.05
	w.guilds._on_player_settled(3000, true)
	w.guilds._on_player_settled(1000, false)
	var silver := w.player_wallet.silver
	w.guilds._collect(g, DAY * 3)
	assert_eq(w.player_wallet.silver, silver - 100)
	assert_eq(w.guilds.leave(DAY * 3), "")
	assert_eq(w.guilds.join(&"golden_sheaf", DAY * 3 + 60.0), "GUILD_ERR_COOLDOWN")
	assert_eq(w.guilds.join(&"golden_sheaf", DAY * 5), "")


func test_days_pass_and_guilds_refill() -> void:
	var w := _world()
	var g: Guild = w.guilds.guilds[&"old_oak"]
	var gone := g.sorted_members().slice(1)
	for m: StringName in gone:
		w.guilds._discharge(g, m)
	assert_eq(g.members.size(), 1)
	var before := _city_members(w, &"thornwood")
	w.guilds.update(DAY * 60.0 + 1.0)
	var after := _city_members(w, &"thornwood")
	assert_true(after.x > before.x, "guildless residents joined")
	assert_true(after.x <= ceili(after.y * 0.5), "not above the target share")


## x = guild members among the city's simulated players, y = all of them.
func _city_members(w: WorldState, city: StringName) -> Vector2i:
	var out := Vector2i.ZERO
	for a in w.population.agents:
		if a.city == city and not a.owned:
			out.y += 1
			out.x += 1 if w.guilds.guild_of(a.id) else 0
	return out


func test_save_keeps_guilds() -> void:
	var w := _world()
	w.player_wallet.silver = 9000
	w.guilds.found("Wilcze Kły", "WK", &"mirefen", 100.0)
	w.guilds.deposit(700, 100.0)
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var loaded := WorldState.new(gd)
	loaded.apply_dict(SaveMigrations.migrate(saved))
	assert_eq(loaded.guilds.guilds.size(), w.guilds.guilds.size())
	var g := loaded.guilds.player_guild()
	assert_true(g != null)
	assert_eq(g.custom_name, "Wilcze Kły")
	assert_eq(g.city, &"mirefen")
	assert_eq(g.treasury.silver, 700)
	assert_eq(loaded.guilds.player_balance(g), 700)
	assert_eq(g.rank_of(Guild.PLAYER), Guild.MASTER)
	var a: Guild = w.guilds.guilds[&"sand_caravan"]
	var b: Guild = loaded.guilds.guilds[&"sand_caravan"]
	assert_eq(b.sorted_members(), a.sorted_members())
	assert_eq(b.master(), a.master())
	# An older save without guilds gets them founded on load.
	saved.erase("guilds")
	saved["version"] = 6
	var old := WorldState.new(gd)
	old.apply_dict(SaveMigrations.migrate(saved))
	assert_eq(old.guilds.guilds.size(), (gd.guilds["guilds"] as Array).size())
