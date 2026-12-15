extends Node3D
## Game world scene: builds the zone from the active WorldState, spawns the
## player, camera, HUD and windows, and routes world input (not consumed by UI).

const AUTOSAVE_SECONDS := 60.0

var world: WorldState
var player: Player
var camera_rig: CameraRig
var hud: Hud
var interaction: PlayerInteraction
var pause_menu: PauseMenu
var bag_panel: InventoryPanel
var craft_panel: CraftingPanel
var construction_panel: ConstructionPanel
var contract_panel: ContractPanel
## City id -> the golden "!" / "?" above its notice board.
var _board_marks: Dictionary[StringName, Label3D] = {}
var _marks_left: float = 0.0
var market_panel: MarketPanel
var agent_views: AgentViewManager
var agent_panel: AgentPanel
var member_card: MemberCard
var party_panel: PartyPanel
var guild_panel: GuildPanel
var guild_entrances: GuildEntrances
## The yard of the guild seat while the player is inside (M11b), else null.
var hall: GuildHallView
var _hall_grass: bool = true
var combat_views: CombatViews
var skill_fx: SkillFx
var player_combat: PlayerCombat
var death_screen: DeathScreen
var skill_panel: SkillPanel
var _aim_indicator: TelegraphView
var _aim_skill: StringName = &""
var _aim_slot: int = 0
var streamer: SectorStreamer
var lighting: WorldLighting
var grass: GrassField
var map_panel: WorldMapPanel
var map_texture: Texture2D
var _map_task: int = -1
var _map_image: Image
var _aim_screen := Vector2.ZERO
var _sack_views: Dictionary[int, SackView] = {}
var _carcass_views: Dictionary[int, CarcassView] = {}
var _zone: StringName = &""
var _zone_sector: String = ""
var _zone_biome: String = ""
var _zone_area: String = ""
var _zone_check_left: float = 0.0

var _gestures := TouchGestures.new()
var _mouse_move_held: bool = false
var _mouse_rotate_held: bool = false
var _marker: MeshInstance3D
var _autosave_left: float = AUTOSAVE_SECONDS
## City id -> its 3D town; last shown construction progress step (0..20).
var _towns: Dictionary[StringName, Node3D] = {}
var _town_step: Dictionary[StringName, int] = {}


func _ready() -> void:
	if Game.world == null: # scene started directly (editor / tests)
		Game.world = WorldState.create_new(Data.gd, 1)
	world = Game.world
	world.guild_leave() # a world kept from the last scene: the player starts outside
	Ground.clear_flat()
	world.generate_world()
	Ground.map = world.map
	if not Game.pending_save.is_empty():
		world.apply_dict(Game.pending_save)
		Game.pending_save = {}
		Log.info("World loaded (t=%.0f)" % world.sim_time)
	StationView.models = world.data.visuals.get("station_models", {}) # before the towns are built
	for id: StringName in world.data.cities:
		_rebuild_town(id)
	if not Game.pending_new_look.is_empty():
		var ch := world.create_character(Game.pending_new_look, world.sim_time)
		if ch:
			world.switch_to(ch.id, world.sim_time)
	elif Game.pending_character != &"":
		world.switch_to(Game.pending_character, world.sim_time)
	Game.pending_new_look = {}
	Game.pending_character = &""
	GameClock.set_time(world.sim_time)
	GameClock.sim_tick.connect(_on_sim_tick)

	player = Player.new()
	player.display_name = world.player_name
	var look := world.active_character()
	player.body_color = look.color
	player.height_scale = look.height
	player.build_scale = look.build
	player.position = Ground.at(world.player_position)
	if world.map:
		player.router = world.map.route
		player.walkable = world.map.is_walkable
	add_child(player)
	_build_environment()
	SectorBuilder.wind = world.data.visuals.get("wind", {})
	SectorBuilder.decor_models = world.data.visuals.get("decor_models", {})
	SectorBuilder.fence_runs = world.data.visuals.get("fence_runs", {})
	SectorBuilder.signposts = world.data.visuals.get("signposts", {})
	SectorBuilder.camp_looks = world.data.visuals.get("camp_looks", {})
	SectorBuilder.ruin_sites = world.data.visuals.get("ruin_sites", {})
	SectorBuilder.road_wagons = world.data.visuals.get("road_wagons", {})
	SectorBuilder.decor_layout = world.data.visuals.get("decor_layout", {})
	var camps: Array[Dictionary] = []
	camps.append_array(world.wild_camps)
	for id: StringName in world.data.cities:
		camps.append_array(world.data.cities[id].camps)
	SectorBuilder.camps = camps
	MonsterView.models = world.data.visuals.get("monster_models", {})
	MountView.models = world.data.visuals.get("mount_models", {})
	ResourceNodeView.models = world.data.visuals.get("node_models", {})
	MonsterView.preload_models()
	streamer = SectorStreamer.new()
	streamer.name = "Sectors"
	streamer.setup(world, player)
	add_child(streamer)
	streamer.load_around_now(player.global_position)
	grass = GrassField.new()
	grass.name = "Grass"
	grass.setup(world.map, player, world.data.visuals, world.seed_value)
	add_child(grass)
	player.destination_changed.connect(_on_destination_changed)

	camera_rig = CameraRig.new()
	camera_rig.target = player
	add_child(camera_rig)
	camera_rig.snap_to_target()

	agent_views = AgentViewManager.new()
	agent_views.world = world
	agent_views.focus = player
	add_child(agent_views)

	_marker = _make_marker()
	add_child(_marker)

	guild_entrances = GuildEntrances.new()
	guild_entrances.name = "GuildEntrances"
	add_child(guild_entrances)
	guild_entrances.setup(world)
	world.guilds.changed.connect(_refresh_hall)

	combat_views = CombatViews.new()
	add_child(combat_views)
	combat_views.bind(world, player)
	skill_fx = SkillFx.new()
	add_child(skill_fx)
	skill_fx.bind(world, combat_views)
	player_combat = PlayerCombat.new()
	player_combat.world = world
	player_combat.player = player
	player_combat.views = combat_views
	add_child(player_combat)
	world.combat.event.connect(_on_combat_event)
	world.player_died.connect(_on_player_died)
	world.player_looted.connect(_on_player_looted)
	world.sacks_changed.connect(_sync_sacks)
	world.carcasses_changed.connect(_sync_carcasses)
	world.city_grew.connect(_on_city_grew)
	world.city_progressed.connect(_on_city_progressed)
	world.sack_picked.connect(_on_sack_picked)
	world.agent_fell.connect(_on_agent_fell)
	world.active_character().mastery.level_up.connect(_on_mastery_up)
	_sync_sacks()

	interaction = PlayerInteraction.new()
	interaction.player = player
	interaction.world = world
	interaction.fx_parent = self
	add_child(interaction)

	_build_ui()
	world.player_inventory.changed.connect(_on_inventory_changed)
	_on_inventory_changed()
	_register_dev_commands()
	tree_exiting.connect(_unregister_dev_commands)
	Log.info("World ready: %d resource nodes" % world.nodes.size())


func _build_ui() -> void:
	var ui := CanvasLayer.new()
	add_child(ui)
	hud = Hud.new()
	ui.add_child(hud)
	hud.set_player_name(player.display_name)
	hud.set_player_portrait(Data.portrait(world.active_character().portrait))
	hud.menu_pressed.connect(_open_pause)
	hud.bag_pressed.connect(_toggle_bag)
	hud.skill_pressed.connect(func(slot: int) -> void: _use_skill(slot - 1, false))
	hud.skill_aim_changed.connect(_on_skill_aim_changed)
	hud.skill_aimed.connect(_on_skill_aimed)
	hud.target_clear_pressed.connect(func() -> void: player_combat.clear_target())
	hud.minimap.world = world
	hud.minimap.player = player
	hud.minimap.yaw_of = func() -> float: return camera_rig.yaw
	hud.minimap.facing_of = func() -> Vector3: return player.facing()
	hud.minimap.agents_of = func() -> Array: return world.population.agents.filter(func(a: Agent) -> bool: return a.in_world)
	hud.map_pressed.connect(_toggle_world_map)
	hud.skills_pressed.connect(_toggle_skills)
	hud.contracts_pressed.connect(_toggle_contracts)
	hud.party_pressed.connect(_toggle_party)
	hud.mount_pressed.connect(_toggle_mount)
	hud.potion_pressed.connect(_drink_potion)
	map_panel = WorldMapPanel.new()
	ui.add_child(map_panel)
	map_panel.teleport_requested.connect(teleport_player)
	_start_map_image()
	player_combat.toast.connect(hud.show_toast)
	world.active_character().equipment.changed.connect(_on_equipment_changed)
	_on_equipment_changed()
	hud.action_pressed.connect(interaction.action)
	interaction.toast.connect(hud.show_toast)
	interaction.gather_progress.connect(hud.set_progress)
	interaction.action_hint_changed.connect(hud.set_action_text)

	bag_panel = InventoryPanel.new()
	ui.add_child(bag_panel)
	bag_panel.bind(world.player_inventory)
	bag_panel.bind_equipment(world.active_character().equipment)
	skill_panel = SkillPanel.new()
	ui.add_child(skill_panel)
	bag_panel.skills_pressed.connect(func() -> void: skill_panel.open_for(world))
	skill_panel.choices_changed.connect(_on_equipment_changed)

	craft_panel = CraftingPanel.new()
	ui.add_child(craft_panel)
	craft_panel.bind(world.player_inventory)
	craft_panel.repair_cost = func() -> int: return world.active_character().equipment.repair_cost_all()
	craft_panel.return_rate = world.workshop_return
	craft_panel.time_mult = world.workshop_time_mult
	craft_panel.station_level = world.workshop_level
	craft_panel.station_fee = func(rid: StringName) -> int: return world.station_fee(rid)
	craft_panel.silver = func() -> int: return world.player_wallet.silver
	craft_panel.craft_requested.connect(func(rid: StringName, n: int) -> void:
		var err := world.start_craft(rid, n, GameClock.sim_time)
		if not err.is_empty():
			craft_panel.set_status(tr(err)))
	craft_panel.cancel_requested.connect(func() -> void: world.cancel_craft())
	world.crafted.connect(_on_crafted)
	world.craft_stopped.connect(_on_craft_stopped)
	world.station_upgraded.connect(_on_station_upgraded)
	construction_panel = ConstructionPanel.new()
	ui.add_child(construction_panel)
	contract_panel = ContractPanel.new()
	ui.add_child(contract_panel)
	world.contracts.changed.connect(func() -> void:
		if contract_panel.visible:
			contract_panel.refresh())
	world.contracts.completed.connect(func(c: Dictionary) -> void:
		hud.show_toast(tr("CONTRACT_TOAST_DONE") % [ContractPanel.describe(c), int(c["reward"])]))
	world.contracts.failed.connect(func(c: Dictionary) -> void:
		hud.show_toast(tr("CONTRACT_TOAST_FAILED") % ContractPanel.describe(c)))
	_build_board_marks()
	craft_panel.repair_requested.connect(_on_repair)
	interaction.station_opened.connect(_on_station_opened)

	market_panel = MarketPanel.new()
	ui.add_child(market_panel)
	for m: CityMarket in world.markets.values():
		m.player_traded.connect(_on_player_traded)
		m.player_order_expired.connect(_on_player_order_expired)
	world.player_wallet.changed.connect(_on_wallet_changed)
	_on_wallet_changed()

	agent_panel = AgentPanel.new()
	ui.add_child(agent_panel)
	agent_panel.teleport_requested.connect(func(id: StringName) -> void: _cmd_tpagent(PackedStringArray([String(id)])))

	party_panel = PartyPanel.new()
	ui.add_child(party_panel)
	member_card = MemberCard.new()
	ui.add_child(member_card)
	party_panel.member_pressed.connect(func(id: StringName) -> void: member_card.open_for(world, id))
	member_card.switch_requested.connect(Game.switch_character)
	hud.party_member_pressed.connect(func(id: StringName) -> void: member_card.open_for(world, id))
	guild_panel = GuildPanel.new()
	ui.add_child(guild_panel)
	party_panel.guild_pressed.connect(func() -> void:
		party_panel.close()
		guild_panel.open_for(world))
	guild_panel.travel_requested.connect(_guild_travel)
	world.guilds.notice.connect(func(key: String, args: Array) -> void: hud.show_toast(GuildPanel.describe_entry(key, args)))
	world.population.party_changed.connect(_on_party_changed)
	world.population.party_event.connect(func(key: String, who: String) -> void: hud.show_toast(tr(key) % who))
	_on_party_changed()

	death_screen = DeathScreen.new()
	ui.add_child(death_screen)
	death_screen.respawn_pressed.connect(_respawn)

	pause_menu = PauseMenu.new()
	pause_menu.world = world
	pause_menu.characters_pressed.connect(_open_characters)
	ui.add_child(pause_menu)


func _process(delta: float) -> void:
	var p0 := Perf.now()
	_timed_process(delta)
	Perf.add("świat: klatka", p0)


func _timed_process(delta: float) -> void:
	player.camera_yaw = camera_rig.yaw
	SectorBuilder.set_uv_origin(EnvTextures.origin_for(player.global_position))
	if hall == null: # inside the guild seat the simulation keeps the player at the door
		world.player_position = _flat(player.global_position)
	_update_combat_hud()
	_poll_map_image()
	if _aim_slot > 0:
		_update_aim_indicator()
	_zone_check_left -= delta
	if _zone_check_left <= 0.0:
		_zone_check_left = 0.3
		_update_zone()
	_update_craft_progress()
	_marks_left -= delta
	if _marks_left <= 0.0:
		_marks_left = 0.5
		_update_board_marks()
	if _mouse_move_held and not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
		_mouse_move_held = false
	if _mouse_move_held:
		_walk_to_screen_point(get_viewport().get_mouse_position())
	_autosave_left -= delta
	if _autosave_left <= 0.0:
		_autosave_left = AUTOSAVE_SECONDS
		Game.save_now()


