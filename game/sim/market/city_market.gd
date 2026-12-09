class_name CityMarket
extends RefCounted
## One city's market: order book + fees + escrow + price history + the player's
## pickup storage ("claims"). Fake traders (FakeTraders) provide liquidity
## until simulated players arrive in M5.
##
## Money flow for the player:
## - sell order: items leave the bag when placed; silver (minus sales tax) goes
##   straight to the wallet on each fill;
## - buy order: silver (price × amount) is held when placed; bought items go to
##   the bag if the player is buying instantly, otherwise to claims;
## - setup fee (non-refundable) is paid for the part of an order that rests in the book;
## - cancelled/expired sells return items (to the bag or claims), buys return held silver.

signal player_traded(item: StringName, amount: int, silver: int, sold: bool)
signal player_order_expired(order: MarketOrder)
signal changed

var city: CityDef
var data: GameData
var book := OrderBook.new()
var history: Dictionary[StringName, PriceHistory] = {}
var claims: Dictionary[StringName, int] = {}
var traders: FakeTraders
var player_wallet: Wallet
var now: float = 0.0

var setup_fee: float = 0.015
var sales_tax: float = 0.04
var player_order_life: float = 86400.0
var _bucket_seconds: float = 600.0
var _bucket_count: int = 48


func _init(city_def: CityDef, game_data: GameData, wallet: Wallet, world_seed: int = 1) -> void:
	city = city_def
	data = game_data
	player_wallet = wallet
	var r := game_data.market_rules()
	setup_fee = float(r.get("setup_fee", setup_fee))
	sales_tax = float(r.get("sales_tax", sales_tax))
	player_order_life = float(r.get("player_order_hours", 24.0)) * 3600.0
	_bucket_seconds = float(r.get("history_bucket_seconds", _bucket_seconds))
	_bucket_count = int(r.get("history_buckets", _bucket_count))
	traders = FakeTraders.new(city_def, game_data, hash([world_seed, String(city_def.id)]))


# --- Time -------------------------------------------------------------------

## Advances the market to time `t` (fake trader steps, expiries).
## Emits `changed` only when something happened.
func update(t: float) -> void:
	var steps := traders.update(self, t)
	var expired := expire_until(t)
	now = t
	if steps > 0 or expired > 0:
		changed.emit()


## Removes expired orders (player's go back to claims / wallet). Returns how many.
func expire_until(t: float) -> int:
	var expired := book.expire(t)
	for o in expired:
		if o.is_player():
			_give_back(o, null)
			player_order_expired.emit(o)
	return expired.size()


# --- Player -----------------------------------------------------------------

## Fee for resting an order of this total value.
func fee_for(value: int) -> int:
	return ceili(value * setup_fee) if value > 0 else 0


func tax_for(value: int) -> int:
	return roundi(value * sales_tax)


## Sell from the bag. `instant` = only take existing buy orders priced >= `price`
## (nothing rests). Result: {error, filled, silver, listed, fee}.
func player_sell(inv: Inventory, item: StringName, amount: int, price: int, instant: bool) -> Dictionary:
	if amount <= 0 or inv.count_of(item) < amount:
		return _err("MARKET_ERR_NOT_ENOUGH_ITEMS")
	price = maxi(1, price)
	if not instant and not player_wallet.can_pay(fee_for(price * amount)):
		return _err("MARKET_ERR_NO_SILVER_FEE")
	inv.remove(item, amount)
	var order := MarketOrder.create(MarketOrder.OrderSide.SELL, item, price, amount, MarketOrder.PLAYER, now, player_order_life)
	var fills := book.submit(order, not instant)
	var res := _settle(fills, order, inv, now)
	var fee := 0
	if order.amount > 0:
		if instant:
			_deliver(item, order.amount, inv)
		else:
			fee = fee_for(price * order.amount)
			player_wallet.pay(fee)
	changed.emit()
	return {"error": "", "filled": res["sold"], "silver": res["earned"], "listed": order.amount if not instant else 0, "fee": fee}


## Buy with silver. `instant` = only take existing sell orders priced <= `price`.
## Result: {error, filled, silver (spent), listed, fee}.
func player_buy(inv: Inventory, item: StringName, amount: int, price: int, instant: bool) -> Dictionary:
	if amount <= 0 or not data.items.has(item):
		return _err("MARKET_ERR_AMOUNT")
	price = maxi(1, price)
	var cost := price * amount
	if not player_wallet.can_pay(cost + (0 if instant else fee_for(cost))):
		return _err("MARKET_ERR_NO_SILVER")
	player_wallet.pay(cost) # held until filled / cancelled
	var order := MarketOrder.create(MarketOrder.OrderSide.BUY, item, price, amount, MarketOrder.PLAYER, now, player_order_life)
	var fills := book.submit(order, not instant)
	var res := _settle(fills, order, inv, now)
	var fee := 0
	if order.amount > 0:
		if instant:
			player_wallet.add(order.amount * price)
		else:
			fee = fee_for(price * order.amount)
			player_wallet.pay(fee)
	changed.emit()
	return {"error": "", "filled": res["bought"], "silver": res["spent"], "listed": order.amount if not instant else 0, "fee": fee}


