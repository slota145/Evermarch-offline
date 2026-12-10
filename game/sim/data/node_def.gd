class_name NodeDef
extends RefCounted
## Gatherable resource node type (data/resource_nodes.json).

var id: StringName
var shape: StringName # tree | rock | ore (visual only)
var item: StringName # item granted per successful gather
var tool_type: StringName
var tier: int = 1
var charges: int = 3 # gathers before depletion
var yield_count: int = 1
var gather_time: float = 2.0 # seconds per gather with a same-tier tool
var respawn_time: float = 120.0 # sim seconds
var color: Color = Color.GRAY
var glow: float = 0.0 # self-illumination strength of the vein (0 = none; visual only)
var glow_pulse: float = 0.0 # 0..1: how much the glow breathes around `glow` (visual only)


static func from_dict(d: Dictionary) -> NodeDef:
	var n := NodeDef.new()
	n.id = StringName(d["id"])
	n.shape = StringName(d.get("shape", "rock"))
	n.item = StringName(d["item"])
	n.tool_type = StringName(d.get("tool_type", ""))
	n.tier = int(d.get("tier", 1))
	n.charges = maxi(1, int(d.get("charges", 3)))
	n.yield_count = maxi(1, int(d.get("yield", 1)))
	n.gather_time = float(d.get("gather_time", 2.0))
	n.respawn_time = float(d.get("respawn_time", 120.0))
	n.color = Color(str(d.get("color", "888888")))
	n.glow = clampf(float(d.get("glow", 0.0)), 0.0, 4.0)
	n.glow_pulse = clampf(float(d.get("glow_pulse", 0.0)), 0.0, 1.0)
	return n