func _on_sim_tick(_tick: int, _dt: float) -> void:
	var p0 := Perf.now()
	_timed_on_sim_tick(_tick, _dt)
	Perf.add("sim: razem", p0)


func _timed_on_sim_tick(_tick: int, _dt: float) -> void:
	world.update(GameClock.sim_time)


func _on_inventory_changed() -> void:
	var inv := world.player_inventory
	hud.set_load(inv.total_weight(), inv.total_capacity())


# --- Combat ------------------------------------------------------------------

func _update_combat_hud() -> void:
	var u := world.player_unit
	var t := GameClock.sim_time
	hud.set_health(u.hp, u.max_hp)
	hud.set_energy(u.energy, u.max_energy)
	var skills := world.player_skills()
	for i in skills.size():
		var sid := skills[i]
		if sid == &"":
			hud.set_skill_state(i, 0.0, 0.0, false)
			continue
		var sk: SkillDef = Data.gd.skills[sid]
		var left := u.cooldown_left(sid, t)
		hud.set_skill_state(i, left / maxf(0.01, sk.cooldown), left, u.energy >= sk.cost)
	var tgt := player_combat.target()
	if tgt:
		hud.set_target("%s T%d" % [tr(world.monsters.def_of(tgt.id).name_key()), world.monsters.tier_of(tgt.id)] if world.monsters.def_of(tgt.id) else tgt.display_name, tgt.hp_ratio())
	else:
		hud.set_target("", -1.0)
	var stunned := u.is_stunned(t) or not u.alive
	player.load_speed_factor = 0.0 if stunned else world.player_inventory.speed_multiplier() * u.speed_mult(t) * world.ride_speed()
	var mount := world.player_mount()
	hud.set_mount_state(mount != null, world.riding.mounted, world.riding.casting())
	hud.set_cast(world.riding.cast_ratio(t), world.riding.casting())
	var eq := world.active_character().equipment
	for i in eq.potions.size():
		var pid := eq.potions[i]
		hud.set_potion_state(i, _potion_label(pid), world.player_inventory.count_of(pid) if pid != &"" else 0,
			world.potion_cooldown_left(i, t))
	player.set_mount(mount.mount_type if mount and world.riding.mounted else &"", mount.tier if mount else 1)
	_update_player_action(u, t)


## What the character model plays: death, a skill swing / cast, or gathering with its tool.
func _update_player_action(u: Combatant, t: float) -> void:
	player.dead = not u.alive
	player.action_clip = &""
	player.action_tool = &""
	var wid := world.active_character().equipment.item_in(&"weapon")
	var wdef := Data.gd.item(wid) if wid != &"" else null
	player.weapon = Outfit.weapon_node(wdef.weapon_type, wdef.tier) if wdef else &""
	player.weapon_drawn = u.alive and (u.casting_until > t or u.in_combat(t, _ooc_seconds()))
	var oid := world.active_character().equipment.item_in(&"offhand")
	var odef := Data.gd.item(oid) if oid != &"" else null
	player.offhand = Outfit.offhand_node(odef.gear_type, odef.tier) if odef else &""
	if u.casting_until > t:
		player.action_clip = Outfit.attack_clip(wdef.weapon_type if wdef else &"")
	elif interaction.mode == PlayerInteraction.Mode.GATHER:
		var tool_type := interaction.gather_tool_type()
		player.action_clip = Outfit.gather_clip(tool_type)
		player.action_tool = Outfit.tool_node(tool_type, interaction.gather_tool_tier())


## Seconds after the last hit the player still counts as fighting (combat.json player.ooc_seconds).
func _ooc_seconds() -> float:
	return float(Data.gd.combat.get("player", {}).get("ooc_seconds", 6.0))


func _on_equipment_changed() -> void:
	var p0 := Perf.now()
	_timed_on_equipment_changed()
	Perf.add("ekwipunek/umiejętności (HUD)", p0)


func _timed_on_equipment_changed() -> void:
	world.refresh_player_unit()
	var eq := world.active_character().equipment
	player.set_outfit(Outfit.from_equipment(eq, Data.gd), Outfit.tiers_from_equipment(eq, Data.gd))
	_on_inventory_changed() # a mount changes the carrying capacity
	var names: Array[String] = []
	var icons: Array[Texture2D] = []
	for sid in world.player_skills():
		names.append(tr(Data.gd.skills[sid].name_key()) if sid != &"" else "")
		icons.append(Data.skill_icon(sid) if sid != &"" else null)
	hud.set_skills(names, icons)


## Short button label of a potion: its kind and tier ("Leczenie T2").
func _potion_label(id: StringName) -> String:
	if id == &"":
		return ""
	var def := Data.gd.item(id)
	return "%s T%d" % [tr("POTION_SHORT_" + String(def.gear_type).to_upper()), def.tier]


func _drink_potion(index: int) -> void:
	var err := world.drink_potion(index, GameClock.sim_time)
	if not err.is_empty():
		hud.show_toast(tr(err))


func _toggle_mount() -> void:
	var err := world.toggle_mount(GameClock.sim_time)
	if not err.is_empty():
		hud.show_toast(tr(err))


func _use_skill(index: int, keyboard: bool) -> void:
	if hall:
		return # no fighting inside the guild seat
	var aim: Variant = null
	var skills := world.player_skills()
	if keyboard and index < skills.size() and skills[index] != &"" and Data.gd.skills[skills[index]].is_aimed() \
			and not GameInput.is_touch_ui_enabled():
		aim = _mouse_ground_point()
	interaction.cancel()
	player_combat.use_skill(index, aim)


func _mouse_ground_point() -> Variant:
	var cam := camera_rig.camera
	var mp := get_viewport().get_mouse_position()
	return Ground.raycast(cam.project_ray_origin(mp), cam.project_ray_normal(mp))


## Drag on a skill button: the skill aims at the ground under the finger
## (circle: clamped to the skill's reach; cone/line: direction towards it).
func _aim_point(sk: SkillDef, screen: Vector2) -> Vector3:
	var p := Vector3(player.global_position.x, 0, player.global_position.z)
	var cam := camera_rig.camera
	var hit: Variant = Ground.raycast(cam.project_ray_origin(screen), cam.project_ray_normal(screen))
	var to := (Vector3(hit.x, 0, hit.z) - p) if hit is Vector3 else Vector3.ZERO
	if to.length() < 0.3:
		to = world.player_unit.facing * 0.3
	if sk.shape == &"circle":
		return p + to.limit_length(sk.reach)
	return p + to.normalized() * sk.reach


func _on_skill_aim_changed(slot: int, screen: Vector2, cancel: bool, active: bool) -> void:
	var skills := world.player_skills()
	var sid: StringName = skills[slot - 1] if slot - 1 < skills.size() else &""
	_aim_slot = slot if active and not cancel and sid != &"" and Data.gd.skills[sid].is_aimed() else 0
	_aim_screen = screen
	_update_aim_indicator()


## Keeps the aim indicator on the player and under the finger (also while walking).
func _update_aim_indicator() -> void:
	var skills := world.player_skills()
	var sid: StringName = skills[_aim_slot - 1] if _aim_slot > 0 and _aim_slot - 1 < skills.size() else &""
	if sid == &"":
		_aim_slot = 0
		if _aim_indicator:
			_aim_indicator.queue_free()
			_aim_indicator = null
		return
	var sk: SkillDef = Data.gd.skills[sid]
	var origin := Vector3(player.global_position.x, 0, player.global_position.z)
	var point := _aim_point(sk, _aim_screen)
	var dir := (point - origin).normalized()
	if _aim_indicator == null or _aim_skill != sid:
		if _aim_indicator:
			_aim_indicator.queue_free()
		_aim_indicator = TelegraphView.new()
		add_child(_aim_indicator)
		_aim_indicator.setup({"shape": sk.shape, "origin": origin, "point": point, "dir": dir, "radius": sk.radius,
			"reach": sk.reach, "angle": sk.angle, "width": sk.width, "duration": 0.0, "team": &"player"})
		_aim_skill = sid
	_aim_indicator.place(origin, point, dir)


func _on_skill_aimed(slot: int, screen: Vector2) -> void:
	var skills := world.player_skills()
	var sid: StringName = skills[slot - 1] if slot - 1 < skills.size() else &""
	if sid == &"":
		return
	var sk: SkillDef = Data.gd.skills[sid]
	interaction.cancel()
	player_combat.use_skill(slot - 1, _aim_point(sk, screen) if sk.is_aimed() else null)


func _on_combat_event(e: Dictionary) -> void:
	if e["type"] == "damage" and e["id"] == &"player" and int(e["amount"]) > 0:
		player.flinch()
	if e["type"] == "dash" and e["id"] == &"player" and hall == null:
		player.stop()
		player.global_position = Ground.at(e["to"])
		world.player_position = _flat(player.global_position)


func _on_player_died(info: Dictionary) -> void:
	interaction.cancel()
	player_combat.clear_target()
	player.stop()
	player.set_physics_process(false)
	var lines := PackedStringArray()
	if not str(info.get("killer", "")).is_empty():
		lines.append(tr("DEATH_KILLER") % tr(str(info["killer"])))
	lines.append(tr("DEATH_ZONE") % tr(ZoneMap.name_key(info["zone"])))
	lines.append(tr("DEATH_DURABILITY") % roundi(float(info["durability_loss"])))
	lines.append(tr("DEATH_SACK") if info["sack"] else tr("DEATH_BAG_KEPT"))
	if StringName(info.get("mount_lost", &"")) != &"":
		lines.append(tr("DEATH_MOUNT_LOST") % tr(Data.gd.item(info["mount_lost"]).name_key()))
	death_screen.open(float(Data.gd.combat.get("player", {}).get("respawn_seconds", 5.0)), "\n".join(lines))


func _respawn() -> void:
	world.respawn_player(GameClock.sim_time)
	teleport_player(world.player_position)
	player.velocity = Vector3.ZERO
	player.set_physics_process(true)
	camera_rig.snap_to_target()


func _on_player_looted(items: Dictionary, silver: int, lost: int) -> void:
	var p0 := Perf.now()
	_timed_on_player_looted(items, silver, lost)
	Perf.add("napis łupu", p0)


func _timed_on_player_looted(items: Dictionary, silver: int, lost: int) -> void:
	var parts := PackedStringArray()
	for id: StringName in items:
		parts.append("+%d %s" % [items[id], Data.item_name(id)])
	if silver > 0:
		parts.append(tr("HUD_SILVER") % silver)
	if not parts.is_empty():
		FloatingText.spawn(self, player.global_position + Vector3(0, 2.6, 0), "  ".join(parts), Color("ffe08a"))
	if lost > 0:
		hud.show_toast(tr("LOOT_BAG_FULL"))


# --- Zones, sacks, repairs ---------------------------------------------------------

func _update_zone() -> void:
	if hall:
		return
	var p := player.global_position
	var z := world.zones.zone_at(p)
	var area := world.zones.area_at(p)
	var sector := ""
	var biome := ""
	if world.map:
		sector = "%s · T%d" % [WorldMap.sector_name(world.map.sector_at(p)), world.map.tier_at(p)]
		biome = world.map.biome_id_at(p)
	if z == _zone and area == _zone_area and sector == _zone_sector and biome == _zone_biome:
		return
	var first := _zone == &""
	var zone_changed := z != _zone or area != _zone_area
	if not first and biome != _zone_biome and not biome.is_empty():
		hud.show_toast(tr("BIOME_ENTER") % tr(WorldMap.biome_key(biome)))
	_zone = z
	_zone_area = area
	_zone_sector = sector
	_zone_biome = biome
	var text := tr(ZoneMap.name_key(z))
	if not area.is_empty():
		text = tr(area) + " · " + text
	if not sector.is_empty():
		text = "%s · %s\n%s" % [sector, tr(WorldMap.biome_key(biome)), text]
	hud.set_zone(text, world.zones.color(z))
	if not first and zone_changed:
		var key := "ZONE_ENTER_" + String(z).to_upper()
		var msg := tr(key) % tr(ZoneMap.name_key(z))
		if world.zones.is_lawless(z) and world.pk_mode == &"off":
			msg = tr("ZONE_ENTER_YELLOW") % tr(ZoneMap.name_key(z))
		hud.show_toast(msg)


func _sync_sacks() -> void:
	var alive: Dictionary[int, bool] = {}
	for s in world.sacks:
		var id := int(s["id"])
		alive[id] = true
		if _sack_views.has(id):
			_sack_views[id].update_items(s)
		else:
			var v := SackView.new()
			add_child(v)
			v.setup(s)
			_sack_views[id] = v
	for id: int in _sack_views.keys():
		if not alive.has(id):
			_sack_views[id].queue_free()
			_sack_views.erase(id)


func _sync_carcasses() -> void:
	var alive: Dictionary[int, bool] = {}
	for c in world.carcasses:
		var id := int(c["id"])
		alive[id] = true
		if not _carcass_views.has(id):
			var v := CarcassView.new()
			v.setup(c)
			add_child(v)
			_carcass_views[id] = v
	for id: int in _carcass_views.keys():
		if not alive.has(id):
			_carcass_views[id].queue_free()
			_carcass_views.erase(id)


func _on_sack_picked(items: Dictionary) -> void:
	var parts := PackedStringArray()
	for id: StringName in items:
		parts.append("+%d %s" % [items[id], Data.item_name(id)])
	FloatingText.spawn(self, player.global_position + Vector3(0, 2.6, 0), "  ".join(parts), Color("ffd98a"))
	hud.show_toast(tr("SACK_PICKED"))


