class_name MapImage
extends RefCounted
## Top-down picture of the whole world (biomes, hills, water, mountains, roads,
## zone borders) for the minimap and the world map. Pure; run it on a worker thread.

## Metres per pixel.
const SCALE := 2.0
const WATER := Color("3f6f9e")
const ROCK := Color("77716a")
const SNOW := Color("e8edf1")
const ROAD := Color("a88a5c")


static func render(map: WorldMap, zones: ZoneMap) -> Image:
	var w := int(map.bounds.size.x / SCALE)
	var h := int(map.bounds.size.y / SCALE)
	var img := Image.create(w, h, false, Image.FORMAT_RGB8)
	var zone_row := []
	zone_row.resize(w)
	var prev_row := []
	prev_row.resize(w)
	for j in h:
		for i in w:
			var x := map.bounds.position.x + (i + 0.5) * SCALE
			var z := map.bounds.position.y + (j + 0.5) * SCALE
			var s := map.sample(x, z)
			var b := map.biome_at(Vector3(x, 0, z))
			var c := Color.from_string(str(b.get("ground", "6a8a4a")), Color.DARK_OLIVE_GREEN)
			c = c.lightened(0.12).darkened(0.18 - clampf(s.x / 5.0, 0.0, 1.0) * 0.25)
			if s.y >= 0.5:
				c = SNOW if str(b.get("id", "")) == "snow" and s.x > 6.0 else ROCK.lightened(clampf((s.x - 4.0) / 12.0, 0.0, 0.3))
			elif s.z >= 0.5:
				c = WATER
			elif map.road_distance(Vector2(x, z)) < 2.2:
				c = ROAD
			var zone := zones.zone_at(Vector3(x, 0, z)) if zones else &""
			zone_row[i] = zone
			if zones:
				if zone == ZoneMap.BLACK:
					c = c.darkened(0.35)
				var border: bool = (i > 0 and zone_row[i - 1] != zone) or (j > 0 and prev_row[i] != zone)
				if border:
					c = c.lerp(zones.color(zone), 0.75)
			img.set_pixel(i, j, c)
		var tmp := prev_row
		prev_row = zone_row
		zone_row = tmp
	return img


## Pixel of a world point on the map image.
static func to_pixel(map: WorldMap, pos: Vector3) -> Vector2:
	return Vector2((pos.x - map.bounds.position.x) / SCALE, (pos.z - map.bounds.position.y) / SCALE)
