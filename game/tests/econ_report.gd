extends SceneTree
## Economy report (not a unit test): runs the world headless for N days and prints
## per-city prices, then measures how a player's big buy-out / dump of one item moves
## its price and how fast it recovers, against a control copy of the same world.
## Run: tools/econ_report.sh  (godot --headless --path game -s res://tests/econ_report.gd)
## Args after "--": days=30 after=7 units=600 cache=<file> (reuse the simulated days) scenarios=0 (prices only)

const DAY := 86400.0
const RAW := ["log", "stone", "ore", "fiber", "hide", "herb"]
const REFINED := ["plank", "block", "bar", "cloth", "leather"]

var gd: GameData
var days: int = 30
var after: int = 7
var units: int = 600
var cache: String = ""
var scenarios: bool = true
## Lines printed in silver (base / market price per city), e.g. abs=ore,pickaxe
var abs_lines: PackedStringArray = []


func _init() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.split("=")
		if kv.size() == 2:
			match kv[0]:
				"days": days = kv[1].to_int()
				"after": after = kv[1].to_int()
				"units": units = kv[1].to_int()
				"cache": cache = kv[1]
				"scenarios": scenarios = kv[1] != "0"
				"abs": abs_lines = kv[1].split(",")
	gd = GameData.load_from_dir()
	var started := Time.get_ticks_msec()
	var w: WorldState
	if cache != "" and FileAccess.file_exists(cache):
		w = _load(JSON.parse_string(FileAccess.get_file_as_string(cache)))
		print("loaded day %.0f from %s" % [w.sim_time / DAY, cache])
	else:
		w = WorldState.create_new(gd, 1)
		w.generate_world() # as the game does: nodes, camps, gatherers by biome
		for d in range(1, days + 1):
			w.update(d * DAY)
			if d == 1 or d % 5 == 0:
				_economy_line(w, d)
		print("\n%d days simulated in %.1f s" % [days, (Time.get_ticks_msec() - started) / 1000.0])
		if cache != "":
			FileAccess.open(cache, FileAccess.WRITE).store_string(JSON.stringify(w.to_dict()))
	_city_tables(w)
	_agents_table(w)
	for line in abs_lines:
		_abs_table(w, line)
	if not scenarios:
		quit()
		return
	var save := w.to_dict()
	print("\n=== PLAYER INTERVENTION (from day %d, %d units, compared with a control copy) ===" % [days, units])
	_scenario(save, &"dawnhold", &"log_t2", true)
	_scenario(save, &"dawnhold", &"ore_t2", true)
	_scenario(save, &"dawnhold", &"log_t2", false)
	_scenario(save, &"stonewatch", &"ore_t3", false)
	_scenario(save, &"dawnhold", &"bar_t2", false)
	print("\nreport done in %.1f s" % ((Time.get_ticks_msec() - started) / 1000.0))
	quit()


func _economy_line(w: WorldState, d: int) -> void:
	var trades := 0
	var paid := 0
	var treasury := 0
	var burned := 0
	var station := 0
	for m: CityMarket in w.markets.values():
		burned += int(m.totals.get("burned", 0))
		station += int(m.totals.get("station_fees", 0))
		trades += int(m.totals["trades"])
		paid += int(m.totals["city_paid"])
		treasury += m.treasury
	var t := w.population.totals
	var vs := w.virtual.total_silver()
	var gs := w.guilds.total_silver()
	print("day %2d: agents %d, silver %d, virtual silver %d, treasuries %d, guild treasuries %d, all silver %d, trades %d, city paid %d, gathered %d, crafted %d, hauled %d, upkeep %d" % [
		d, w.population.agents.size(), w.population.total_silver(), vs, treasury, gs, w.population.total_silver() + vs + treasury + gs, trades, paid,
		t["gathered"], t["crafted"], t["hauled"], t["upkeep"]])
	print("        burned %d (station fees %d)" % [burned, station])
	var seats := w.guilds.seats
	var levels := 0
	var stored := 0
	var spent := 0
	var gifts := 0
	var busy := 0
	for g: Guild in w.guilds.guilds.values():
		levels += seats.built_levels(g)
		spent += int(g.totals.get("built", 0))
		gifts += int(g.totals.get("goods", 0))
		busy += 0 if g.build.is_empty() else 1
		for item: StringName in g.stock:
			stored += g.stock[item]
	print("        guild seats: %d building levels (%d under construction), %d silver spent, %d units given, %d in store" % [levels, busy, spent, gifts, stored])
	if int(t.get("careers", 0)) > 0:
		print("        career changes so far: %d" % int(t["careers"]))