func _on_agent_fell(who: String, killer: String, _owned: bool) -> void:
	hud.show_toast(tr("AGENT_FELL") % [who, tr(killer)] if not killer.is_empty() else tr("AGENT_FELL_NO_KILLER") % who)


func _on_mastery_up(type: StringName, level: int) -> void:
	var p0 := Perf.now()
	_timed_on_mastery_up(type, level)
	Perf.add("awans specjalizacji", p0)


func _timed_on_mastery_up(type: StringName, level: int) -> void:
	hud.show_toast(tr("MASTERY_UP") % [tr("MASTERY_" + String(type).to_upper()), level])
	_on_equipment_changed()


func _on_repair() -> void:
	var err := world.repair_gear()
	hud.show_toast(tr("REPAIR_DONE") if err.is_empty() else tr(err))
	craft_panel.refresh()


# --- Towns (M10b growth) -----------------------------------------------------------

func _rebuild_town(id: StringName) -> void:
	if _towns.has(id):
		_towns[id].queue_free()
	var m := world.market(id)
	_towns[id] = TownBuilder.build(self, world.data.cities[id], m.growth if m else null)
	_town_step[id] = floori(m.growth.progress() * 20.0) if m else 0


func _build_board_marks() -> void:
	for id: StringName in world.data.cities:
		var c: CityDef = world.data.cities[id]
		if not c.stations.has(&"notice_board"):
			continue
		var l := Label3D.new()
		l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		l.font_size = 200
		l.pixel_size = 0.022
		l.outline_size = 32
		l.modulate = Color("ffd23a")
		l.no_depth_test = true
		l.position = c.station_pos(&"notice_board") - c.station_front.get(&"notice_board", Vector3.ZERO) * 1.2 + Vector3(0, 5.2, 0)
		add_child(l)
		_board_marks[id] = l
	_update_board_marks()


func _update_board_marks() -> void:
	for id: StringName in _board_marks:
		_board_marks[id].text = world.contracts.marker(id, world.player_inventory)


func _on_city_grew(id: StringName, project: StringName, level: int) -> void:
	_rebuild_town(id)
	hud.show_toast(tr("CITY_GREW") % [tr(world.data.cities[id].name_key()), level, tr("BUILDING_" + String(project).to_upper())])
	if construction_panel.visible:
		construction_panel.refresh()


# --- Crafting with time (M10d) ------------------------------------------------------

func _update_craft_progress() -> void:
	var job := world.craft_job
	if job.is_empty():
		return
	var f := world.craft_fraction(GameClock.sim_time)
	hud.set_progress(f, true)
	if craft_panel.visible:
		var r: RecipeDef = world.data.recipes[job["recipe"]]
		craft_panel.show_progress(true, f, int(job["done"]), int(job["done"]) + int(job["left"]), r.outputs.keys()[0])


func _on_crafted(id: StringName, n: int, back: int) -> void:
	var text := "+%d %s" % [n, Data.item_name(id)]
	if back > 0:
		text += "  " + tr("CRAFT_RETURNED") % back
	FloatingText.spawn(self, player.global_position + Vector3(0, 2.4, 0), text)


func _on_craft_stopped(reason: String) -> void:
	hud.set_progress(0.0, false)
	craft_panel.show_progress(false)
	if reason.is_empty():
		craft_panel.set_status(tr("CRAFT_FINISHED"))
	else:
		craft_panel.set_status(tr(reason))
		hud.show_toast(tr(reason))


func _on_station_upgraded(id: StringName, station: StringName, level: int) -> void:
	_rebuild_town(id)
	hud.show_toast(tr("STATION_UPGRADED") % [tr(world.data.cities[id].name_key()), tr("STATION_" + String(station).to_upper()), level])
	if construction_panel.visible:
		construction_panel.refresh()
	if craft_panel.visible:
		craft_panel.refresh()


func _on_city_progressed(id: StringName) -> void:
	var m := world.market(id)
	if m and floori(m.growth.progress() * 20.0) != _town_step.get(id, -1):
		_rebuild_town(id)
	if construction_panel.visible:
		construction_panel.refresh()


func _on_station_opened(station: StringName) -> void:
	var name_text := String(station)
	if name_text.begins_with("guild_entrance:"):
		_use_guild_entrance(StringName(name_text.get_slice(":", 1)))
	elif station == &"guild_exit":
		_leave_hall()
	elif name_text.begins_with("guild_"):
		guild_panel.open_for(world, GuildPanel.Tab.SEAT)
	elif station == &"market":
		open_market(false)
	elif station == &"bank":
		open_market(false, MarketPanel.Tab.CLAIMS)
	elif station == &"construction":
		construction_panel.open_for(world)
	elif station == &"notice_board":
		contract_panel.open_for(world)
	else:
		craft_panel.open_station(station)


func open_market(dev: bool, tab: int = -1) -> void:
	var m := world.local_market()
	if m:
		market_panel.open_market(m, world.player_inventory, world.player_wallet, dev, tab)


func _on_wallet_changed() -> void:
	hud.set_silver(world.player_wallet.silver)


func _on_player_traded(item: StringName, amount: int, silver: int, sold: bool) -> void:
	if sold:
		hud.show_toast(tr("MARKET_REMOTE_SOLD") % [amount, Data.item_name(item), silver])
	else:
		hud.show_toast(tr("MARKET_REMOTE_BOUGHT") % [amount, Data.item_name(item)])


func _on_player_order_expired(o: MarketOrder) -> void:
	hud.show_toast(tr("MARKET_EXPIRED") % Data.item_name(o.item))


func _on_party_changed() -> void:
	var rows: Array[Dictionary] = []
	for id in world.population.party:
		var a: Agent = world.population.by_id.get(id)
		if a:
			var ch := world.character(id)
			rows.append({"id": id, "name": a.display_name, "color": ch.color.lightened(0.3) if ch else Color("ffd36a"),
				"portrait": PartyPanel.portrait_of(world, id)})
	hud.set_party(rows)


## Character screen over the pause menu (switch, create, activities, delete).
func _open_characters(create: bool = false) -> void:
	var screen := CharacterScreen.new()
	screen.setup(world.character_summaries(), world.max_characters(), create, true)
	pause_menu.add_child(screen)
	pause_menu.content.hide()
	screen.closed.connect(func() -> void: pause_menu.content.show())
	screen.play_requested.connect(Game.switch_character)
	screen.create_requested.connect(Game.create_character)
	screen.activity_changed.connect(func(id: StringName, act: StringName) -> void:
		world.set_activity(id, act, GameClock.sim_time)
		screen.refresh(world.character_summaries()))
	screen.delete_requested.connect(func(id: StringName) -> void:
		world.delete_character(id, GameClock.sim_time)
		screen.refresh(world.character_summaries()))


func _open_pause() -> void:
	Game.save_now()
	pause_menu.open()


func _toggle_world_map() -> void:
	if map_panel.visible:
		map_panel.close()
	else:
		_open_world_map()


func _toggle_skills() -> void:
	if skill_panel.visible:
		skill_panel.close()
	else:
		skill_panel.open_for(world)


## Own contracts from anywhere; at the notice board the full board opens instead.
func _toggle_contracts() -> void:
	if contract_panel.visible:
		contract_panel.close()
	else:
		contract_panel.open_for(world, true)


func _toggle_party() -> void:
	if party_panel.visible:
		party_panel.close()
	else:
		party_panel.open_for(world)


func _toggle_guild() -> void:
	if guild_panel.visible:
		guild_panel.close()
	else:
		guild_panel.open_for(world)


# --- Guild seat (M11b) ---------------------------------------------------------------

## The player used the entrance of guild `id`: members walk in.
func _use_guild_entrance(id: StringName) -> void:
	var g: Guild = world.guilds.guilds.get(id)
	if g == null:
		return
	if g != world.guilds.player_guild():
		hud.show_toast(tr("GUILD_SEAT_NOT_MEMBER") % GuildRegistry.guild_name(g))
		return
	var err := world.guild_enter()
	if not err.is_empty():
		hud.show_toast(tr(err))
		return
	_open_hall(g)


## Moves the view into the instanced yard (the simulation already holds the player at the door).
func _open_hall(g: Guild) -> void:
	interaction.cancel()
	player_combat.disengage()
	player.stop()
	hall = GuildHallView.new()
	hall.name = "GuildHall"
	hall.origin = GuildHallView.origin_for(world.map, world.data.cities.get(g.city))
	add_child(hall)
	hall.build(world, g)
	Ground.set_flat(hall.ground_rect(), 0.0)
	player.router = Callable()
	player.walkable = hall.is_walkable
	player.global_position = hall.spawn_point()
	_hall_grass = grass.enabled
	grass.enabled = false
	camera_rig.snap_to_target()
	hud.set_zone("%s\n%s" % [tr("GUILD_SEAT_ZONE"), GuildRegistry.guild_name(g)], world.zones.color(ZoneMap.BLUE))


## Drops the yard and gives the player back to the world's ground (no teleport).
func _close_hall() -> void:
	if hall == null:
		return
	hall.queue_free()
	hall = null
	world.guild_leave()
	Ground.clear_flat()
	if world.map:
		player.router = world.map.route
		player.walkable = world.map.is_walkable
	grass.enabled = _hall_grass
	_zone = &"" # the zone label comes back


func _leave_hall() -> void:
	if hall == null:
		return
	interaction.cancel()
	teleport_player(world.player_position)


## The guild changed: rebuild the yard, or leave it when the player is out of the guild.
func _refresh_hall() -> void:
	if hall == null:
		return
	var g := world.guilds.player_guild()
	if g == null:
		_leave_hall()
		return
	if hall.build(world, g) and not hall.is_walkable(player.global_position):
		player.stop()
		player.global_position = hall.spawn_point()


## Fast travel to the entrance of the player's guild.
func _guild_travel() -> void:
	var seats := world.guilds.seats
	var err := world.guild_travel(GameClock.sim_time)
	if err == "GUILD_TRAVEL_ERR_WAIT":
		hud.show_toast(tr(err) % ceili(seats.travel_wait(GameClock.sim_time) / 60.0))
	elif not err.is_empty():
		hud.show_toast(tr(err))
	else:
		interaction.cancel()
		player_combat.disengage()
		teleport_player(world.player_position)
		hud.show_toast(tr("GUILD_TRAVELLED"))


func _toggle_bag() -> void:
	if bag_panel.visible:
		bag_panel.close()
	else:
		bag_panel.open()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause_menu"):
		_open_pause()
		get_viewport().set_input_as_handled()
		return
	if event.is_action_pressed("bag"):
		_toggle_bag()
		return
	if event.is_action_pressed("interact"):
		interaction.action()
		return
	if event.is_action_pressed("mount"):
		_toggle_mount()
		return
	if event.is_action_pressed("world_map"):
		_toggle_world_map()
		return
	if event.is_action_pressed("skills"):
		_toggle_skills()
		return
	if event.is_action_pressed("contracts"):
		_toggle_contracts()
		return
	if event.is_action_pressed("party"):
		_toggle_party()
		return
	if event.is_action_pressed("guild"):
		_toggle_guild()
		return
	for i in 2:
		if event.is_action_pressed("potion_%d" % (i + 1)):
			_drink_potion(i)
			return
	for i in 6:
		if event.is_action_pressed("skill_%d" % (i + 1)):
			_use_skill(i, true)

	# Touch: tap = interact/walk, 1-finger drag = rotate, pinch = zoom.
	var st := event as InputEventScreenTouch
	if st:
		var r := _gestures.touch(st.index, st.position, st.pressed, Time.get_ticks_msec())
		if r.has("tap"):
			_tap(r["tap"])
		return
	var sd := event as InputEventScreenDrag
	if sd:
		var r := _gestures.drag(sd.index, sd.position)
		if r.has("rotate"):
			camera_rig.rotate_by_pixels(r["rotate"])
		if r.has("zoom"):
			camera_rig.zoom_by(r["zoom"])
		return

	# Mouse (real mouse only; touch-emulated mouse events are ignored here).
	if event.device == InputEvent.DEVICE_ID_EMULATION:
		return
	var mb := event as InputEventMouseButton
	if mb:
		match mb.button_index:
			MOUSE_BUTTON_LEFT:
				_mouse_move_held = false
				if mb.pressed:
					_mouse_move_held = not _tap(mb.position)
			MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MIDDLE:
				_mouse_rotate_held = mb.pressed
			MOUSE_BUTTON_WHEEL_UP:
				camera_rig.zoom_by(0.9)
			MOUSE_BUTTON_WHEEL_DOWN:
				camera_rig.zoom_by(1.1)
		return
	var mm := event as InputEventMouseMotion
	if mm and _mouse_rotate_held:
		camera_rig.rotate_by_pixels(mm.relative.x)


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_mouse_move_held = false
		_mouse_rotate_held = false
		_gestures.reset()


## Tap/click in the world. Returns true if it hit something interactive.
func _tap(screen_pos: Vector2) -> bool:
	var hit := _pick(screen_pos)
	if not world.player_unit.alive:
		return true
	if hit is MonsterView:
		interaction.cancel()
		player_combat.select((hit as MonsterView).unit.id, true)
		return true
	if hit is AgentView:
		var aid := (hit as AgentView).agent.id
		var u := world.combat.get_unit(aid)
		if u and u.alive and world.combat.is_enemy(world.player_unit, u):
			interaction.cancel()
			player_combat.select(aid, true)
		else:
			member_card.open_for(world, aid)
		return true
	if hit and interaction.interact_with(hit):
		player_combat.disengage()
		return true
	interaction.cancel()
	player_combat.disengage()
	_walk_to_screen_point(screen_pos)
	return false


