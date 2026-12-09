class_name PriceChart
extends Control
## Simple price chart: average price line with low/high band and volume bars.
## Fed with PriceHistory buckets; x axis = time window ending at `now`.

var _buckets: Array[Dictionary] = []
var _bucket_seconds: float = 600.0
var _count: int = 48
var _now: float = 0.0
var _font: Font


func _init() -> void:
	custom_minimum_size = Vector2(280, 150)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func show_history(h: PriceHistory, now: float) -> void:
	_buckets = h.recent(now) if h else []
	_bucket_seconds = h.bucket_seconds if h else 600.0
	_count = h.max_buckets if h else 48
	_now = now
	queue_redraw()


func _draw() -> void:
	_font = get_theme_default_font()
	var r := Rect2(Vector2.ZERO, size)
	draw_rect(r, Color(0, 0, 0, 0.35))
	if _buckets.is_empty():
		_text(r.get_center() - Vector2(60, -6), tr("MARKET_NO_TRADES"), Color(1, 1, 1, 0.6))
		return
	var lo := INF
	var hi := -INF
	var max_vol := 1
	for b in _buckets:
		lo = minf(lo, b["low"])
		hi = maxf(hi, b["high"])
		max_vol = maxi(max_vol, b["volume"])
	if hi - lo < 2.0:
		hi += 1.0
		lo = maxf(0.0, lo - 1.0)
	var label_w := 44.0
	var plot := Rect2(label_w, 8, size.x - label_w - 8, size.y - 16)
	var start := (floorf(_now / _bucket_seconds) - _count + 1) * _bucket_seconds
	var slot := plot.size.x / _count
	var to_y := func(p: float) -> float: return plot.end.y - (p - lo) / (hi - lo) * plot.size.y * 0.8 - plot.size.y * 0.1
	var points := PackedVector2Array()
	for b in _buckets:
		var x := plot.position.x + (float(b["t"]) - start) / _bucket_seconds * slot + slot / 2
		var vh := float(b["volume"]) / max_vol * plot.size.y * 0.25
		draw_rect(Rect2(x - slot * 0.35, plot.end.y - vh, slot * 0.7, vh), Color(0.5, 0.6, 0.8, 0.35))
		draw_line(Vector2(x, to_y.call(float(b["low"]))), Vector2(x, to_y.call(float(b["high"]))), Color(1, 0.9, 0.6, 0.45), 2.0)
		points.append(Vector2(x, to_y.call(float(b["avg"]))))
	if points.size() > 1:
		draw_polyline(points, Color("ffe9a8"), 2.5, true)
	for p in points:
		draw_circle(p, 3.0, Color("ffe9a8"))
	_text(Vector2(4, to_y.call(hi) + 6), str(roundi(hi)), Color(1, 1, 1, 0.8))
	_text(Vector2(4, to_y.call(lo) + 6), str(roundi(lo)), Color(1, 1, 1, 0.8))


func _text(pos: Vector2, s: String, c: Color) -> void:
	draw_string(_font, pos, s, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, c)
