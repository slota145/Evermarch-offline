class_name OrderBook
extends RefCounted
## Price-time priority order book for one market (all items). Pure matching:
## it knows nothing about silver, bags or fees (that is CityMarket's job).
## A trade happens at the price of the resting (older) order.
##
## A fill is a Dictionary: {item, price, amount, buy: MarketOrder, sell: MarketOrder}.

var next_id: int = 1
## item -> Array of MarketOrder, best first (buys: highest price, sells: lowest), then oldest.
var _buys: Dictionary[StringName, Array] = {}
var _sells: Dictionary[StringName, Array] = {}
var _by_id: Dictionary[int, MarketOrder] = {}
## Earliest expiry in the book (lower bound), so expire() can skip the scan.
var _min_expiry: float = INF


## Matches `order` against the other side (mutating both), then rests what is
## left in the book unless `rest` is false. Returns the fills.
func submit(order: MarketOrder, rest: bool = true) -> Array[Dictionary]:
	if order.id == 0:
		order.id = next_id
		next_id += 1
	var fills := match_order(order)
	if rest and order.amount > 0:
		insert(order)
	return fills


func match_order(order: MarketOrder) -> Array[Dictionary]:
	var fills: Array[Dictionary] = []
	var other: Array = _side(order.item, not order.is_buy())
	while order.amount > 0 and not other.is_empty():
		var resting: MarketOrder = other[0]
		if not order.crosses(resting):
			break
		var n := mini(order.amount, resting.amount)
		order.amount -= n
		resting.amount -= n
		fills.append({
			"item": order.item, "price": resting.price, "amount": n,
			"buy": order if order.is_buy() else resting,
			"sell": resting if order.is_buy() else order,
		})
		if resting.amount <= 0:
			other.pop_front()
			_by_id.erase(resting.id)
	return fills


func insert(order: MarketOrder) -> void:
	if order.id == 0:
		order.id = next_id
		next_id += 1
	next_id = maxi(next_id, order.id + 1)
	var list: Array = _side(order.item, order.is_buy())
	var i := 0
	while i < list.size() and _ranks_before(list[i], order):
		i += 1
	list.insert(i, order)
	_by_id[order.id] = order
	_min_expiry = minf(_min_expiry, order.expires)


func get_order(id: int) -> MarketOrder:
	return _by_id.get(id)


## Removes an order from the book; returns it (null if unknown).
func cancel(id: int) -> MarketOrder:
	var o: MarketOrder = _by_id.get(id)
	if o == null:
		return null
	_side(o.item, o.is_buy()).erase(o)
	_by_id.erase(id)
	return o


## Removes and returns all orders that expired at `now`.
func expire(now: float) -> Array[MarketOrder]:
	var out: Array[MarketOrder] = []
	if now < _min_expiry:
		return out
	_min_expiry = INF
	for o: MarketOrder in _by_id.values():
		if o.expires <= now:
			out.append(o)
		else:
			_min_expiry = minf(_min_expiry, o.expires)
	for o in out:
		cancel(o.id)
	return out


## Highest buy price for an item (0 = none).
func best_buy(item: StringName) -> int:
	var l: Array = _buys.get(item, [])
	return (l[0] as MarketOrder).price if not l.is_empty() else 0


## Lowest sell price for an item (0 = none).
func best_sell(item: StringName) -> int:
	var l: Array = _sells.get(item, [])
	return (l[0] as MarketOrder).price if not l.is_empty() else 0


## Orders of one side, best first (do not modify the array).
func orders(item: StringName, buy_side: bool) -> Array:
	return (_buys if buy_side else _sells).get(item, [])


func all_orders() -> Array[MarketOrder]:
	var out: Array[MarketOrder] = []
	out.assign(_by_id.values())
	return out


func orders_of(owner: StringName) -> Array[MarketOrder]:
	var out: Array[MarketOrder] = []
	for o: MarketOrder in _by_id.values():
		if o.owner == owner:
			out.append(o)
	out.sort_custom(func(a: MarketOrder, b: MarketOrder) -> bool: return a.id < b.id)
	return out


func count(item: StringName, buy_side: bool, owner: StringName) -> int:
	var n := 0
	for o: MarketOrder in orders(item, buy_side):
		if o.owner == owner:
			n += 1
	return n


func size() -> int:
	return _by_id.size()


## What taking from the book right now would give, without changing it.
## `buying` = take from sells. Optional `limit` price (0 = no limit).
## Returns {amount, total, worst_price}.
func quote(item: StringName, buying: bool, amount: int, limit: int = 0) -> Dictionary:
	var got := 0
	var total := 0
	var worst := 0
	for o: MarketOrder in orders(item, not buying):
		if got >= amount:
			break
		if limit > 0 and (o.price > limit if buying else o.price < limit):
			break
		var n := mini(amount - got, o.amount)
		got += n
		total += n * o.price
		worst = o.price
	return {"amount": got, "total": total, "worst_price": worst}


func clear() -> void:
	_buys.clear()
	_sells.clear()
	_by_id.clear()
	_min_expiry = INF


func to_list() -> Array:
	var out := []
	for o: MarketOrder in _by_id.values():
		out.append(o.to_dict())
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["id"] < b["id"])
	return out


func load_list(list: Array, saved_next_id: int) -> void:
	clear()
	for d: Dictionary in list:
		var o := MarketOrder.from_dict(d)
		if o.amount > 0 and o.id > 0:
			insert(o) # ids ascending = original time priority
	next_id = maxi(next_id, saved_next_id)


func _side(item: StringName, buy_side: bool) -> Array:
	var d := _buys if buy_side else _sells
	if not d.has(item):
		d[item] = []
	return d[item]


## True if `a` has priority over `b` (same side).
static func _ranks_before(a: MarketOrder, b: MarketOrder) -> bool:
	if a.price != b.price:
		return a.price > b.price if a.is_buy() else a.price < b.price
	return a.id < b.id