func _pick(screen_pos: Vector2) -> Object:
	var cam := camera_rig.camera
	var q := PhysicsRayQueryParameters3D.create(
		cam.project_ray_origin(screen_pos),
		cam.project_ray_origin(screen_pos) + cam.project_ray_normal(screen_pos) * 300.0,
		PhysicsLayers.PICKABLE)
	var res := get_world_3d().direct_space_state.intersect_ray(q)
	return res.get("collider")


func _walk_to_screen_point(screen_pos: Vector2) -> void:
	var cam := camera_rig.camera
	var hit: Variant = Ground.raycast(cam.project_ray_origin(screen_pos), cam.project_ray_normal(screen_pos))
	if hit != null:
		player.move_to(hit as Vector3)


func _on_destination_changed(target: Vector3, active: bool) -> void:
	_marker.visible = active
	_marker.global_position = Ground.at(target, 0.05)


func _make_marker() -> MeshInstance3D:
	var mesh := CylinderMesh.new()
	mesh.top_radius = 0.35
	mesh.bottom_radius = 0.35
	mesh.height = 0.05
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(1, 0.85, 0.3, 0.7)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mesh.material = mat
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.visible = false
	return m


## Renders the world picture on a worker thread (minimap + world map).
func _start_map_image() -> void:
	if world.map == null:
		return
	var map := world.map
	var zones := world.zones
	_map_task = WorkerThreadPool.add_task(func() -> void: _map_image = MapImage.render(map, zones))


func _poll_map_image() -> void:
	if _map_task < 0 or not WorkerThreadPool.is_task_completed(_map_task):
		return
	WorkerThreadPool.wait_for_task_completion(_map_task)
	_map_task = -1
	if _map_image:
		map_texture = ImageTexture.create_from_image(_map_image)
		_map_image = null
		hud.minimap.texture = map_texture


func _open_world_map() -> void:
	if world.map == null:
		return
	map_panel.open_map(world, map_texture, world.player_position if hall else player.global_position, DevConsole.enabled)


func _exit_tree() -> void:
	Ground.clear_flat()
	if world:
		world.guild_leave()
	if _map_task >= 0:
		WorkerThreadPool.wait_for_task_completion(_map_task)
		_map_task = -1


## Puts the player on the ground at `pos` (x, z) and loads the sectors there.
func teleport_player(pos: Vector3) -> void:
	_close_hall()
	player.stop()
	if world.map:
		pos = world.map.nearest_open(pos)
	player.global_position = Ground.at(pos)
	world.player_position = _flat(player.global_position)
	if streamer:
		streamer.load_around_now(player.global_position)
	if camera_rig:
		camera_rig.snap_to_target()


## Simulation position of a 3D point (flat world, y = 0.1 like before M8).
static func _flat(p: Vector3) -> Vector3:
	return Vector3(p.x, 0.1, p.z)


func _build_environment() -> void:
	lighting = WorldLighting.new()
	lighting.name = "Lighting"
	add_child(lighting)
	lighting.setup(world, player)


# --- Dev commands ------------------------------------------------------------

const DEV_COMMANDS: PackedStringArray = ["groundtile", "tp", "speed", "pos", "give", "items", "clearbag", "resetnodes", "deplete", "tpnode", "tpdecor", "save", "wipesave",
	"silver", "market", "book", "skiptime", "traders", "marketreset",
	"agents", "agent", "tpagent", "econ", "agentsim", "agentviews", "agentpanel",
	"chars", "newchar", "switchchar", "activity", "invite", "dismiss", "party", "guilds", "guild", "seat",
	"god", "heal", "gear", "tpcamp", "tpmob", "killnear", "monsters", "carcasses", "knife",
	"zone", "tpzone", "pk", "mastery", "durability", "sack", "fighters", "bandit",
	"sector", "tpsector", "worldmap", "camps", "tpruin", "tpwagon", "tpcity", "mount", "caravans", "wear", "potion", "goto", "town", "growth", "build", "upgrade", "gfx", "contracts", "contractsrefresh", "contractdone"]


const GFX_USAGE := "time <hour>|clock|cycle <min>|quality <low|medium|high>|fog|grass|ground|shadows|soft <0-5>|ao|ssao|shafts|particles [effect 0-1|clear]|grade|tonemap <mode>|exposure <x>"

func _register_dev_commands() -> void:
	DevConsole.register("tp", _cmd_tp, "Teleport player", "<x> <z>")
	DevConsole.register("pose", _cmd_pose, "Play a character animation in a loop (no argument = normal; a share 0-1 stops it there)", "[idle|walk|run|attack|spell|bow|crossbow|gather|skin|mine|woodcut|hit|death|idle_pole] [tool tier 1-6] [share 0-1]")
	DevConsole.register("groundtile", _cmd_groundtile, "Size of the ground texture tile in metres (divides 96)", "[1|1.5|2|3|4|6|8|12]")
	DevConsole.register("speed", _cmd_speed, "Get/set player move speed", "[value]")
	DevConsole.register("pos", _cmd_pos, "Show player position and camera")
	DevConsole.register("cam", _cmd_cam, "Set camera distance, yaw and pitch; dx dz: look that many metres beside the player (shots of a building)", "<distance 4-22> [yaw degrees] [pitch degrees] [dx dz]")
	DevConsole.register("give", _cmd_give, "Add items to the bag", "<item_id|all_tN|tools_tN> [count]")
	DevConsole.register("items", _cmd_items, "List item ids (optional filter)", "[filter]")
	DevConsole.register("clearbag", _cmd_clearbag, "Empty the bag")
	DevConsole.register("resetnodes", _cmd_resetnodes, "Refill all resource nodes")
	DevConsole.register("deplete", _cmd_deplete, "Empty resource nodes near the player (felled trees, mined veins)", "[radius m]")
	DevConsole.register("tpnode", _cmd_tpnode, "Teleport next to the nearest resource node of a type", "<node id, e.g. tree_t1> [biome: glade|forest|highlands|snow|swamp|desert]")
	DevConsole.register("tpdecor", _cmd_tpdecor, "Teleport next to the nearest decor piece of a kind (loaded chunks)", "<decor kind, e.g. glow_shrooms|ice_crystal|leaf_litter>")
	DevConsole.register("save", _cmd_save, "Save the world now")
	DevConsole.register("wipesave", _cmd_wipesave, "Delete the save file (takes effect on next start)")
	DevConsole.register("silver", _cmd_silver, "Add silver (negative = remove)", "<amount>")
	DevConsole.register("market", _cmd_market, "Open the town market from anywhere (full order book)")
	DevConsole.register("book", _cmd_book, "Print the order book of an item", "<item_id>")
	DevConsole.register("skiptime", _cmd_skiptime, "Jump world time forward (markets, respawns catch up)", "<minutes>")
	DevConsole.register("traders", _cmd_traders, "Fake market traders on/off", "[on|off]")
	DevConsole.register("marketreset", _cmd_marketreset, "Reset markets (player orders refunded)")
	DevConsole.register("agents", _cmd_agents, "List simulated players", "[filter]")
	DevConsole.register("agent", _cmd_agent, "Inspect a simulated player", "<id>")
	DevConsole.register("tpagent", _cmd_tpagent, "Teleport next to a simulated player", "<id>")
	DevConsole.register("econ", _cmd_econ, "Economy totals")
	DevConsole.register("treasury", _cmd_treasury, "City treasuries; add silver to one (negative = take)", "[city amount]")
	DevConsole.register("virtual", _cmd_virtual, "Virtual players (other sessions) of a city, or on/off", "[city|on|off]")
	DevConsole.register("sinks", _cmd_sinks, "Silver leaving the game per city; set the station fee / burned tax share", "[fee <0..1>|tax <0..1>]")
	DevConsole.register("agentsim", _cmd_agentsim, "Simulated players on/off", "[on|off]")
	DevConsole.register("agentviews", _cmd_agentviews, "Show simulated players in the world on/off", "[on|off]")
	DevConsole.register("agentpanel", _cmd_agentpanel, "Open the simulated players panel")
	DevConsole.register("chars", _cmd_chars, "List the player's characters")
	DevConsole.register("charscreen", _cmd_charscreen, "Open the character screen (over the pause menu)", "[new = the creator]")
	DevConsole.register("newchar", _cmd_newchar, "Create a character (stays in the world), optionally starting in a city", "[name] [city]")
	DevConsole.register("switchchar", _cmd_switchchar, "Play another character", "<id>")
	DevConsole.register("activity", _cmd_activity, "Set what an inactive character does", "<id> <rest|tree|rock|ore>")
	DevConsole.register("invite", _cmd_invite, "Invite to party (near = closest agent)", "<id|near> [pay|silver/h]")
	DevConsole.register("dismiss", _cmd_dismiss, "Remove from party", "<id|all>")
	DevConsole.register("party", _cmd_party, "Show the party")
	DevConsole.register("guilds", _cmd_guilds, "List the guilds (renown, members, treasury, dues)")
	DevConsole.register("guild", _cmd_guild, "The player's guild: details or an action",
		"[panel [scroll px] [member no|-1] [tab 0-2]|card|<guild id>|found <tag> <name>|join <guild id>|leave|disband|invite <agent id|near> [force]|dues <0-10>|silver <amount>|day [n]]")
	DevConsole.register("seat", _cmd_seat, "The seat of the player's guild: details or an action",
		"[enter|exit|use|place|travel [free]|tp|fill [building]|build <building>|finish|level <building> <0-n>|give <item> <n>]")
	DevConsole.register("god", _cmd_god, "Invulnerable on/off", "[on|off]")
	DevConsole.register("heal", _cmd_heal, "Full health and energy, no cooldowns")
	DevConsole.register("gear", _cmd_gear, "Wear a weapon + armor set", "<weapon type> <plate|leather|cloth> [tier]")
	DevConsole.register("tpcamp", _cmd_tpcamp, "Teleport next to a monster camp", "<wolf|boar|bandit> [tier]")
	DevConsole.register("tpmob", _cmd_tpmob, "Teleport next to the nearest living monster of a kind", "<hare|deer|wolf|...>")
	DevConsole.register("killnear", _cmd_killnear, "Kill monsters within 15 m (loot included)")
	DevConsole.register("monsters", _cmd_monsters, "Monster camps and their state")
	DevConsole.register("carcasses", _cmd_carcasses, "Carcasses waiting to be skinned")
	DevConsole.register("knife", _cmd_knife, "Get a skinning knife", "[tier]")
	DevConsole.register("zone", _cmd_zone, "Zone at the player's position and its rules")
	DevConsole.register("tpzone", _cmd_tpzone, "Teleport into a zone", "<blue|yellow|red|black>")
	DevConsole.register("pk", _cmd_pk, "World PK setting", "[full|no_player|off]")
	DevConsole.register("sector", _cmd_sector, "Current sector, biome, terrain and streaming")
	DevConsole.register("tpsector", _cmd_tpsector, "Teleport to a sector centre", "<A1..H8>")
	DevConsole.register("worldmap", _cmd_worldmap, "Open the world map (with teleport)")
	DevConsole.register("tpcity", _cmd_tpcity, "Teleport to a city market", "<dawnhold|thornwood|frostpeak|stonewatch|mirefen|sunreach>")
	DevConsole.register("mount", _cmd_mount, "Get a mount, put it on and ride", "<horse|ox> [tier]")
	DevConsole.register("caravans", _cmd_caravans, "Merchants travelling between cities")
	DevConsole.register("potion", _cmd_potion, "Get potions and put them in a quick slot", "<heal|energy|resist|might|swift|cleanse> [tier] [slot 1|2]")
	DevConsole.register("goto", _cmd_goto, "Teleport to a building's door in the nearest city", "<station|market|bank|plot id|site>")
	DevConsole.register("town", _cmd_town, "Nearest city's layout: lots, plots, gates")
	DevConsole.register("buildings", _cmd_buildings, "Town buildings as painted models or greybox houses; 'model' draws a station with another file of assets/models/buildings (none = greybox); 'far' where the far mesh takes over; 'shadow' which mesh casts the shadow; no argument = which stations have a model", "[models|greybox|model <station> <file.glb|none>|far <m>|shadow full|proxy]")
	DevConsole.register("contracts", _cmd_contracts, "Contracts: the player's and the offers per city")
	DevConsole.register("contractsrefresh", _cmd_contracts_refresh, "New offers on every board now")
	DevConsole.register("contractdone", _cmd_contract_done, "Fill the player's contracts (hunts done, goods put in the bag)")
	DevConsole.register("growth", _cmd_growth, "City levels and construction progress", "[city]")
	DevConsole.register("upgrade", _cmd_upgrade, "Set a workshop's level in the nearest city (needs the craft guild for deliveries)", "<station> [level]")
	DevConsole.register("gfx", _cmd_gfx, "World looks: time of day, quality, fog, grass, shadows, AO, shafts, particles, colour grading", "[%s]" % GFX_USAGE)
	DevConsole.register("build", _cmd_build, "Finish the current construction (nearest or given city; all = every project)", "[city] [all]")
	DevConsole.register("wear", _cmd_wear, "Get an item and put it on", "<item_id>")
	DevConsole.register("tpruin", _cmd_tpruin, "Teleport to the nearest ruin site (a number: the n-th site in sector order; a layout name: the nearest of that kind)", "[n|gate|temple|house|circle]")
	DevConsole.register("tpwagon", _cmd_tpwagon, "Teleport to a roadside wagon (nearest, or the n-th in road order)", "[n]")
	DevConsole.register("camps", _cmd_camps, "Wild monster camps (nearest first)", "[count]")
	DevConsole.register("fx", _cmd_fx, "Get/set combat effects quality", "[high|low]")
	DevConsole.register("mastery", _cmd_mastery, "Show / set specialization levels", "[type|all] [level]")
	DevConsole.register("durability", _cmd_durability, "Set durability of worn gear (percent)", "<0-100>")
	DevConsole.register("sack", _cmd_sack, "Drop the bag as a sack here")
	DevConsole.register("fighters", _cmd_fighters, "Simulated players with combat units")
	DevConsole.register("bandit", _cmd_bandit, "Put an outlaw next to the player")


