class_name PhysicsLayers
extends RefCounted
## Collision layer bits used across the world.

const WORLD := 1 # everything solid
const RESOURCE_NODE := 2 # pickable resource nodes
const STATION := 4 # pickable crafting stations
const AGENT := 8 # simulated players (tap to see who it is; not solid)
const MONSTER := 16 # monsters (tap to target; not solid)
const PICKABLE := RESOURCE_NODE | STATION | AGENT | MONSTER
