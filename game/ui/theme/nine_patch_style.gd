@tool
class_name NinePatchStyle
extends StyleBox
## Nine-patch StyleBox drawn at a scale. A high-resolution painted frame keeps crisp
## corners at a small on-screen size (StyleBoxTexture draws its margins 1:1), so the
## same texture stays sharp on high-DPI phones. Optionally fills the inside with a flat
## colour under the frame (e.g. a category tint inside a stone item slot).

@export var texture: Texture2D
## Nine-patch margins in texture pixels: left, top, right, bottom.
@export var margins := Vector4(32, 32, 32, 32)
## On-screen size of one texture pixel.
@export var draw_scale := 0.4
@export var modulate := Color.WHITE
@export var draw_center := true
## Flat colour drawn under the frame (alpha 0 = none), inset by `fill_inset` px.
@export var fill_color := Color(0, 0, 0, 0)
@export var fill_inset := 0.0
## Soft light band over the upper part of the fill (alpha, 0 = none).
@export var fill_highlight := 0.0
## Width (texture px) of a centre column kept at its size, e.g. a gold diamond on top
## of a banner: the parts left and right of it stretch evenly instead (0 = off).
@export var center_width := 0.0
## Draw the frame this many times stacked (equal bands), e.g. one action bar per row.
@export var rows := 1
## Scale each band so the texture's full height fits it (`draw_scale` ignored): end
## ornaments keep their shape instead of being stretched vertically.
@export var fit_height := false
## Px by which stacked bands overlap (the next band is drawn over the previous one).
@export var row_overlap := 0.0
## Draw every second band upside down (a stacked pair framed like one block).
@export var flip_alternate := false


func _draw(to_canvas_item: RID, rect: Rect2) -> void:
	if fill_color.a > 0.0:
		var f := rect.grow(-fill_inset)
		if f.size.x > 0.0 and f.size.y > 0.0:
			RenderingServer.canvas_item_add_rect(to_canvas_item, f, fill_color)
			if fill_highlight > 0.0:
				RenderingServer.canvas_item_add_rect(to_canvas_item, Rect2(f.position, Vector2(f.size.x, f.size.y * 0.4)), Color(1, 1, 1, fill_highlight))
	if texture == null:
		return
	var n := maxi(rows, 1)
	var band := Vector2(rect.size.x, (rect.size.y + (n - 1) * row_overlap) / n)
	for i in n:
		var r := Rect2(rect.position + Vector2(0, (band.y - row_overlap) * i), band)
		if flip_alternate and i % 2 == 1:
			# Mirror vertically around the band's centre line.
			var cy := r.position.y + r.size.y / 2.0
			RenderingServer.canvas_item_add_set_transform(to_canvas_item, Transform2D(Vector2(1, 0), Vector2(0, -1), Vector2(0, 2.0 * cy)))
			_draw_patch(to_canvas_item, r)
			RenderingServer.canvas_item_add_set_transform(to_canvas_item, Transform2D.IDENTITY)
		else:
			_draw_patch(to_canvas_item, r)


func _draw_patch(to_canvas_item: RID, rect: Rect2) -> void:
	var ts := texture.get_size()
	var k := draw_scale if not fit_height else rect.size.y / ts.y
	var l := margins.x * k
	var t := margins.y * k
	var r := margins.z * k
	var b := margins.w * k
	# A rect smaller than both corners squeezes them instead of overlapping.
	var fx := minf(1.0, rect.size.x / maxf(l + r, 0.001))
	var fy := minf(1.0, rect.size.y / maxf(t + b, 0.001))
	l *= fx
	r *= fx
	t *= fy
	b *= fy
	var sx: Array[float] = [0.0, margins.x, ts.x - margins.z, ts.x]
	var dx: Array[float] = [rect.position.x, rect.position.x + l, rect.end.x - r, rect.end.x]
	var cw := center_width * k * fx
	if center_width > 0.0 and dx[2] - dx[1] > cw:
		var smid := ts.x / 2.0
		var dmid := rect.position.x + rect.size.x / 2.0
		sx = [0.0, margins.x, smid - center_width / 2.0, smid + center_width / 2.0, ts.x - margins.z, ts.x]
		dx = [dx[0], dx[1], dmid - cw / 2.0, dmid + cw / 2.0, dx[2], dx[3]]
	var sy: Array[float] = [0.0, margins.y, ts.y - margins.w, ts.y]
	var dy: Array[float] = [rect.position.y, rect.position.y + t, rect.end.y - b, rect.end.y]
	var rid := texture.get_rid()
	for iy in 3:
		for ix in sx.size() - 1:
			if ix > 0 and ix < sx.size() - 2 and iy == 1 and not draw_center:
				continue
			var dst := Rect2(dx[ix], dy[iy], dx[ix + 1] - dx[ix], dy[iy + 1] - dy[iy])
			if dst.size.x <= 0.0 or dst.size.y <= 0.0:
				continue
			var src := Rect2(sx[ix], sy[iy], sx[ix + 1] - sx[ix], sy[iy + 1] - sy[iy])
			RenderingServer.canvas_item_add_texture_rect_region(to_canvas_item, dst, rid, src, modulate)