func _unregister_dev_commands() -> void:
	for c in DEV_COMMANDS:
		DevConsole.unregister(c)


func _cmd_tp(args: PackedStringArray) -> String:
	if args.size() < 2 or not args[0].is_valid_float() or not args[1].is_valid_float():
		return "Usage: tp <x> <z>"
	interaction.cancel()
	player.stop()
	teleport_player(Vector3(args[0].to_float(), 0.0, args[1].to_float()))
	camera_rig.snap_to_target()
	return "Teleported to %s" % player.global_position


func _cmd_pose(args: PackedStringArray) -> String:
	player.forced_clip = StringName(args[0]) if args.size() > 0 else &""
	player.forced_tier = args[1].to_int() if args.size() > 1 else 1
	player.forced_at = args[2].to_float() if args.size() > 2 else -1.0
	return "pose = %s" % (player.forced_clip if player.forced_clip != &"" else "normal")


func _cmd_groundtile(args: PackedStringArray) -> String:
	if args.size() > 0 and args[0].is_valid_float():
		var m := args[0].to_float()
		var n := EnvTextures.PERIOD / maxf(m, 0.001)
		if m < 1.0 or absf(n - roundf(n)) > 0.001:
			return "ground tile must divide %.0f m (1, 1.5, 2, 3, 4, 6, 8, 12...)" % EnvTextures.PERIOD
		SectorBuilder.set_ground_tile(m)
	return "ground tile = %.1f m" % SectorBuilder.ground_tile()


func _cmd_speed(args: PackedStringArray) -> String:
	if args.size() > 0 and args[0].is_valid_float():
		player.move_speed = clampf(args[0].to_float(), 0.5, 50.0)
	return "speed = %.1f" % player.move_speed


func _cmd_cam(args: PackedStringArray) -> String:
	if args.size() > 0 and args[0].is_valid_float():
		camera_rig.zoom_by(args[0].to_float() / camera_rig.distance)
	if args.size() > 1 and args[1].is_valid_float():
		camera_rig.yaw = deg_to_rad(args[1].to_float())
	if args.size() > 2 and args[2].is_valid_float():
		camera_rig.pitch_degrees = clampf(args[2].to_float(), 5.0, 85.0)
	camera_rig.look_offset = Vector3.ZERO
	if args.size() > 4 and args[3].is_valid_float() and args[4].is_valid_float():
		camera_rig.look_offset = Vector3(args[3].to_float(), 0.0, args[4].to_float())
	camera_rig.snap_to_target()
	return _cmd_pos(PackedStringArray())


func _cmd_pos(_args: PackedStringArray) -> String:
	var p := player.global_position
	return "player (%.1f, %.1f, %.1f) | cam yaw %.0f° dist %.1f pitch %.0f°" % [
		p.x, p.y, p.z, rad_to_deg(camera_rig.yaw), camera_rig.distance, camera_rig.pitch_degrees]


func _cmd_give(args: PackedStringArray) -> String:
	if args.is_empty():
		return "Usage: give <item_id|all_tN|tools_tN> [count]"
	var count := args[1].to_int() if args.size() > 1 and args[1].is_valid_int() else 1
	var ids: Array[StringName] = []
	if args[0].begins_with("all_t") or args[0].begins_with("tools_t"):
		var tools := args[0].begins_with("tools_t")
		var tier := args[0].get_slice("_t", 1).to_int()
		for def: ItemDef in Data.gd.items.values():
			if def.tier == tier and (def.category == &"tool" if tools else def.category in [&"resource", &"refined"]):
				ids.append(def.id)
	elif Data.gd.items.has(StringName(args[0])):
		ids.append(StringName(args[0]))
	else:
		return "Unknown item: %s (see 'items')" % args[0]
	var lines := PackedStringArray()
	for id in ids:
		var left := world.player_inventory.add(id, count)
		lines.append("+%d %s%s" % [count - left, Data.item_name(id), " (torba pełna)" if left > 0 else ""])
	return "\n".join(lines)


func _cmd_items(args: PackedStringArray) -> String:
	var ids := PackedStringArray()
	for id: StringName in Data.gd.items:
		if args.is_empty() or args[0] in String(id):
			ids.append(String(id))
	ids.sort()
	return ", ".join(ids)


func _cmd_clearbag(_args: PackedStringArray) -> String:
	world.player_inventory.clear()
	return "Bag emptied"


func _cmd_resetnodes(_args: PackedStringArray) -> String:
	for n: ResourceNodeState in world.nodes.values():
		n.refill()
	return "%d nodes refilled" % world.nodes.size()


func _cmd_deplete(args: PackedStringArray) -> String:
	var r := args[0].to_float() if args.size() > 0 and args[0].is_valid_float() else 6.0
	var here := _flat(player.global_position)
	var count := 0
	for n: ResourceNodeState in world.nodes.values():
		if not n.is_depleted() and _flat(n.position).distance_to(here) <= r:
			while n.harvest(world.sim_time):
				pass
			count += 1
	return "%d nodes depleted within %.0f m" % [count, r]


func _cmd_tpnode(args: PackedStringArray) -> String:
	if args.is_empty():
		return "Usage: tpnode <node id> [biome id]"
	var here := _flat(player.global_position)
	var best: ResourceNodeState = null
	for n: ResourceNodeState in world.nodes.values():
		if args.size() > 1 and str(world.map.biome_at(n.position).get("id", "")) != args[1]:
			continue
		if String(n.def.id) == args[0] and (best == null or _flat(n.position).distance_to(here) < _flat(best.position).distance_to(here)):
			best = n
	if best == null:
		return "No node %s" % args[0]
	interaction.cancel()
	player.stop()
	teleport_player(best.position + Vector3(1.6, 0.0, 1.6))
	camera_rig.snap_to_target()
	return "Next to %s %s at %s" % [best.def.id, best.uid, best.position]


## Dev: next to the nearest piece of a decor kind (visuals.json decor_models) in the loaded chunks.
func _cmd_tpdecor(args: PackedStringArray) -> String:
	if args.is_empty():
		return "Usage: tpdecor <decor kind, e.g. glow_shrooms> (looks in the chunks loaded around the player)"
	var here := _flat(player.global_position)
	var best := Vector3.INF
	var count := 0
	for root: Node3D in streamer.loaded.values():
		for child in root.get_children():
			var mmi := child as MultiMeshInstance3D
			if mmi == null or SectorBuilder.base_kind(String(mmi.name).trim_prefix("@").trim_prefix("Decor_")) != args[0]:
				continue
			for i in mmi.multimesh.instance_count:
				var p := mmi.multimesh.get_instance_transform(i).origin
				count += 1
				if best == Vector3.INF or _flat(p).distance_to(here) < _flat(best).distance_to(here):
					best = p
	if best == Vector3.INF:
		return "No %s in the loaded chunks" % args[0]
	interaction.cancel()
	player.stop()
	teleport_player(best + Vector3(0.0, 0.0, 1.8))
	camera_rig.snap_to_target()
	return "Next to %s at %s (%d in the loaded chunks)" % [args[0], best, count]


func _cmd_save(_args: PackedStringArray) -> String:
	Game.save_now()
	return "Saved to %s" % ProjectSettings.globalize_path(SaveService.save_path())


func _cmd_wipesave(_args: PackedStringArray) -> String:
	SaveService.delete_save()
	return "Save deleted. Note: the game autosaves again (every 60 s, on menu/quit)."


func _cmd_silver(args: PackedStringArray) -> String:
	if args.is_empty() or not args[0].is_valid_int():
		return "Usage: silver <amount>"
	var w := world.player_wallet
	w.add(maxi(args[0].to_int(), -w.silver))
	return "silver = %d" % w.silver


func _cmd_market(_args: PackedStringArray) -> String:
	open_market(true)
	return "Market opened (dev view)"


func _cmd_book(args: PackedStringArray) -> String:
	if args.is_empty() or not Data.gd.items.has(StringName(args[0])):
		return "Usage: book <item_id> (see 'items')"
	var m := world.local_market()
	var id := StringName(args[0])
	var lines := PackedStringArray()
	var s := m.stats(id)
	lines.append("%s: ref %.1f (base %.1f), last %d, avg24h %.1f" % [id, m.traders.ref[id], m.traders.base[id], s["last"], s["avg"]])
	var sells: Array = m.book.orders(id, false)
	for i in range(sells.size() - 1, -1, -1):
		var o: MarketOrder = sells[i]
		lines.append("  SELL %d x %d  %s" % [o.price, o.amount, o.owner])
	lines.append("  ----")
	for o: MarketOrder in m.book.orders(id, true):
		lines.append("  BUY  %d x %d  %s" % [o.price, o.amount, o.owner])
	return "\n".join(lines)


func _cmd_skiptime(args: PackedStringArray) -> String:
	if args.is_empty() or not args[0].is_valid_float():
		return "Usage: skiptime <minutes>"
	var t := GameClock.sim_time + args[0].to_float() * 60.0
	GameClock.set_time(t)
	var started := Time.get_ticks_msec()
	world.update(t)
	return "Time +%s min (t=%.0f s), took %d ms" % [args[0], t, Time.get_ticks_msec() - started]


func _cmd_traders(args: PackedStringArray) -> String:
	if world.markets.is_empty():
		return "no markets"
	for m: CityMarket in world.markets.values():
		if not args.is_empty():
			m.traders.enabled = args[0] != "off"
	return "traders: %s" % ("on" if world.local_market().traders.enabled else "off")


func _cmd_marketreset(_args: PackedStringArray) -> String:
	for m: CityMarket in world.markets.values():
		for o in m.player_orders():
			m.cancel_player_order(o.id, null)
		m.book.clear()
		m.history.clear()
		m.traders.ref.merge(m.traders.base, true)
		m.traders.next_step = GameClock.sim_time - 3600.0
		m.update(GameClock.sim_time)
	return "Markets reset (player orders returned to pickup)"


func _cmd_agents(args: PackedStringArray) -> String:
	var lines := PackedStringArray()
	for a in world.population.agents:
		var line := "%s %s %s T%d · %s · %d" % [a.id, a.display_name, a.profession, a.tier, world.population.describe_task(a), a.wallet.silver]
		if args.is_empty() or args[0] in line:
			lines.append(line)
	return "\n".join(lines)


func _cmd_agent(args: PackedStringArray) -> String:
	if args.is_empty() or not world.population.by_id.has(StringName(args[0])):
		return "Usage: agent <id> (see 'agents')"
	return world.population.describe(world.population.by_id[StringName(args[0])], GameClock.sim_time)


func _cmd_tpagent(args: PackedStringArray) -> String:
	if args.is_empty() or not world.population.by_id.has(StringName(args[0])):
		return "Usage: tpagent <id>"
	var a: Agent = world.population.by_id[StringName(args[0])]
	if not a.online or not a.in_world:
		return "%s is not in the world now (%s)" % [a.display_name, world.population.describe_task(a)]
	var p := a.position_at(GameClock.sim_time)
	return _cmd_tp(PackedStringArray([str(p.x + 2.0), str(p.z + 2.0)]))


func _cmd_econ(_args: PackedStringArray) -> String:
	return AgentPanel.economy_summary(world)


func _cmd_treasury(args: PackedStringArray) -> String:
	if args.size() >= 2 and world.markets.has(StringName(args[0])) and args[1].is_valid_int():
		var m: CityMarket = world.markets[StringName(args[0])]
		m.treasury += args[1].to_int()
	var lines: Array[String] = []
	for id in GameData.sorted_ids(world.markets.keys()):
		var m: CityMarket = world.markets[id]
		lines.append("%s: %d (%d%% of a day of demand, skup ×%.2f)" % [id, m.treasury, roundi(m.treasury_fill() * 100.0), m.buyer.treasury_mult(m)])
	return "\n".join(lines)


func _cmd_virtual(args: PackedStringArray) -> String:
	var v := world.virtual
	if not args.is_empty() and args[0] in ["on", "off"]:
		v.enabled = args[0] == "on"
		return "virtual players: %s" % ("on" if v.enabled else "off")
	var city := StringName(args[0]) if not args.is_empty() else world.nearest_city(world.player_position)
	var lines: Array[String] = ["virtual players of %s: %d (%s)" % [city, v.city_members(city), "on" if v.enabled else "off"]]
	for g in v.groups:
		if g.city == city:
			lines.append("%s T%d ×%d · silver %d · %d/day each · %s" % [
				g.profession, g.tier, g.members, g.wallet.silver, roundi(g.income), g.recipe if g.recipe != &"" else "-"])
	return "\n".join(lines)


func _cmd_sinks(args: PackedStringArray) -> String:
	if args.size() >= 2 and args[0] in ["fee", "tax"]:
		for m: CityMarket in world.markets.values():
			if args[0] == "fee":
				m.station_fee = maxf(0.0, args[1].to_float())
			else:
				m.tax_burn_share = clampf(args[1].to_float(), 0.0, 1.0)
	var lines: Array[String] = []
	var total := 0
	for m: CityMarket in world.markets.values():
		total += int(m.totals.get("burned", 0))
		lines.append("%s: burned %d (stations %d) · treasury %d (%d%%)" % [m.city.id, m.totals.get("burned", 0),
			m.totals.get("station_fees", 0), m.treasury, roundi(m.treasury_fill() * 100.0)])
	var m0: CityMarket = world.markets.values()[0]
	lines.push_front("silver burned: %d · station fee %d%% · burned tax %d%%" % [total, roundi(m0.station_fee * 100.0), roundi(m0.tax_burn_share * 100.0)])
	return "\n".join(lines)


