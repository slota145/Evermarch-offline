class_name Guild
extends RefCounted
## One guild (M11a): members with ranks, a treasury and a short chronicle. Rules live in
## GuildRegistry; this class is data + helpers. Members are simulated players (agent ids)
## and the player (PLAYER, all of the player's characters count as one member).

const PLAYER := &"player"
const RECRUIT := 0
const MEMBER := 1
const OFFICER := 2
const MASTER := 3
const LOG_SIZE := 12

var id: StringName
## Simulated guilds: name key GUILD_<ID>. The player's own guild: `custom_name`.
var custom_name: String = ""
var tag: String = ""
var city: StringName
var founded: float = 0.0
## Founded by the player (the player is or was its master).
var by_player: bool = false
## Share of a member's net market income taken once a day.
var dues: float = 0.03
var treasury := Wallet.new()
## member id -> {rank: int, joined: float, paid: int (dues + deposits), taken: int
## (withdrawn), mark: int (best net income dues were taken from), goods: int (base value
## of the goods given to the storehouse)}
var members: Dictionary[StringName, Dictionary] = {}
var totals: Dictionary = {"dues": 0, "deposits": 0, "withdrawn": 0}
## Seat (M11b): the entrance in the world (ground point), building id -> level,
## the storehouse (item -> units) and the level being built ({} or {id, level, until}).
var entrance := Vector3.ZERO
var has_entrance: bool = false
var levels: Dictionary[StringName, int] = {}
var stock: Dictionary[StringName, int] = {}
var build: Dictionary = {}
## Units simulated members gave since the last daily chronicle entry.
var day_goods: int = 0
## Chronicle, newest last: {t, key, args}.
var log: Array[Dictionary] = []


func name_key() -> String:
	return "GUILD_" + String(id).to_upper()


func has(member: StringName) -> bool:
	return members.has(member)


func rank_of(member: StringName) -> int:
	return int(members[member]["rank"]) if members.has(member) else -1


func master() -> StringName:
	for m: StringName in members:
		if int(members[m]["rank"]) == MASTER:
			return m
	return &""


func count_rank(rank: int) -> int:
	var n := 0
	for m: StringName in members:
		if int(members[m]["rank"]) == rank:
			n += 1
	return n


## Member ids, highest rank first, then by silver paid in, then by id (stable).
func sorted_members() -> Array[StringName]:
	var ids: Array[StringName] = []
	ids.assign(members.keys())
	ids.sort_custom(func(a: StringName, b: StringName) -> bool:
		var ra := int(members[a]["rank"])
		var rb := int(members[b]["rank"])
		if ra != rb:
			return ra > rb
		var pa := contribution(a)
		var pb := contribution(b)
		return pa > pb if pa != pb else String(a) < String(b))
	return ids


## What a member brought in: silver paid plus the value of the goods given.
func contribution(member: StringName) -> int:
	var e: Dictionary = members.get(member, {})
	return int(e.get("paid", 0)) + int(e.get("goods", 0))


func add_member(member: StringName, rank: int, t: float, mark: int = 0) -> void:
	members[member] = {"rank": rank, "joined": t, "paid": 0, "taken": 0, "mark": mark, "goods": 0}


func add_log(t: float, key: String, args: Array = []) -> void:
	log.append({"t": t, "key": key, "args": args})
	while log.size() > LOG_SIZE:
		log.pop_front()


func to_dict() -> Dictionary:
	var list := {}
	for m: StringName in members:
		var e := members[m]
		list[String(m)] = {"rank": int(e["rank"]), "joined": float(e["joined"]), "paid": int(e["paid"]),
			"taken": int(e["taken"]), "mark": int(e["mark"]), "goods": int(e.get("goods", 0))}
	var lv := {}
	for b: StringName in levels:
		lv[String(b)] = levels[b]
	var st := {}
	for item: StringName in stock:
		st[String(item)] = stock[item]
	var bd := {}
	if not build.is_empty():
		bd = {"id": String(build["id"]), "level": int(build["level"]), "until": float(build["until"])}
	return {"entrance": [entrance.x, entrance.z] if has_entrance else [], "levels": lv, "stock": st, "build": bd,
		"day_goods": day_goods,"id": String(id), "name": custom_name, "tag": tag, "city": String(city), "founded": founded,
		"by_player": by_player, "dues": dues, "silver": treasury.silver, "members": list,
		"totals": totals.duplicate(), "log": log.duplicate(true)}


static func from_dict(d: Dictionary) -> Guild:
	var g := Guild.new()
	g.id = StringName(str(d.get("id", "")))
	g.custom_name = str(d.get("name", ""))
	g.tag = str(d.get("tag", ""))
	g.city = StringName(str(d.get("city", "")))
	g.founded = float(d.get("founded", 0.0))
	g.by_player = bool(d.get("by_player", false))
	g.dues = float(d.get("dues", 0.03))
	g.treasury.silver = int(d.get("silver", 0))
	var list: Dictionary = d.get("members", {})
	for k: String in list:
		var e: Dictionary = list[k]
		g.members[StringName(k)] = {"rank": int(e.get("rank", RECRUIT)), "joined": float(e.get("joined", 0.0)),
			"paid": int(e.get("paid", 0)), "taken": int(e.get("taken", 0)), "mark": int(e.get("mark", 0)), "goods": int(e.get("goods", 0))}
	var en: Array = d.get("entrance", [])
	if en.size() >= 2:
		g.entrance = Vector3(float(en[0]), 0.0, float(en[1]))
		g.has_entrance = true
	var lv: Dictionary = d.get("levels", {})
	for k: String in lv:
		g.levels[StringName(k)] = int(lv[k])
	var st: Dictionary = d.get("stock", {})
	for k: String in st:
		if int(st[k]) > 0:
			g.stock[StringName(k)] = int(st[k])
	var bd: Dictionary = d.get("build", {})
	if not bd.is_empty():
		g.build = {"id": StringName(str(bd.get("id", ""))), "level": int(bd.get("level", 1)), "until": float(bd.get("until", 0.0))}
	g.day_goods = int(d.get("day_goods", 0))
	var tot: Dictionary = d.get("totals", {})
	for k: String in tot:
		g.totals[k] = int(tot[k])
	for e: Dictionary in d.get("log", []):
		g.log.append({"t": float(e.get("t", 0.0)), "key": str(e.get("key", "")), "args": e.get("args", [])})
	return g