## Cancels one of the player's orders. Items return to `inv` (or claims if it is full / null).
func cancel_player_order(id: int, inv: Inventory) -> bool:
	var o := book.get_order(id)
	if o == null or not o.is_player():
		return false
	book.cancel(id)
	_give_back(o, inv)
	changed.emit()
	return true


func player_orders() -> Array[MarketOrder]:
	return book.orders_of(MarketOrder.PLAYER)


## Moves claimed items into the bag; returns how many units moved.
func take_claims(inv: Inventory) -> int:
	var moved := 0
	for id: StringName in claims.keys():
		var left := inv.add(id, claims[id])
		moved += claims[id] - left
		if left > 0:
			claims[id] = left
		else:
			claims.erase(id)
	if moved > 0:
		changed.emit()
	return moved


func claims_count() -> int:
	var n := 0
	for c: int in claims.values():
		n += c
	return n


# --- Fake traders / agents ---------------------------------------------------

## Places a resting order for a non-player trader. Returns the fills.
func npc_order(buy: bool, item: StringName, price: int, amount: int, life: float, t: float, owner: StringName = MarketOrder.NPC) -> Array[Dictionary]:
	var order := MarketOrder.create(MarketOrder.OrderSide.BUY if buy else MarketOrder.OrderSide.SELL, item, price, amount, owner, t, life)
	var fills := book.submit(order, true)
	_settle(fills, order, null, t)
	return fills


## Takes existing orders up to `limit` price, nothing rests. Returns the fills.
func npc_take(buy: bool, item: StringName, amount: int, limit: int, t: float, owner: StringName = MarketOrder.NPC) -> Array[Dictionary]:
	var order := MarketOrder.create(MarketOrder.OrderSide.BUY if buy else MarketOrder.OrderSide.SELL, item, limit, amount, owner, t, 0.0)
	var fills := book.submit(order, false)
	_settle(fills, order, null, t)
	return fills


# --- Info --------------------------------------------------------------------

func history_of(item: StringName) -> PriceHistory:
	if not history.has(item):
		history[item] = PriceHistory.new(_bucket_seconds, _bucket_count)
	return history[item]


## Price summary of an item: {best_buy, best_sell, last, avg} (0 = unknown).
func stats(item: StringName) -> Dictionary:
	var h: PriceHistory = history.get(item)
	return {
		"best_buy": book.best_buy(item),
		"best_sell": book.best_sell(item),
		"last": h.last_price if h else 0,
		"avg": h.average(now, 86400.0) if h else 0.0,
	}


# --- Save --------------------------------------------------------------------

func to_dict() -> Dictionary:
	var hist := {}
	for id: StringName in history:
		hist[String(id)] = history[id].to_dict()
	var cl := {}
	for id: StringName in claims:
		cl[String(id)] = claims[id]
	return {"orders": book.to_list(), "next_id": book.next_id, "history": hist, "claims": cl,
		"traders": traders.to_dict(), "now": now}


func load_dict(d: Dictionary) -> void:
	book.load_list(d.get("orders", []), int(d.get("next_id", 1)))
	history.clear()
	var hist: Dictionary = d.get("history", {})
	for id: String in hist:
		history_of(StringName(id)).load_dict(hist[id])
	claims.clear()
	var cl: Dictionary = d.get("claims", {})
	for id: String in cl:
		if data.items.has(StringName(id)) and int(cl[id]) > 0:
			claims[StringName(id)] = int(cl[id])
	traders.load_dict(d.get("traders", {}))
	now = float(d.get("now", now))


# --- Internals -----------------------------------------------------------------

## Pays out fills. `taker` is the order just submitted; `inv` receives the player's
## bought items when the player is the taker. Returns the player's totals.
func _settle(fills: Array[Dictionary], taker: MarketOrder, inv: Inventory, at: float) -> Dictionary:
	var res := {"earned": 0, "spent": 0, "sold": 0, "bought": 0}
	for f in fills:
		var item: StringName = f["item"]
		var price: int = f["price"]
		var n: int = f["amount"]
		var buy: MarketOrder = f["buy"]
		var sell: MarketOrder = f["sell"]
		var value := price * n
		history_of(item).record(price, n, at)
		if sell.is_player():
			var net := value - tax_for(value)
			player_wallet.add(net)
			res["earned"] += net
			res["sold"] += n
			traders.impact(item, -n)
			if sell != taker:
				player_traded.emit(item, n, net, true)
		if buy.is_player():
			if buy.price > price: # held at the order's limit; refund the difference
				player_wallet.add((buy.price - price) * n)
			_deliver(item, n, inv if buy == taker else null)
			res["spent"] += value
			res["bought"] += n
			traders.impact(item, n)
			if buy != taker:
				player_traded.emit(item, n, value, false)
	return res


func _give_back(o: MarketOrder, inv: Inventory) -> void:
	if o.amount <= 0:
		return
	if o.is_buy():
		player_wallet.add(o.price * o.amount)
	else:
		_deliver(o.item, o.amount, inv)


func _deliver(item: StringName, n: int, inv: Inventory) -> void:
	var left := inv.add(item, n) if inv else n
	if left > 0:
		claims[item] = claims.get(item, 0) + left


static func _err(key: String) -> Dictionary:
	return {"error": key, "filled": 0, "silver": 0, "listed": 0, "fee": 0}