func _cmd_agentsim(args: PackedStringArray) -> String:
	if not args.is_empty():
		world.population.enabled = args[0] != "off"
	return "simulated players: %s" % ("on" if world.population.enabled else "off")


func _cmd_agentviews(args: PackedStringArray) -> String:
	if not args.is_empty():
		agent_views.visible_agents = args[0] != "off"
	return "agent views: %s (%d visible)" % ["on" if agent_views.visible_agents else "off", agent_views.visible_count()]


func _cmd_agentpanel(_args: PackedStringArray) -> String:
	agent_panel.open_for(world)
	return "Agent panel opened"


func _cmd_chars(_args: PackedStringArray) -> String:
	var lines := PackedStringArray()
	for r in world.character_summaries():
		lines.append("%s %s%s · %s %s" % [r["id"], r["name"], " (aktywna)" if r["active"] else "", r["activity"], r["status"]])
	return "\n".join(lines)


func _cmd_charscreen(args: PackedStringArray) -> String:
	_open_pause()
	_open_characters(args.size() > 0 and args[0] == "new")
	return "character screen"


func _cmd_newchar(args: PackedStringArray) -> String:
	var names: Array = Data.gd.rules.get("characters", {}).get("default_names", ["Wędrowiec"])
	var colors: Array = Data.gd.rules.get("characters", {}).get("colors", ["3d6fb6"])
	var words := Array(args)
	var city := ""
	if not words.is_empty() and Data.gd.cities.has(StringName(str(words[-1]))):
		city = str(words.pop_back()) # last word naming a city: start there (D-384)
	var look := {"name": " ".join(words) if not words.is_empty() else str(names[randi() % names.size()]),
		"color": str(colors[randi() % colors.size()]), "height": randf_range(0.9, 1.1), "build": randf_range(0.85, 1.2), "city": city}
	var ch := world.create_character(look, GameClock.sim_time)
	return "Created %s (%s) in %s" % [ch.display_name, ch.id, ch.home] if ch else "No free character slot"


func _cmd_switchchar(args: PackedStringArray) -> String:
	if args.is_empty() or world.character(StringName(args[0])) == null:
		return "Usage: switchchar <id> (see 'chars')"
	Game.switch_character(StringName(args[0]))
	return "Switching..."


func _cmd_activity(args: PackedStringArray) -> String:
	if args.size() < 2 or world.character(StringName(args[0])) == null:
		return "Usage: activity <id> <rest|tree|rock|ore>"
	world.set_activity(StringName(args[0]), StringName(args[1]), GameClock.sim_time)
	return "%s: %s" % [args[0], world.character(StringName(args[0])).activity]


func _cmd_invite(args: PackedStringArray) -> String:
	if args.is_empty():
		return "Usage: invite <id|near> [pay|silver/h]"
	var id := StringName(args[0])
	if args[0] == "near":
		var best := INF
		id = &""
		for a in world.population.agents:
			if a.online and a.in_world and not world.population.party.has(a.id):
				var d := a.position_at(GameClock.sim_time).distance_to(world.player_position)
				if d < best:
					best = d
					id = a.id
	var a: Agent = world.population.by_id.get(id)
	if a == null:
		return "No such agent"
	var pay := 0
	if args.size() > 1:
		pay = world.population.expected_wage(a) if args[1] == "pay" else args[1].to_int()
	var err := world.population.invite(id, pay, GameClock.sim_time)
	return "%s joined (%d/h)" % [a.display_name, pay] if err.is_empty() else "%s: %s" % [a.display_name, tr(err).replace("%s", a.display_name)]


func _cmd_guilds(_args: PackedStringArray) -> String:
	var reg := world.guilds
	var lines: Array[String] = []
	for id in GameData.sorted_ids(reg.guilds.keys()):
		var g: Guild = reg.guilds[id]
		var levels := PackedStringArray()
		for b in reg.seats.building_ids():
			levels.append("%s %d" % [b, reg.seats.level(g, b)])
		var stored := 0
		for item: StringName in g.stock:
			stored += g.stock[item]
		lines.append("%s [%s] %s · %s · %d/%d members (master %s) · renown %d · treasury %d · dues %d%% · %s%s · store %d" % [g.id, g.tag,
			GuildRegistry.guild_name(g), g.city, g.members.size(), reg.max_members(g), reg.member_name(g.master()), roundi(reg.renown(g, world.sim_time)),
			g.treasury.silver, roundi(g.dues * 100.0), ", ".join(levels), " (building %s)" % g.build["id"] if not g.build.is_empty() else "", stored])
	lines.append("treasuries together: %d silver" % reg.total_silver())
	return "\n".join(lines)


func _cmd_guild(args: PackedStringArray) -> String:
	var reg := world.guilds
	var t := GameClock.sim_time
	var sub := args[0] if not args.is_empty() else ""
	var result := ""
	match sub:
		"panel": # with arguments: open scrolled down, optionally with the n-th member selected
			if args.size() > 1:
				if not guild_panel.visible:
					_toggle_guild()
				guild_panel.show_at(args[1].to_int(), args[2].to_int() if args.size() > 2 else -1, args[3].to_int() if args.size() > 3 else -1)
			else:
				_toggle_guild()
			return "guild panel: %s" % ("open" if guild_panel.visible else "closed")
		"card": # the card of the nearest simulated player (invite to the guild button)
			var near: Agent = null
			for a in world.population.agents:
				if a.online and a.in_world and not a.owned and (near == null or a.position_at(t).distance_to(world.player_position) < near.position_at(t).distance_to(world.player_position)):
					near = a
			if near == null:
				return "Nobody around"
			member_card.open_for(world, near.id)
			return "card: %s" % near.display_name
		"found": # free of charge in dev mode: the cost is added first
			if args.size() < 3:
				return "Usage: guild found <tag> <name>"
			var city := world.city_at(world.player_position)
			world.player_wallet.add(reg.found_cost())
			result = reg.found(" ".join(args.slice(2)), args[1], city if city != &"" else world.nearest_city(world.player_position), t, world.player_position)
			if not result.is_empty():
				world.player_wallet.pay(reg.found_cost())
		"join":
			result = reg.join(StringName(args[1]), t) if args.size() > 1 else "Usage: guild join <guild id>"
		"leave":
			result = reg.leave(t)
		"disband":
			result = reg.disband(t)
		"invite":
			if args.size() < 2:
				return "Usage: guild invite <agent id|near> [force]"
			var id := StringName(args[1])
			if args[1] == "near":
				var best := INF
				id = &""
				for a in world.population.agents:
					var d := a.position_at(t).distance_to(world.player_position)
					if a.online and a.in_world and not a.owned and not reg.is_guildmate(a.id) and d < best:
						best = d
						id = a.id
			var a: Agent = world.population.by_id.get(id)
			if a == null:
				return "No such agent"
			var g := reg.player_guild()
			if args.size() > 2 and args[2] == "force" and g and not g.has(id):
				var old := reg.guild_of(id)
				if old:
					reg._discharge(old, id)
				reg._enlist(g, id, Guild.RECRUIT, t)
				reg.changed.emit()
				return "%s enlisted" % a.display_name
			var chance := reg.invite_chance(a, t)
			result = reg.invite(id, t)
			return "%s (T%d, chance %d%%): %s" % [a.display_name, a.tier, roundi(chance * 100.0), "joined" if result.is_empty() else tr(result).replace("%s", a.display_name)]
		"dues":
			result = reg.set_dues(args[1].to_float() / 100.0) if args.size() > 1 else "Usage: guild dues <0-10>"
		"silver":
			var g := reg.player_guild()
			if g == null or args.size() < 2:
				return "Usage: guild silver <amount> (in a guild)"
			g.treasury.add(args[1].to_int())
			reg.changed.emit()
		"day": # run the daily round now (dues, promotions, comings and goings)
			for i in (maxi(1, args[1].to_int()) if args.size() > 1 else 1):
				reg._daily(t + i * 86400.0)
		_:
			if sub != "" and not reg.guilds.has(StringName(sub)):
				return "Unknown: %s" % sub
	if not result.is_empty():
		return tr(result)
	var g: Guild = reg.guilds.get(StringName(sub)) if reg.guilds.has(StringName(sub)) else reg.player_guild()
	if g == null:
		return "No guild (guilds lists them; guild found <tag> <name> | guild join <id>)"
	var lines: Array[String] = ["[%s] %s · %s · renown %d · treasury %d (yours %d) · dues %d%%" % [g.tag, GuildRegistry.guild_name(g), g.city,
		roundi(reg.renown(g, t)), g.treasury.silver, reg.player_balance(g), roundi(g.dues * 100.0)]]
	for m in g.sorted_members():
		var e: Dictionary = g.members[m]
		lines.append("  %s %s T%d · %s · paid %d · day %d" % [m, reg.member_name(m), reg.member_tier(m),
			tr(GuildRegistry.rank_key(int(e["rank"]))), int(e["paid"]), floori(float(e["joined"]) / 86400.0)])
	for e: Dictionary in g.log:
		lines.append("  d%d %s" % [floori(float(e["t"]) / 86400.0), GuildPanel.describe_entry(str(e["key"]), e["args"])])
	return "\n".join(lines)


func _cmd_seat(args: PackedStringArray) -> String:
	var reg := world.guilds
	var seats := reg.seats
	var t := GameClock.sim_time
	var g := reg.player_guild()
	if g == null:
		return "No guild (guild found <tag> <name> | guild join <id>)"
	var sub := args[0] if not args.is_empty() else ""
	var result := ""
	match sub:
		"enter": # from anywhere: first to the door
			if hall:
				return "Already inside"
			if not g.has_entrance:
				return tr("GUILD_SEAT_ERR_NO_ENTRANCE")
			teleport_player(world.guild_door_spot(g))
			world.player_unit.last_combat = -1.0e9
			result = world.guild_enter()
			if result.is_empty():
				_open_hall(g)
				return "Inside the seat of [%s]" % g.tag
		"exit":
			_leave_hall()
			return "Outside"
		"use": # the action button: use what is in reach (the entrance, a building, the gate)
			interaction.action()
			return "used: %s" % ("inside" if hall else "outside")
		"place": # free of charge in dev mode
			g.treasury.add(seats.move_cost(g))
			result = seats.place_entrance(world.player_position, t)
			if not result.is_empty():
				g.treasury.pay(seats.move_cost(g))
		"travel":
			if args.size() > 1 and args[1] == "free":
				seats.travel_ready_at = 0.0
			var fee := seats.travel_fee(g, world.player_position, world.player_inventory)
			_guild_travel()
			return "travel: fee %d, next in %d s" % [fee, roundi(seats.travel_wait(t))]
		"tp":
			if not g.has_entrance:
				return tr("GUILD_SEAT_ERR_NO_ENTRANCE")
			teleport_player(world.guild_door_spot(g))
			return "At the entrance"
		"fill": # goods and silver for the next level of one building (default: every open one)
			for id in seats.building_ids():
				if args.size() > 1 and String(id) != args[1]:
					continue
				var ld := seats.level_data(id, seats.level(g, id) + 1)
				if ld.is_empty():
					continue
				for item: StringName in ld["cost"]:
					g.stock[item] = g.stock.get(item, 0) + int(ld["cost"][item])
				g.treasury.add(int(ld["silver"]))
			reg.changed.emit()
		"build":
			result = seats.start_build(StringName(args[1]), t) if args.size() > 1 else "Usage: seat build <building>"
		"finish":
			if not seats.finish_build(g, t):
				return "Nothing is being built"
		"level":
			if args.size() < 3 or seats.building(StringName(args[1])).is_empty():
				return "Usage: seat level <building> <level>; buildings: %s" % str(seats.building_ids())
			seats.set_level(g, StringName(args[1]), args[2].to_int())
		"give":
			if args.size() < 2 or Data.gd.item(StringName(args[1])) == null:
				return "Usage: seat give <item> [n]"
			var n := args[2].to_int() if args.size() > 2 else 100
			g.stock[StringName(args[1])] = g.stock.get(StringName(args[1]), 0) + n
			reg.changed.emit()
		"":
			pass
		_:
			return "Unknown: %s" % sub
	if not result.is_empty():
		return tr(result)
	var lines: Array[String] = ["[%s] entrance %s · treasury %d · members %d/%d · travel fee %d, wait %d s%s" % [g.tag,
		("%.0f, %.0f" % [g.entrance.x, g.entrance.z]) if g.has_entrance else "none", g.treasury.silver, g.members.size(), reg.max_members(g),
		seats.travel_fee(g, world.player_position, world.player_inventory), roundi(seats.travel_wait(t)), " · INSIDE" if hall else ""]]
	for id in seats.building_ids():
		var err := seats.build_error(g, id)
		lines.append("  %s %d/%d%s%s" % [id, seats.level(g, id), seats.max_level(id),
			(" · building level %d, %d min left" % [int(g.build["level"]), ceili((float(g.build["until"]) - t) / 60.0)]) if g.build.get("id", &"") == id else "",
			"" if err.is_empty() else " · " + err])
	var stock := PackedStringArray()
	for item in GameData.sorted_ids(g.stock.keys()):
		stock.append("%s %d" % [item, g.stock[item]])
	lines.append("  store: %s" % (", ".join(stock) if not stock.is_empty() else "empty"))
	var want := seats.wanted(g)
	var wanted := PackedStringArray()
	for item in GameData.sorted_ids(want.keys()):
		wanted.append("%s %d" % [item, want[item]])
	lines.append("  wanted: %s" % (", ".join(wanted) if not wanted.is_empty() else "nothing"))
	return "\n".join(lines)