## Price of every raw / refined line T1..T6 as a ratio of the city's base price
## (3-day average; "--" = not traded, "!" = traded but over 1.5x, "_" = under 0.6x).
func _city_tables(w: WorldState) -> void:
	for cid: StringName in w.markets:
		var m: CityMarket = w.markets[cid]
		var city: CityDef = gd.cities[cid]
		print("\n--- %s: trades %d, book %d orders, fees %d, taxes %d, city paid %d, treasury %d (buys at x%.2f) ---" % [
			cid, m.totals["trades"], m.book.size(), m.totals["fees"], m.totals["taxes"], m.totals["city_paid"], m.treasury, m.buyer.treasury_mult(m)])
		var jobs: Dictionary = {}
		for a in w.population.agents:
			if a.city == cid and a.kind == &"gather":
				jobs[a.profession] = int(jobs.get(a.profession, 0)) + 1
		print("gatherers: %s" % jobs)
		print("          " + "      ".join(["T1", "T2", "T3", "T4", "T5", "T6"]))
		for line in RAW + REFINED:
			var cells := []
			for tier in range(1, 7):
				var id := StringName("%s_t%d" % [line, tier])
				if not gd.items.has(id):
					cells.append("   ?  ")
					continue
				var avg := m.history_of(id).average(w.sim_time, 3 * DAY)
				if avg <= 0.0:
					cells.append("  --  ")
					continue
				var r := avg / city.base_price(gd.item(id))
				var mark := "!" if r > 1.5 else ("_" if r < 0.6 else " ")
				cells.append("%5.2f%s" % [r, mark])
			print("%-9s " % line + " ".join(cells))


func _agents_table(w: WorldState) -> void:
	var per: Dictionary = {}
	for a in w.population.agents:
		var k := "%s/%s" % [a.city, a.profession]
		if not per.has(k):
			per[k] = [0, 0]
		per[k][0] += 1
		per[k][1] += a.wallet.silver
	var prof: Dictionary = {}
	for a in w.population.agents:
		var p := String(a.profession)
		if not prof.has(p):
			prof[p] = [0, 0, 999999999, 0]
		prof[p][0] += 1
		prof[p][1] += a.wallet.silver
		prof[p][2] = mini(prof[p][2], a.wallet.silver)
		prof[p][3] = maxi(prof[p][3], a.wallet.silver)
	print("\n--- agents by profession: count, avg / min / max silver ---")
	var keys := prof.keys()
	keys.sort()
	for p in keys:
		var v: Array = prof[p]
		print("%-11s %3d  avg %7d  min %7d  max %7d" % [p, v[0], v[1] / v[0], v[2], v[3]])
	if w.virtual.groups.is_empty():
		return
	var vp: Dictionary = {}
	for g in w.virtual.groups:
		var p := String(g.profession)
		if not vp.has(p):
			vp[p] = [0, 0, 0.0, 0]
		vp[p][0] += g.members
		vp[p][1] += g.wallet.silver
		vp[p][2] += g.income * g.members
		vp[p][3] += int(g.stats["made"])
	print("\n--- virtual players by profession: members, silver per member, income per member/day, made ---")
	var vk := vp.keys()
	vk.sort()
	for p in vk:
		var v: Array = vp[p]
		var n := maxi(1, v[0])
		print("%-11s %4d  silver %7d  income %7d  made %8d" % [p, v[0], v[1] / n, roundi(v[2] / n), v[3]])
	print("virtual totals: %s" % w.virtual.totals)


func _load(save: Dictionary) -> WorldState:
	var w := WorldState.new(gd)
	w.generate_world()
	w.apply_dict(SaveMigrations.migrate(save.duplicate(true)))
	return w


## Price of `item` in `city` (1-day average, else reference price).
func _price(w: WorldState, cid: StringName, item: StringName) -> float:
	var m: CityMarket = w.markets[cid]
	var avg := m.history_of(item).average(w.sim_time, DAY)
	return avg if avg > 0.0 else m.reference_price(item)


