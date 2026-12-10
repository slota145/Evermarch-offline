class_name MapImage
extends RefCounted
## Top-down picture of the whole world (biomes, plateaus and cliffs, water, rock,
## roads, zone borders) for the minimap and the world map. Pure; run it on a
## worker thread.

## Picture size (pixels on the longer side).
const SIZE := 320
const WATER := Color("3f6f9e")
const ROCK := Color("77716a")
const SNOW := Color("e8edf1")
const ROAD := Color("a88a5c")


## Metres per pixel.
static func scale(map: WorldMap) -> float:
	return maxf(map.bounds.size.x, map.bounds.size.y) / SIZE


static func render(map: WorldMap, zones: ZoneMap) -> Image:
	var sc := scale(map)
	var w := int(map.bounds.size.x / sc)
	var h := int(map.bounds.size.y / sc)
	var heights := PackedFloat32Array()
	heights.resize(w)
	var img := Image.create(w, h, false, Image.FORMAT_RGB8)
	var zone_row := []
	zone_row.resize(w)
	var prev_row := []
	prev_row.resize(w)
	for j in h:
		for i in w:
			var x := map.bounds.position.x + (i + 0.5) * sc
			var z := map.bounds.position.y + (j + 0.5) * sc
			var s := map.sample(x, z)
			var b := map.biome_at(Vector3(x, 0, z))
			var c := Color.from_string(str(b.get("map_color", b.get("ground", "6a8a4a"))), Color.DARK_OLIVE_GREEN)
			c = c.lightened(0.06 + clampf(s.x / 14.0, 0.0, 1.0) * 0.22)
			# Light from the north-west: steps up are bright, cliffs down dark.
			var dh := s.x - (heights[i - 1] if i > 0 else s.x) + s.x - (heights[i] if j > 0 else s.x)
			heights[i] = s.x
			c = c.lightened(clampf(dh * 0.08, 0.0, 0.3)).darkened(clampf(-dh * 0.1, 0.0, 0.45))
			if s.y >= 0.5 and s.x > 4.5:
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
	var sc := scale(map)
	return Vector2((pos.x - map.bounds.position.x) / sc, (pos.z - map.bounds.position.y) / sc)
