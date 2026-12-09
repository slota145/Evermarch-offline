class_name StatusMarker
extends Node3D
## Markers of a unit's active states (SkillFx moves it to the unit every frame):
## stun = stars circling the head, slow = blue ring at the feet, bleeding / burning
## = drops or embers, healing over time = green sparkles, shield = bubble,
## buff = golden ring.

const STUN := Color("ffe060")
const SLOW := Color("70b8ff")
const BLEED := Color("e03030")
const BURN := Color("ff7a20")
const HOT := Color("7dff8a")
const SHIELD := Color("a0d8ff")
const BUFF := Color("ffd060")

var _parts: Dictionary[String, Node3D] = {}
var _spin: float = 0.0


## Active states of `u` at time `t`: {stun, slow, bleed, burn, hot, shield, buff} (only true keys).
static func state_of(u: Combatant, t: float) -> Dictionary:
	var st := {}
	for e in u.effects:
		match str(e["type"]):
			"stun":
				if e["until"] > t:
					st["stun"] = true
			"slow":
				if e["until"] > t:
					st["slow"] = true
			"dot":
				st["burn" if e.get("kind", "phys") == "magic" else "bleed"] = true
			"hot":
				st["hot"] = true
			"buff":
				if e["until"] > t:
					st["buff"] = true
	if u.shield > 0.0:
		st["shield"] = true
	return st


func show_state(st: Dictionary, particles: bool) -> void:
	for key in ["stun", "slow", "bleed", "burn", "hot", "shield", "buff"]:
		var on := bool(st.get(key, false))
		if on and not _parts.has(key):
			_parts[key] = _make(key, particles)
			add_child(_parts[key])
		elif not on and _parts.has(key):
			_parts[key].queue_free()
			_parts.erase(key)


func _process(delta: float) -> void:
	_spin += delta
	if _parts.has("stun"):
		_parts["stun"].rotation.y = _spin * 4.0
	if _parts.has("slow"):
		_parts["slow"].rotation.y = -_spin * 1.5
	if _parts.has("shield"):
		var s := 1.0 + sin(_spin * 4.0) * 0.04
		_parts["shield"].scale = Vector3(s, s, s)


func _make(key: String, particles: bool) -> Node3D:
	var root := Node3D.new()
	match key:
		"stun":
			root.position.y = 2.2
			for i in 3:
				var star := SkillFx._sphere(0.1, STUN, 1.0)
				var a := TAU * i / 3.0
				star.position = Vector3(cos(a), 0, sin(a)) * 0.45
				root.add_child(star)
		"slow":
			var ring := MeshInstance3D.new()
			ring.mesh = SkillFx._arc_mesh(0.55, 0.75, 300.0)
			ring.material_override = SkillFx._mat(SLOW, 0.7)
			ring.position.y = 0.07
			root.add_child(ring)
		"shield":
			var bubble := SkillFx._sphere(0.9, SHIELD, 0.22)
			bubble.position.y = 1.0
			root.add_child(bubble)
		"buff":
			var ring := MeshInstance3D.new()
			ring.mesh = SkillFx._arc_mesh(0.8, 0.9, 360.0)
			ring.material_override = SkillFx._mat(BUFF, 0.6)
			ring.position.y = 0.1
			root.add_child(ring)
		_: # bleed, burn, hot: small emitters (a glowing dot on low quality)
			var color: Color = {"bleed": BLEED, "burn": BURN, "hot": HOT}[key]
			if particles:
				var p := SkillFx._particles(color, 8, 0.7, Vector3(0, 1, 0) if key != "bleed" else Vector3(0, -1, 0),
					1.0, 0.08, false)
				p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
				p.emission_sphere_radius = 0.4
				p.local_coords = true
				p.position.y = 1.1
				root.add_child(p)
				p.emitting = true
			else:
				var dot := SkillFx._sphere(0.12, color, 0.9)
				dot.position = Vector3(0.45, 1.8, 0)
				root.add_child(dot)
	return root
