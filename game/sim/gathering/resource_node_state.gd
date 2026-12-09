class_name ResourceNodeState
extends RefCounted
## Runtime state of one placed resource node in the world.

signal changed

var uid: String # stable id within the world (e.g. "n42")
var def: NodeDef
var position: Vector3
var charges: int
var respawn_at: float = -1.0 # sim time when it refills; -1 = not depleted
## Chance of one extra unit per gather (zone bonus, e.g. the Dark Forest).
var bonus: float = 0.0


func _init(node_uid: String, node_def: NodeDef, pos: Vector3) -> void:
	uid = node_uid
	def = node_def
	position = pos
	charges = node_def.charges


## Units one gather yields: the base yield, maybe one more (zone bonus).
func roll_yield(roll: float) -> int:
	return def.yield_count + (1 if roll < bonus else 0)


func is_depleted() -> bool:
	return charges <= 0


## Consumes one charge; returns false if already depleted.
func harvest(now: float) -> bool:
	if is_depleted():
		return false
	charges -= 1
	if charges <= 0:
		respawn_at = now + def.respawn_time
	changed.emit()
	return true


## Call regularly with sim time; refills when due. Returns true if it respawned.
func update(now: float) -> bool:
	if is_depleted() and respawn_at >= 0.0 and now >= respawn_at:
		refill()
		return true
	return false


func refill() -> void:
	charges = def.charges
	respawn_at = -1.0
	changed.emit()


func to_dict() -> Dictionary:
	return {"charges": charges, "respawn_at": respawn_at}


func load_dict(d: Dictionary) -> void:
	charges = clampi(int(d.get("charges", def.charges)), 0, def.charges)
	respawn_at = float(d.get("respawn_at", -1.0))
	changed.emit()