func _cmd_dismiss(args: PackedStringArray) -> String:
	if args.is_empty() or args[0] == "all":
		world.population.dissolve_party(GameClock.sim_time)
		return "Party dissolved"
	world.population.leave_party(StringName(args[0]), GameClock.sim_time)
	return "Removed %s" % args[0]


func _cmd_party(_args: PackedStringArray) -> String:
	var pop := world.population
	if pop.party.is_empty():
		return "Party is empty"
	var lines := PackedStringArray()
	for id in pop.party:
		var a: Agent = pop.by_id[id]
		lines.append("%s %s · %s · %d/h · bag %.0f kg" % [id, a.display_name, pop.describe_task(a), pop.party_pay.get(id, 0), a.inventory.total_weight()])
	return "\n".join(lines)


var _god: bool = false


func _cmd_god(args: PackedStringArray) -> String:
	_god = args.is_empty() or args[0] != "off"
	if _god and not world.combat.event.is_connected(_god_heal):
		world.combat.event.connect(_god_heal)
	elif not _god and world.combat.event.is_connected(_god_heal):
		world.combat.event.disconnect(_god_heal)
	return "god mode: %s" % ("on" if _god else "off")


func _god_heal(e: Dictionary) -> void:
	if e["type"] == "damage" and e["id"] == &"player":
		world.player_unit.hp = world.player_unit.max_hp


func _cmd_heal(_args: PackedStringArray) -> String:
	var u := world.player_unit
	if not u.alive:
		_respawn()
		death_screen.hide()
	u.hp = u.max_hp
	u.energy = u.max_energy
	u.cooldowns.clear()
	return "healed"


func _cmd_gear(args: PackedStringArray) -> String:
	if args.size() < 2:
		return "Usage: gear <weapon type> <plate|leather|cloth> [tier]"
	var tier := clampi(args[2].to_int(), 1, GameData.MAX_TIER) if args.size() > 2 else 1
	var eq := world.active_character().equipment
	var ids := ["%s_t%d" % [args[0], tier]]
	for slot in ["head", "chest", "hands", "feet"]:
		ids.append("%s_%s_t%d" % [args[1], slot, tier])
	for id: String in ids:
		if not Data.gd.items.has(StringName(id)):
			return "Unknown item %s" % id
		eq.wear(StringName(id))
	return "Wearing %s" % ", ".join(ids)


func _cmd_tpcamp(args: PackedStringArray) -> String:
	var kind := StringName(args[0]) if not args.is_empty() else &"wolf"
	var tier := args[1].to_int() if args.size() > 1 else 0
	# Exact tier first (any tier when not given), then the closest tier; nearest camp wins ties.
	var best: Dictionary = {}
	var best_score := INF
	for m in world.monsters.monsters:
		if m["def"].id != kind:
			continue
		var score := (0.0 if tier == 0 else absf(float(m["tier"]) - tier) * 1.0e6) + (m["home"] as Vector3).distance_to(world.player_position)
		if score < best_score:
			best_score = score
			best = m
	if best.is_empty():
		return "No camp %s" % kind
	var h: Vector3 = best["home"]
	return _cmd_tp(PackedStringArray([str(h.x + 12.0), str(h.z)])) + " (%s T%d)" % [kind, best["tier"]]


## Next to the nearest living monster of a kind (3 m south of it, so it shows above the player).
func _cmd_tpmob(args: PackedStringArray) -> String:
	var kind := StringName(args[0]) if not args.is_empty() else &"wolf"
	var best: Combatant = null
	for m in world.monsters.monsters:
		var u: Combatant = m["unit"]
		if m["def"].id == kind and u.alive and (best == null or u.position.distance_to(world.player_position) < best.position.distance_to(world.player_position)):
			best = u
	if best == null:
		return "No living %s" % kind
	return _cmd_tp(PackedStringArray([str(best.position.x), str(best.position.z + 3.0)])) + " (%s)" % kind


func _cmd_killnear(_args: PackedStringArray) -> String:
	var n := 0
	for m in world.monsters.monsters:
		var u: Combatant = m["unit"]
		if u.alive and u.position.distance_to(world.player_position) < 15.0:
			world.combat._damage(world.player_unit, u, 1.0e9, "true", true)
			n += 1
	return "Killed %d" % n


func _cmd_carcasses(_args: PackedStringArray) -> String:
	var lines := PackedStringArray()
	for c in world.carcasses:
		var p: Vector3 = c["pos"]
		lines.append("%s T%d %s at %.0f,%.0f, %ds left" % [c["monster"], c["tier"], c["items"], p.x, p.z,
			int(c["expires"] - GameClock.sim_time)])
	return "\n".join(lines) if not lines.is_empty() else "No carcasses"


func _cmd_knife(args: PackedStringArray) -> String:
	var tier := clampi(args[0].to_int(), 1, 6) if args.size() > 0 else 1
	var id := StringName("skinning_knife_t%d" % tier)
	world.player_inventory.add(id, 1)
	return "Got %s" % Data.item_name(id)


func _cmd_monsters(_args: PackedStringArray) -> String:
	var lines := PackedStringArray()
	for m in world.monsters.monsters:
		var u: Combatant = m["unit"]
		lines.append("%s %s T%d hp %d/%d %s" % [u.id, m["def"].id, m["tier"], u.hp, u.max_hp,
			("→ " + String(u.target)) if u.target != &"" else ("dead %ds" % (m["respawn_at"] - GameClock.sim_time) if not u.alive else "")])
	return "\n".join(lines)



func _cmd_zone(_args: PackedStringArray) -> String:
	var p := player.global_position
	var z := world.zones.zone_at(p)
	var zs := world.zones
	return "%s %s · durability -%d%% · bag loss %s · outlaws %s · loot x%.1f · gather +%d%% · PK %s" % [
		z, zs.area_at(p), zs.durability_loss(z), zs.bag_loss(z, world.pk_mode), zs.is_lawless(z),
		zs.loot_mult(z), roundi(zs.gather_bonus(z) * 100.0), world.pk_mode]


func _cmd_tpzone(args: PackedStringArray) -> String:
	var key := args[0] if not args.is_empty() else "red"
	if not key in ["blue", "yellow", "red", "black"]:
		return "Usage: tpzone <blue|yellow|red|black>"
	if world.map == null:
		return "No world map"
	# Centre of the nearest sector whose tier gives that zone.
	var p := player.global_position
	var best := Vector2.ZERO
	var best_d := INF
	for sy in world.map.sectors.y:
		for sx in world.map.sectors.x:
			var s := Vector2i(sx, sy)
			if String(world.zones.zone_of_tier(world.map.tier_of_sector(s))) != key:
				continue
			var c := world.map.sector_rect(s).get_center()
			var d := c.distance_to(Vector2(p.x, p.z))
			if d < best_d:
				best_d = d
				best = c
	if best_d == INF:
		return "No %s sector" % key
	return _cmd_tp(PackedStringArray([str(best.x), str(best.y)]))


func _cmd_pk(args: PackedStringArray) -> String:
	if not args.is_empty():
		if not WorldState.PK_MODES.has(StringName(args[0])):
			return "Usage: pk [full|no_player|off]"
		world.pk_mode = StringName(args[0])
	return "PK: %s" % world.pk_mode


func _cmd_sector(_args: PackedStringArray) -> String:
	if world.map == null:
		return "No world map"
	var p := player.global_position
	var s := world.map.sector_at(p)
	var smp := world.map.sample(p.x, p.z)
	var nodes: PackedStringArray = world.sector_nodes.get(s, PackedStringArray())
	return "%s %s · height %.1f · mountain %.2f · water %.2f · nodes %d · loaded sectors %d · monsters %d" % [
		WorldMap.sector_name(s), world.map.biome_id_at(p), smp.x, smp.y, smp.z, nodes.size(),
		streamer.loaded.size(), world.monsters.monsters.size()]


func _cmd_tpsector(args: PackedStringArray) -> String:
	if world.map == null or args.is_empty() or args[0].length() < 2:
		return "Usage: tpsector <A1..H8>"
	var name := args[0].to_upper()
	var s := Vector2i(name.unicode_at(0) - 65, name.substr(1).to_int() - 1)
	if s.x < 0 or s.y < 0 or s.x >= world.map.sectors.x or s.y >= world.map.sectors.y:
		return "No sector %s" % name
	var c := world.map.sector_rect(s).get_center()
	teleport_player(Vector3(c.x, 0, c.y))
	return "Teleported to %s (%s)" % [name, world.map.biome_of_sector(s).get("id", "")]


func _cmd_worldmap(_args: PackedStringArray) -> String:
	_open_world_map()
	return "World map"


func _cmd_tpcity(args: PackedStringArray) -> String:
	var id := StringName(args[0]) if not args.is_empty() else world.home_city()
	if not Data.gd.cities.has(id):
		return "Cities: %s" % ", ".join(GameData.sorted_ids(Data.gd.cities.keys()))
	interaction.cancel()
	teleport_player(Data.gd.cities[id].station_pos(&"market") + Vector3(0, 0, 3))
	return "Teleported to %s" % id


func _cmd_goto(args: PackedStringArray) -> String:
	var city: CityDef = Data.gd.cities[world.nearest_city(world.player_position)]
	var want := StringName(args[0]) if not args.is_empty() else &""
	for lot in city.lots:
		if lot["station"] == want or lot["plot"] == want or (want == &"site" and bool(lot.get("site", false))):
			interaction.cancel()
			teleport_player(city.center + (lot["door"] as Vector3) + (lot["front"] as Vector3))
			return "At %s in %s" % [want, city.id]
	return "Lots: %s" % ", ".join(_lot_names(city))


func _cmd_buildings(args: PackedStringArray) -> String:
	if not args.is_empty():
		if args[0] == "model" and args.size() >= 3: # until the game is restarted
			StationView.models = StationView.models.duplicate()
			if args[2] == "none":
				StationView.models.erase(args[1])
			else:
				StationView.models[args[1]] = {"model": args[2]}
		elif args[0] in ["models", "greybox"]:
			StationView.use_models = args[0] == "models"
		elif args[0] == "far" and args.size() >= 2 and args[1].is_valid_float():
			StationView.far_distance = maxf(0.0, args[1].to_float())
		elif args[0] == "shadow" and args.size() >= 2 and args[1] in ["full", "proxy"]:
			StationView.full_shadow = args[1] == "full"
		else:
			return "Usage: buildings [models|greybox|model <station> <file.glb|none>|far <metres, 0 = far mesh everywhere>|shadow full|proxy]"
		for id: StringName in world.data.cities:
			_rebuild_town(id)
	var names := PackedStringArray()
	for id: String in StationView.models:
		names.append("%s (%s)" % [id, str((StationView.models[id] as Dictionary).get("model", "?"))])
	return "Buildings: %s, far mesh from %.0f m, shadow %s. Models: %s" % ["models" if StationView.use_models else "greybox",
		StationView.far_distance, "full" if StationView.full_shadow else "proxy", ", ".join(names) if not names.is_empty() else "none"]


func _cmd_town(_args: PackedStringArray) -> String:
	var city: CityDef = Data.gd.cities[world.nearest_city(world.player_position)]
	var plots := city.lots.filter(func(l: Dictionary) -> bool: return l["plot"] != &"")
	return "%s: %dx%d m, %d gates, %d lots (%d free plots)\n%s" % [city.id, int(city.half_size * 2), int(city.half_size * 2),
		city.gates.size(), city.lots.size(), plots.size(), ", ".join(_lot_names(city))]


func _cmd_contracts(_args: PackedStringArray) -> String:
	var b := world.contracts
	var lines := PackedStringArray(["Mine (%d/%d):" % [b.active.size(), b.max_accepted()]])
	for c in b.active:
		lines.append("  #%d %s %s %d/%d reward %d" % [c["id"], c["city"], ContractPanel.describe(c), c["progress"], c["count"], c["reward"]])
	for city: StringName in b.offers:
		for c: Dictionary in b.offers[city]:
			lines.append("  offer #%d %s: %s, reward %d" % [c["id"], city, ContractPanel.describe(c), c["reward"]])
	lines.append("Next refresh in %.0f min" % ((b.next_refresh - world.sim_time) / 60.0))
	return "\n".join(lines)


func _cmd_contracts_refresh(_args: PackedStringArray) -> String:
	world.contracts.refresh(world.sim_time)
	return "Boards refreshed"


func _cmd_contract_done(_args: PackedStringArray) -> String:
	for c in world.contracts.active:
		if c["type"] == "hunt":
			c["progress"] = c["count"]
		else:
			world.player_inventory.add(c["item"], int(c["count"]) - int(c["progress"]))
	world.contracts.changed.emit()
	return "%d contracts ready to turn in" % world.contracts.active.size()


func _cmd_growth(args: PackedStringArray) -> String:
	var ids: Array[StringName] = GameData.sorted_ids(world.markets.keys())
	if not args.is_empty():
		ids = [StringName(args[0])]
	var lines := PackedStringArray()
	for id in ids:
		var m := world.market(id)
		if m == null:
			return "Cities: %s" % ", ".join(GameData.sorted_ids(world.markets.keys()))
		var g := m.growth
		var p := g.current()
		var line := "%s: level %d/%d, built %s" % [id, g.level(), g.max_level(), g.built]
		if not p.is_empty():
			var need := PackedStringArray()
			for item: StringName in p["cost"]:
				need.append("%s %d/%d" % [item, p["cost"][item] - g.remaining(item), p["cost"][item]])
			line += ", now %s %.0f%% (%s)" % [p["id"], g.progress() * 100.0, ", ".join(need)]
		if g.upgrades_unlocked():
			var lv := PackedStringArray()
			for st in g.upgrade_stations():
				lv.append("%s %d" % [st, g.station_level(st)])
			line += "\n  workshops: " + ", ".join(lv)
		lines.append(line)
	return "\n".join(lines)