func _scenario(save: Dictionary, cid: StringName, item: StringName, buying: bool) -> void:
	var control := _load(save)
	var w := _load(save)
	var m: CityMarket = w.markets[cid]
	var t0 := w.sim_time
	var base := control.markets[cid].reference_price(item)
	var inv := Inventory.new(gd, 400, 1.0e9)
	w.player_wallet.add(50_000_000)
	var silver0 := w.player_wallet.silver
	if not buying:
		inv.add(item, units)
	# The player trades every 10 minutes for one in-game hour (instant buys / sells
	# that take whatever the book offers within 2x / 0.5x of the price before).
	var done := 0
	var silver_flow := 0
	var first_hit := ""
	for step in 7:
		var t := t0 + step * 600.0
		w.update(t)
		var left := units - done
		if left <= 0:
			break
		var res: Dictionary
		if buying:
			res = m.player_buy(inv, item, left, ceili(base * 2.0), true)
			done += int(res.get("filled", 0))
			silver_flow -= int(res.get("silver", 0))
		else:
			res = m.player_sell(inv, item, left, maxi(1, floori(base * 0.5)), true)
			done += int(res.get("filled", 0))
			silver_flow += int(res.get("silver", 0))
		if step == 0:
			first_hit = "first click %d units" % int(res.get("filled", 0))
	var listed_left := 0
	if done < units:
		# The rest goes on the book as a standing order (sell at 0.8x / buy at 1.25x).
		var r2 := m.player_buy(inv, item, units - done, ceili(base * 1.25), false) if buying \
			else m.player_sell(inv, item, units - done, maxi(1, floori(base * 0.8)), false)
		listed_left = int(r2.get("listed", 0))
	var spent := w.player_wallet.silver - silver0
	print("\n%s %s in %s (price before %.1f): %s; %d/%d units in the hour for %d silver (avg %.1f/unit)%s" % [
		"BUY-OUT" if buying else "DUMP", item, cid, base, first_hit, done, units, absi(spent),
		absf(spent) / maxf(1.0, done), (", %d listed at %s" % [listed_left, "1.25x" if buying else "0.8x"]) if listed_left > 0 else ""])
	var related: Array[StringName] = [item]
	var refined := _refined_of(item)
	if refined != &"":
		related.append(refined)
	var other: StringName = &"thornwood" if cid != &"thornwood" else &"dawnhold"
	var hours: Array = [1, 6, 24, 72, after * 24]
	var head := "  %-22s" % "price ratio vs control" + "".join(hours.map(func(h: int) -> String: return "%7s" % ("%dh" % h if h < 24 else "%dd" % (h / 24))))
	print(head)
	var rows := {}
	var t_prev := t0 + 3600.0
	w.update(t_prev)
	control.update(t_prev)
	for h: int in hours:
		var t: float = t0 + h * 3600.0
		if t > t_prev:
			for d in range(1, ceili((t - t_prev) / DAY) + 1):
				var tt := minf(t_prev + d * DAY, t)
				w.update(tt)
				control.update(tt)
			t_prev = t
		for key in related:
			for c in [cid, other]:
				var label := "%s@%s" % [key, c]
				if not rows.has(label):
					rows[label] = []
				var pw := _spot(w, c, key)
				var pc := _spot(control, c, key)
				rows[label].append(pw / pc if pc > 0.0 else 0.0)
	for label in rows:
		print("  %-22s" % label + "".join((rows[label] as Array).map(func(v: float) -> String: return "%7.2f" % v)))
	var held := m.book.orders_of(MarketOrder.PLAYER).size()
	var back := m.claims_count()
	print("  after %d days: player orders on the book %d, units back in claims %d, player silver %+d" % [
		after, held, back, w.player_wallet.silver - silver0])


## Current price: average of the last 2 hours, else the market reference.
func _spot(w: WorldState, cid: StringName, item: StringName) -> float:
	var m: CityMarket = w.markets[cid]
	var avg := m.history_of(item).average(w.sim_time, 7200.0)
	return avg if avg > 0.0 else m.reference_price(item)


func _refined_of(item: StringName) -> StringName:
	var s := String(item)
	for i in RAW.size():
		if s.begins_with(RAW[i] + "_") and i < REFINED.size():
			return StringName(REFINED[i] + s.substr(s.find("_")))
	return &""


## Silver prices of one line T1..T6: base price of the first city, then the 3-day
## average in every city ("--" = not traded) and the city shop price if it sells it.
func _abs_table(w: WorldState, line: String) -> void:
	print("\n--- %s in silver: base | " % line + " | ".join(GameData.sorted_ids(w.markets.keys()).map(func(c: StringName) -> String: return String(c))) + " ---")
	for tier in range(1, 7):
		var id := StringName("%s_t%d" % [line, tier])
		if not gd.items.has(id):
			continue
		var cells: Array[String] = []
		var first: CityDef = gd.cities[GameData.sorted_ids(w.markets.keys())[0]]
		cells.append("%d" % roundi(gd.item(id).value))
		for cid in GameData.sorted_ids(w.markets.keys()):
			var m: CityMarket = w.markets[cid]
			var avg := m.history_of(id).average(w.sim_time, 3 * DAY)
			cells.append("%d" % roundi(avg) if avg > 0.0 else "--")
		var shop: float = gd.cities[GameData.sorted_ids(w.markets.keys())[0]].shop.get(id, 0.0)
		print("T%d  %s%s" % [tier, " | ".join(cells), ("   (shop %d)" % roundi(first.base_price(gd.item(id)) * shop)) if shop > 0.0 else ""])
