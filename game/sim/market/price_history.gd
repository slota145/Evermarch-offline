class_name PriceHistory
extends RefCounted
## Trades of one item aggregated into fixed time buckets (for price charts).
## Bucket: {t: start time, avg, low, high, volume}.

var bucket_seconds: float = 600.0
var max_buckets: int = 48
var buckets: Array[Dictionary] = []
var last_price: int = 0


func _init(seconds: float = 600.0, count: int = 48) -> void:
	bucket_seconds = maxf(1.0, seconds)
	max_buckets = maxi(2, count)


func record(price: int, amount: int, now: float) -> void:
	if amount <= 0:
		return
	last_price = price
	var start := floorf(now / bucket_seconds) * bucket_seconds
	if not buckets.is_empty() and start <= float(buckets[-1]["t"]) + 0.001: # same (or slightly late) bucket
		var b := buckets[-1]
		var vol := int(b["volume"]) + amount
		b["avg"] = (float(b["avg"]) * int(b["volume"]) + price * amount) / vol
		b["volume"] = vol
		b["low"] = mini(int(b["low"]), price)
		b["high"] = maxi(int(b["high"]), price)
		return
	buckets.append({"t": start, "avg": float(price), "low": price, "high": price, "volume": amount})
	while buckets.size() > max_buckets:
		buckets.pop_front()


## Buckets inside the window that ends at `now` (oldest first).
func recent(now: float) -> Array[Dictionary]:
	var from := now - bucket_seconds * max_buckets
	var out: Array[Dictionary] = []
	for b in buckets:
		if float(b["t"]) > from:
			out.append(b)
	return out


## Volume-weighted average over the last `seconds` (0 if no trades).
func average(now: float, seconds: float) -> float:
	var vol := 0
	var sum := 0.0
	for b in buckets:
		if float(b["t"]) + bucket_seconds > now - seconds:
			vol += int(b["volume"])
			sum += float(b["avg"]) * int(b["volume"])
	return sum / vol if vol > 0 else 0.0


func to_dict() -> Dictionary:
	return {"last": last_price, "buckets": buckets.duplicate(true)}


func load_dict(d: Dictionary) -> void:
	last_price = int(d.get("last", 0))
	buckets.clear()
	for b: Dictionary in d.get("buckets", []):
		buckets.append({"t": float(b["t"]), "avg": float(b["avg"]), "low": int(b["low"]),
			"high": int(b["high"]), "volume": int(b["volume"])})