func _cmd_gfx(args: PackedStringArray) -> String:
	var what := args[0] if not args.is_empty() else ""
	var val := args[1] if args.size() > 1 else ""
	match what:
		"time":
			if not val.is_valid_float():
				return "Usage: gfx time <hour 0-24>"
			lighting.frozen_hour = fposmod(val.to_float(), 24.0)
		"clock":
			lighting.frozen_hour = -1.0
		"cycle":
			if val.is_valid_float():
				lighting.cycle.cycle_minutes = maxf(0.1, val.to_float())
		"fog":
			lighting.fog_on = not lighting.fog_on
		"grass":
			grass.enabled = not grass.enabled
		"ground":
			return "ground textures %s" % ("on" if SectorBuilder.toggle_ground_detail() else "off")
		"shadows":
			lighting.sun.shadow_enabled = not lighting.sun.shadow_enabled
		"quality":
			if not val in WorldLighting.QUALITIES:
				return "Usage: gfx quality <low|medium|high> (this session; the settings keep theirs)"
			lighting.apply_quality(val)
		"grade":
			lighting.grade_on = not lighting.grade_on
		"ao":
			return "baked AO %s" % ("on" if SectorBuilder.toggle_ground_ao() else "off")
		"ssao":
			lighting.env.ssao_enabled = not lighting.env.ssao_enabled
		"shafts":
			lighting.shafts.enabled = not lighting.shafts.enabled
		"particles":
			# No argument: on/off. `<effect> <0-1>` shows an effect anywhere, `clear` drops the overrides.
			var amb := lighting.ambience
			if val == "":
				amb.enabled = not amb.enabled
			elif val == "clear":
				amb.forced.clear()
			elif val in amb.ids() and args.size() > 2 and args[2].is_valid_float():
				amb.forced[val] = clampf(args[2].to_float(), 0.0, 1.0)
			else:
				return "Usage: gfx particles [<%s> <0-1>|clear]" % "|".join(amb.ids())
			var parts := PackedStringArray()
			for id in amb.ids():
				if amb.shown(id) > 0 or amb.forced.has(id):
					parts.append("%s %d%s" % [id, amb.shown(id), "*" if amb.forced.has(id) else ""])
			return "particles %s (x%.2f by quality): %s" % ["on" if amb.enabled else "off", amb.quality_share,
				", ".join(parts) if not parts.is_empty() else "none here"]
		"tonemap":
			if not lighting.set_tonemap(val):
				return "Usage: gfx tonemap <%s>" % "|".join(WorldLighting.TONEMAPS.keys())
		"exposure":
			if not val.is_valid_float():
				return "Usage: gfx exposure <0.5-2>"
			lighting.env.tonemap_exposure = val.to_float()
		"soft":
			if not val.is_valid_int():
				return "Usage: gfx soft <0-5> (soft shadow filter)"
			RenderingServer.directional_soft_shadow_filter_set_quality(clampi(val.to_int(), 0, 5) as RenderingServer.ShadowQuality)
		"":
			pass
		_:
			return "Usage: gfx [%s]" % GFX_USAGE
	return "hour %.1f%s, day %.0f min, quality %s, fog %s, grass %s (%d chunks), shadows %s, ssao %s, shafts %s (%d), grade %s, tonemap %s x%.2f" % [
		lighting.hour(), " (frozen)" if lighting.frozen_hour >= 0.0 else "", lighting.cycle.cycle_minutes, lighting.quality,
		lighting.fog_on, grass.enabled, grass.get_child_count(), lighting.sun.shadow_enabled, lighting.env.ssao_enabled,
		lighting.shafts.enabled, lighting.shafts.max_count, lighting.grade_on, lighting.tonemap_name(), lighting.env.tonemap_exposure]


func _cmd_upgrade(args: PackedStringArray) -> String:
	var m := world.market(world.nearest_city(world.player_position))
	if m == null or args.is_empty():
		return "Usage: upgrade <station> [level]"
	var st := StringName(args[0])
	if not m.growth.upgrade_stations().has(st):
		return "Workshops: %s" % ", ".join(m.growth.upgrade_stations())
	var lvl := args[1].to_int() if args.size() > 1 and args[1].is_valid_int() else m.growth.station_level(st) + 1
	m.growth.set_station_level(st, lvl)
	return "%s: %s level %d (time x%.2f, return %d%%)" % [m.city.id, st, m.growth.station_level(st),
		m.growth.time_mult(st), roundi(m.growth.craft_return(st) * 100.0)]


func _cmd_build(args: PackedStringArray) -> String:
	var id := world.nearest_city(world.player_position)
	if not args.is_empty() and args[0] != "all":
		id = StringName(args[0])
	var m := world.market(id)
	if m == null:
		return "Unknown city"
	var every := args.has("all")
	var done := PackedStringArray()
	while true:
		var p := m.growth.finish_current()
		if p == &"":
			break
		done.append(String(p))
		if not every:
			break
	return "%s: finished %s (level %d)" % [id, ", ".join(done) if not done.is_empty() else "nothing", m.growth.level()]


func _lot_names(city: CityDef) -> PackedStringArray:
	var out := PackedStringArray()
	for lot in city.lots:
		out.append(String(lot["station"]) if lot["station"] != &"" else "%s(%s)" % [lot["plot"], lot["size"]])
	return out


func _cmd_mount(args: PackedStringArray) -> String:
	var kind := args[0] if not args.is_empty() else "horse"
	var tier := clampi(args[1].to_int(), 1, GameData.MAX_TIER) if args.size() > 1 and args[1].is_valid_int() else 1
	var id := StringName("%s_t%d" % [kind, tier])
	if Data.gd.item(id) == null:
		return "Usage: mount <horse|ox> [tier]"
	var ch := world.active_character()
	world.player_inventory.add(id, 1)
	var err := ch.equipment.equip(id, world.player_inventory)
	if not err.is_empty():
		return tr(err)
	world.riding.reset()
	world.riding.mounted = true
	return "Riding %s (speed ×%.2f, carry +%.0f kg)" % [id, Data.gd.item(id).ride_speed, Data.gd.item(id).carry]


func _cmd_potion(args: PackedStringArray) -> String:
	var kind := args[0] if not args.is_empty() else "heal"
	var tier := clampi(args[1].to_int(), 1, GameData.MAX_TIER) if args.size() > 1 and args[1].is_valid_int() else 1
	var slot := clampi(args[2].to_int(), 1, 2) if args.size() > 2 and args[2].is_valid_int() else 1
	var id := StringName("potion_%s_t%d" % [kind, tier])
	if Data.gd.item(id) == null:
		return "Usage: potion <heal|energy|resist|might|swift|cleanse> [tier] [slot]"
	world.player_inventory.add(id, 10)
	world.active_character().equipment.set_potion(slot - 1, id)
	return "10× %s in slot %d" % [id, slot]


func _cmd_wear(args: PackedStringArray) -> String:
	var id := StringName(args[0]) if not args.is_empty() else &""
	if Data.gd.item(id) == null:
		return "Usage: wear <item_id>"
	world.player_inventory.add(id, 1)
	var err := world.active_character().equipment.equip(id, world.player_inventory)
	return tr(err) if not err.is_empty() else "Wearing %s" % id


func _cmd_caravans(_args: PackedStringArray) -> String:
	var lines := PackedStringArray()
	for a in world.population.agents:
		if a.kind == &"haul":
			lines.append("%s %s (%s T%d): %s, %d s.  bag %.0f/%.0f kg" % [a.id, a.display_name, a.city, a.tier,
				world.population.describe_task(a), maxi(0, roundi(a.busy_until - world.sim_time)),
				a.inventory.total_weight(), a.inventory.total_capacity()])
	lines.append("Hauled (sold in other cities): %d" % int(world.population.totals.get("hauled", 0)))
	return "\n".join(lines)


func _cmd_tpruin(args: PackedStringArray) -> String:
	var sites: Array[Vector3] = []
	var names := PackedStringArray()
	var want := args[0] if not args.is_empty() and not args[0].is_valid_int() else "" # a layout name: the nearest such site
	for y in world.map.chunks.y:
		for x in world.map.chunks.x:
			var site := SectorBuilder.ruin_site(world.map, Vector2i(x, y), world.seed_value)
			var layout := SectorBuilder.ruin_layout_name(world.map, Vector2i(x, y), world.seed_value)
			if site != Vector3.INF and (want == "" or layout == want):
				sites.append(site)
				names.append(layout)
	if sites.is_empty():
		return "No ruin sites"
	var pick := 0
	if args.is_empty() or want != "":
		for i in sites.size():
			if sites[i].distance_to(world.player_position) < sites[pick].distance_to(world.player_position):
				pick = i
	else: # n-th site in sector order, stable whatever the player's position
		pick = clampi(args[0].to_int() - 1, 0, sites.size() - 1)
	var c := sites[pick]
	return _cmd_tp(PackedStringArray([str(c.x), str(c.z + 4.0)])) + " (%s at %d, %d, %s; %d sites)" % [names[pick], c.x, c.z, world.map.biome_id_at(c), sites.size()]


func _cmd_tpwagon(args: PackedStringArray) -> String:
	var wagons: Array[Vector3] = []
	for spot: Dictionary in SectorBuilder.wagon_spots(world.map, world.map.bounds, world.seed_value):
		if int(spot["piece"].get("model", 0)) <= 1:
			wagons.append(spot["pos"])
	if wagons.is_empty():
		return "No wagons"
	var c := wagons[0]
	if args.is_empty():
		for q in wagons:
			if q.distance_to(world.player_position) < c.distance_to(world.player_position):
				c = q
	else:
		c = wagons[clampi(args[0].to_int() - 1, 0, wagons.size() - 1)]
	return _cmd_tp(PackedStringArray([str(c.x), str(c.z + 4.0)])) + " (wagon at %d, %d, %s; %d wagons)" % [c.x, c.z, world.map.biome_id_at(c), wagons.size()]


func _cmd_camps(args: PackedStringArray) -> String:
	var n := args[0].to_int() if not args.is_empty() else 8
	var p := world.player_position
	var list := world.wild_camps.duplicate()
	list.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return (a["pos"] as Vector3).distance_to(p) < (b["pos"] as Vector3).distance_to(p))
	var lines := PackedStringArray(["%d wild camps" % list.size()])
	for c: Dictionary in list.slice(0, n):
		var cp: Vector3 = c["pos"]
		lines.append("  %s T%d x%d at (%d, %d) %s, %dm" % [c["monster"], c["tier"], c["count"], cp.x, cp.z,
			WorldMap.sector_name(world.map.sector_at(cp)), cp.distance_to(p)])
	return "\n".join(lines)


func _cmd_fx(args: PackedStringArray) -> String:
	if not args.is_empty():
		if args[0] != "high" and args[0] != "low":
			return "Usage: fx [high|low]"
		Settings.data.fx_quality = args[0]
		Settings.save()
	return "FX quality: %s" % Settings.data.fx_quality


func _cmd_mastery(args: PackedStringArray) -> String:
	var m := world.active_character().mastery
	if args.size() >= 2 and args[1].is_valid_int():
		var types: Array[StringName] = []
		if args[0] == "all":
			types.assign(Mastery.types(world.data))
		else:
			types.append(StringName(args[0]))
		for t in types:
			m.set_level(t, args[1].to_int())
		_on_equipment_changed()
	var parts := PackedStringArray()
	for t in Mastery.types(world.data):
		parts.append("%s %d (%.0f xp)" % [t, m.level(t), m.xp.get(t, 0.0)])
	return ", ".join(parts)


func _cmd_durability(args: PackedStringArray) -> String:
	if args.is_empty() or not args[0].is_valid_float():
		return "Usage: durability <0-100>"
	world.active_character().equipment.set_all_durability(args[0].to_float())
	return "Durability %s%%" % args[0]


func _cmd_sack(_args: PackedStringArray) -> String:
	var s := world.drop_sack(player.global_position + Vector3(2, 0, 0), world.player_inventory, world.active_id)
	return "Sack dropped" if not s.is_empty() else "Bag is empty"


func _cmd_fighters(_args: PackedStringArray) -> String:
	var lines := PackedStringArray()
	for id: StringName in world.fighters.units:
		var u: Combatant = world.fighters.units[id]
		var a: Agent = world.population.by_id.get(id)
		lines.append("%s %s [%s] hp %d/%d %s%s" % [id, u.display_name, u.team, u.hp, u.max_hp,
			world.population.describe_task(a) if a else "", (" → " + String(world.fighters.engaged[id])) if world.fighters.engaged.has(id) else ""])
	return "\n".join(lines) if not lines.is_empty() else "No fighters"


func _cmd_bandit(_args: PackedStringArray) -> String:
	for a in world.population.agents:
		if world.population.is_bandit(a) and a.task != &"dead":
			var p := player.global_position + Vector3(7, 0, 0)
			world.population.leave_party(a.id, GameClock.sim_time)
			a.online = true
			a.in_world = true
			a.route = PackedVector3Array()
			a.position = Vector3(p.x, 0, p.z)
			a.task = &"wait"
			a.busy_until = GameClock.sim_time + 120.0
			return "%s (%s) stands next to you; PK %s, zone %s" % [a.display_name, a.id, world.pk_mode, world.zones.zone_at(p)]
	return "No outlaw found"
