class_name CityMarket
extends RefCounted
## One city's market: order book + fees + escrow + price history + pickup storage.
##
## Order owners:
## - accounts with real money (the player, simulated players): registered with
##   register_account(); their silver and goods move for real;
## - CITY (the city's own demand, see CityBuyer; building projects, CityGrowth): pays
##   from the city treasury (D-369), which taxes, setup fees, the shop and agents'
##   upkeep fill, plus a small daily income; goods it buys are consumed (sink);
## - NPC (fake traders, M4, off by default): unlimited silver and goods.
##
## Money flow for an account:
## - sell order: items leave the bag when placed; silver (minus sales tax) goes
##   straight to the wallet on each fill;
## - buy order: silver (price × amount) is held when placed; bought items go to
##   the bag when buying instantly, otherwise to the owner's pickup storage;
## - setup fee (non-refundable) is paid for the part of an order that rests in the book;
## - cancelled/expired sells return items (to the bag or pickup), buys return held silver.

signal player_traded(item: StringName, amount: int, silver: int, sold: bool)
signal player_order_expired(order: MarketOrder)
## A resting order of any account was (partly) filled; silver is net for sellers.
signal account_filled(owner: StringName, item: StringName, amount: int, silver: int, sold: bool)
## Every trade of the player, instant or a resting order filled later: silver received
## (sold, after tax) or paid (bought). Guild dues are counted from it.
signal player_settled(silver: int, sold: bool)
signal changed

const CITY := &"city"

var city: CityDef
var data: GameData
var book := OrderBook.new()
var history: Dictionary[StringName, PriceHistory] = {}
## The player's pickup storage.
var claims: Dictionary[StringName, int] = {}
## Pickup storage of other accounts (owner -> {item: count}).
var account_claims: Dictionary[StringName, Dictionary] = {}
var accounts: Dictionary[StringName, Wallet] = {}
var traders: FakeTraders
var buyer: CityBuyer
## The city's construction projects (M10b): buy orders for building goods.
var growth: CityGrowth
var player_wallet: Wallet
var now: float = 0.0
## Economy counters since the world started (for the dev view).
var totals: Dictionary = {"trades": 0, "volume": 0, "fees": 0, "taxes": 0, "city_paid": 0, "treasury_in": 0,
	"station_fees": 0, "burned": 0}
## Silver of the city (D-369): pays the city's buy orders; may dip below 0 by the
## fills of orders placed while it still had money (CityBuyer stops buying then).
var treasury: int = 0
## Daily value of the city's demand at base prices (sizes the treasury).
var demand_value: float = 0.0
## City demand multiplier (set_demand_mult).
var demand_mult: float = 1.0
var _income_carry: float = 0.0
var _income_time: float = -INF

var setup_fee: float = 0.015
var sales_tax: float = 0.04
## Share of the sales tax that leaves the game instead of filling the treasury (D-379).
var tax_burn_share: float = 0.0
## Station usage fee: share of the base value of what is crafted; burned (D-379).
var station_fee: float = 0.0
var player_order_life: float = 86400.0
var _bucket_seconds: float = 600.0
var _bucket_count: int = 48
## reference_price() cache: item -> price; cleared for an item when it trades,
## and fully when time moves to a new history bucket.
var _ref_cache: Dictionary[StringName, float] = {}
var _ref_cache_bucket: int = -1


func _init(city_def: CityDef, game_data: GameData, wallet: Wallet, world_seed: int = 1) -> void:
	city = city_def
	data = game_data
	player_wallet = wallet
	accounts[MarketOrder.PLAYER] = wallet
	var r := game_data.market_rules()
	setup_fee = float(r.get("setup_fee", setup_fee))
	sales_tax = float(r.get("sales_tax", sales_tax))
	tax_burn_share = clampf(float(r.get("tax_burn_share", 0.0)), 0.0, 1.0)
	station_fee = float(r.get("station_fee", 0.0))
	player_order_life = float(r.get("player_order_hours", 24.0)) * 3600.0
	_bucket_seconds = float(r.get("history_bucket_seconds", _bucket_seconds))
	_bucket_count = int(r.get("history_buckets", _bucket_count))
	traders = FakeTraders.new(city_def, game_data, hash([world_seed, String(city_def.id)]))
	buyer = CityBuyer.new(city_def, game_data)
	growth = CityGrowth.new(city_def, game_data)
	growth.completed.connect(func(_p: StringName) -> void: apply_growth())
	apply_growth()
	set_demand_mult(1.0)
	treasury = roundi(demand_value * _treasury_rule("start_days", 3.0))


## Scales the city's own demand (CityBuyer) and the treasury's yardstick, e.g. to the
## virtual population living in the city (D-375).
func set_demand_mult(mult: float) -> void:
	demand_mult = maxf(0.0, mult)
	demand_value = 0.0
	for id: StringName in city.demand_per_day:
		if data.items.has(id):
			demand_value += city.demand_per_day[id] * demand_mult * city.base_price(data.item(id))


## Fees follow the city's buildings (a warehouse lowers them).
func apply_growth() -> void:
	var r := data.market_rules()
	var mult := growth.effect("market_fee_mult")
	setup_fee = float(r.get("setup_fee", 0.015)) * mult
	sales_tax = float(r.get("sales_tax", 0.04)) * mult


func register_account(owner: StringName, wallet: Wallet) -> void:
	accounts[owner] = wallet


# --- Time -------------------------------------------------------------------

## Advances the market to time `t` (fake traders, city demand, expiries).
## Emits `changed` only when something happened.
func update(t: float) -> void:
	_add_income(t)
	var steps := traders.update(self, t)
	steps += buyer.update(self, t)
	steps += growth.update(self, t)
	var expired := expire_until(t)
	now = maxf(now, t)
	if steps > 0 or expired > 0:
		changed.emit()


## Removes expired orders (accounts get goods / silver back). Returns how many.
func expire_until(t: float) -> int:
	var expired := book.expire(t)
	for o in expired:
		_give_back(o, null)
		if o.is_player():
			player_order_expired.emit(o)
	return expired.size()


# --- Orders for accounts ---------------------------------------------------------

## Fee for resting an order of this total value.
## Silver flowing into the treasury (taxes, fees, upkeep...).
func fund(silver: int) -> void:
	if silver <= 0:
		return
	treasury += silver
	totals["treasury_in"] += silver


## Silver leaving the game (station fees, burned taxes, treasury overflow).
func burn(silver: int) -> void:
	if silver > 0:
		totals["burned"] += silver


## Usage fee of `times` batches of a recipe at this city's station: a share of the
## base value of the outputs (D-379).
func station_fee_for(r: RecipeDef, times: int = 1) -> int:
	if r == null or times <= 0 or station_fee <= 0.0:
		return 0
	var value := 0.0
	for id: StringName in r.outputs:
		var def := data.item(id)
		if def:
			value += city.base_price(def) * r.outputs[id]
	return ceili(value * station_fee * times)


## Takes the station fee of `times` batches from `wallet` and burns it.
## False (nothing paid) when the wallet can't cover it; `partial` takes what there is
## instead (simulated crafters must never get stuck holding inputs).
func charge_station(wallet: Wallet, r: RecipeDef, times: int = 1, partial: bool = false) -> bool:
	var fee := station_fee_for(r, times)
	if partial:
		fee = mini(fee, wallet.silver)
	if fee <= 0:
		return true
	if not wallet.pay(fee):
		return false
	totals["station_fees"] += fee
	burn(fee)
	return true


## Pays out of the treasury, at most what it holds. Returns the silver paid.
func spend(silver: int) -> int:
	var paid := clampi(silver, 0, maxi(0, treasury))
	treasury -= paid
	return paid


## 0..1: how full the treasury is against `comfort_days` of demand.
func treasury_fill() -> float:
	var comfort := demand_value * _treasury_rule("comfort_days", 1.0)
	return clampf(float(treasury) / comfort, 0.0, 1.0) if comfort > 0.0 else 1.0


func _treasury_rule(key: String, default: float) -> float:
	return float((data.market_rules().get("treasury", {}) as Dictionary).get(key, default))


func _add_income(t: float) -> void:
	if _income_time == -INF: # first update: count from the market's clock
		_income_time = minf(now, t)
	if t <= _income_time:
		return
	var days := (t - _income_time) / 86400.0
	_income_carry += demand_value * _treasury_rule("income_days", 0.02) * days
	_income_time = t
	# Silver above `cap_days` of demand slowly leaves the game (the city spends it on
	# guards, walls, feasts...): a thermostat for the money supply (D-379).
	var cap_days := _treasury_rule("cap_days", -1.0)
	var cap := demand_value * cap_days
	if cap_days >= 0.0 and treasury > cap:
		var gone := roundi((treasury - cap) * (1.0 - exp(-_treasury_rule("overflow_decay", 0.0) * days)))
		if gone > 0:
			treasury -= gone
			burn(gone)
	if _income_carry >= 1.0:
		var n := floori(_income_carry)
		_income_carry -= n
		treasury += n


func fee_for(value: int) -> int:
	return ceili(value * setup_fee) if value > 0 else 0


func tax_for(value: int) -> int:
	return roundi(value * sales_tax)


## Sell from `inv`. `instant` = only take existing buy orders priced >= `price`
## (nothing rests). Result: {error, filled, silver, listed, fee, order}.
func sell(owner: StringName, inv: Inventory, item: StringName, amount: int, price: int, instant: bool, life: float = -1.0) -> Dictionary:
	var wallet: Wallet = accounts.get(owner)
	if wallet == null:
		return _err("MARKET_ERR_AMOUNT")
	if amount <= 0 or inv.count_of(item) < amount:
		return _err("MARKET_ERR_NOT_ENOUGH_ITEMS")
	price = maxi(1, price)
	if not instant and not wallet.can_pay(fee_for(price * amount)):
		return _err("MARKET_ERR_NO_SILVER_FEE")
	inv.remove(item, amount)
	var order := MarketOrder.create(MarketOrder.OrderSide.SELL, item, price, amount, owner, now, player_order_life if life < 0.0 else life)
	var fills := book.submit(order, not instant)
	var res := _settle(fills, order, inv, now)
	var fee := 0
	if order.amount > 0:
		if instant:
			_deliver(owner, item, order.amount, inv)
		else:
			fee = fee_for(price * order.amount)
			_burn_fee(wallet, fee)
	changed.emit()
	return {"error": "", "filled": res["sold"], "silver": res["earned"], "listed": order.amount if not instant else 0,
		"fee": fee, "order": order if order.amount > 0 and not instant else null}


## Buy with the owner's silver. `instant` = only take existing sell orders priced <= `price`.
## Result: {error, filled, silver (spent), listed, fee, order}.
func buy(owner: StringName, inv: Inventory, item: StringName, amount: int, price: int, instant: bool, life: float = -1.0) -> Dictionary:
	var wallet: Wallet = accounts.get(owner)
	if wallet == null or amount <= 0 or not data.items.has(item):
		return _err("MARKET_ERR_AMOUNT")
	price = maxi(1, price)
	var cost := price * amount
	if not wallet.can_pay(cost + (0 if instant else fee_for(cost))):
		return _err("MARKET_ERR_NO_SILVER")
	wallet.pay(cost) # held until filled / cancelled
	var order := MarketOrder.create(MarketOrder.OrderSide.BUY, item, price, amount, owner, now, player_order_life if life < 0.0 else life)
	var fills := book.submit(order, not instant)
	var res := _settle(fills, order, inv, now)
	var fee := 0
	if order.amount > 0:
		if instant:
			wallet.add(order.amount * price)
		else:
			fee = fee_for(price * order.amount)
			_burn_fee(wallet, fee)
	changed.emit()
	return {"error": "", "filled": res["bought"], "silver": res["spent"], "listed": order.amount if not instant else 0,
		"fee": fee, "order": order if order.amount > 0 and not instant else null}


## Cancels an order of `owner`. Items return to `inv` (or pickup if it is full / null).
func cancel_order(owner: StringName, id: int, inv: Inventory) -> bool:
	var o := book.get_order(id)
	if o == null or o.owner != owner:
		return false
	book.cancel(id)
	_give_back(o, inv)
	changed.emit()
	return true


## Moves the owner's pickup storage into `inv`; returns how many units moved.
func take_claims_of(owner: StringName, inv: Inventory) -> int:
	var store := _claims_of(owner)
	var moved := 0
	for id: StringName in store.keys():
		var left := inv.add(id, store[id])
		moved += int(store[id]) - left
		if left > 0:
			store[id] = left
		else:
			store.erase(id)
	if moved > 0:
		changed.emit()
	return moved


## Puts goods straight into the owner's pickup storage (e.g. the player's other
## characters storing what they gathered).
func deposit(owner: StringName, item: StringName, n: int) -> void:
	if n <= 0:
		return
	var store := _claims_of(owner)
	store[item] = int(store.get(item, 0)) + n
	changed.emit()


## Bank: moves up to `n` of `item` from the owner's storage into `inv`. Returns how many.
func take_item_of(owner: StringName, item: StringName, n: int, inv: Inventory) -> int:
	var store := _claims_of(owner)
	var have := int(store.get(item, 0))
	n = mini(n, have)
	if n <= 0:
		return 0
	var moved := n - inv.add(item, n)
	if moved <= 0:
		return 0
	if have - moved > 0:
		store[item] = have - moved
	else:
		store.erase(item)
	changed.emit()
	return moved


## Bank: stores up to `n` of `item` from `inv` in the owner's storage. Returns how many.
func store_item_of(owner: StringName, item: StringName, n: int, inv: Inventory) -> int:
	n = mini(n, inv.count_of(item))
	if n <= 0:
		return 0
	inv.remove(item, n)
	deposit(owner, item, n)
	return n


# --- Player shortcuts ---------------------------------------------------------------

func player_sell(inv: Inventory, item: StringName, amount: int, price: int, instant: bool) -> Dictionary:
	return sell(MarketOrder.PLAYER, inv, item, amount, price, instant)


func player_buy(inv: Inventory, item: StringName, amount: int, price: int, instant: bool) -> Dictionary:
	return buy(MarketOrder.PLAYER, inv, item, amount, price, instant)


func cancel_player_order(id: int, inv: Inventory) -> bool:
	return cancel_order(MarketOrder.PLAYER, id, inv)


func player_orders() -> Array[MarketOrder]:
	return book.orders_of(MarketOrder.PLAYER)


func take_claims(inv: Inventory) -> int:
	return take_claims_of(MarketOrder.PLAYER, inv)


func claims_count() -> int:
	var n := 0
	for c: int in claims.values():
		n += c
	return n


# --- Unlimited traders (fake NPC, city) ---------------------------------------------

## Places a resting order for an unlimited trader. Returns the fills.
func npc_order(is_buy: bool, item: StringName, price: int, amount: int, life: float, t: float, owner: StringName = MarketOrder.NPC) -> Array[Dictionary]:
	var order := MarketOrder.create(MarketOrder.OrderSide.BUY if is_buy else MarketOrder.OrderSide.SELL, item, price, amount, owner, t, life)
	var fills := book.submit(order, true)
	_settle(fills, order, null, t)
	return fills


## Takes existing orders up to `limit` price, nothing rests. Returns the fills.
func npc_take(is_buy: bool, item: StringName, amount: int, limit: int, t: float, owner: StringName = MarketOrder.NPC) -> Array[Dictionary]:
	var order := MarketOrder.create(MarketOrder.OrderSide.BUY if is_buy else MarketOrder.OrderSide.SELL, item, limit, amount, owner, t, 0.0)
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


## A sensible current price for an item (avg > last > mid of book > base).
func reference_price(item: StringName) -> float:
	var bucket := floori(now / _bucket_seconds)
	if bucket != _ref_cache_bucket:
		_ref_cache.clear()
		_ref_cache_bucket = bucket
	if _ref_cache.has(item):
		return _ref_cache[item]
	var v := _reference_price(item)
	_ref_cache[item] = v
	return v


func _reference_price(item: StringName) -> float:
	var s := stats(item)
	if s["avg"] > 0.0:
		return s["avg"]
	if s["last"] > 0:
		return float(s["last"])
	if s["best_buy"] > 0 and s["best_sell"] > 0:
		return (s["best_buy"] + s["best_sell"]) * 0.5
	return city.base_price(data.item(item))


# --- Save --------------------------------------------------------------------

func to_dict() -> Dictionary:
	var hist := {}
	for id: StringName in history:
		hist[String(id)] = history[id].to_dict()
	var acc := {}
	for owner: StringName in account_claims:
		if not account_claims[owner].is_empty():
			acc[String(owner)] = _str_keys(account_claims[owner])
	return {"orders": book.to_list(), "next_id": book.next_id, "history": hist, "claims": _str_keys(claims),
		"account_claims": acc, "traders": traders.to_dict(), "buyer": buyer.to_dict(), "growth": growth.to_dict(), "totals": totals.duplicate(), "now": now,
		"treasury": treasury, "income_time": _income_time if _income_time > -INF else now}


func load_dict(d: Dictionary) -> void:
	book.load_list(d.get("orders", []), int(d.get("next_id", 1)))
	history.clear()
	var hist: Dictionary = d.get("history", {})
	for id: String in hist:
		history_of(StringName(id)).load_dict(hist[id])
	claims.clear()
	_load_items(claims, d.get("claims", {}))
	account_claims.clear()
	var acc: Dictionary = d.get("account_claims", {})
	for owner: String in acc:
		_load_items(_claims_of(StringName(owner)), acc[owner])
	traders.load_dict(d.get("traders", {}))
	buyer.load_dict(d.get("buyer", {}), book)
	growth.load_dict(d.get("growth", {}), book)
	apply_growth()
	var tot: Dictionary = d.get("totals", {})
	for k: String in tot:
		totals[k] = int(tot[k])
	now = float(d.get("now", now))
	treasury = int(d.get("treasury", treasury)) # older saves: a fresh treasury
	_income_time = float(d.get("income_time", now))


# --- Internals -----------------------------------------------------------------

## Pays out fills. `taker` is the order just submitted; `inv` receives bought items
## when the taker is buying. Returns the taker's totals.
func _settle(fills: Array[Dictionary], taker: MarketOrder, inv: Inventory, at: float) -> Dictionary:
	var res := {"earned": 0, "spent": 0, "sold": 0, "bought": 0}
	for f in fills:
		var item: StringName = f["item"]
		var price: int = f["price"]
		var n: int = f["amount"]
		var b: MarketOrder = f["buy"]
		var s: MarketOrder = f["sell"]
		var value := price * n
		history_of(item).record(price, n, at)
		_ref_cache.erase(item)
		totals["trades"] += 1
		totals["volume"] += value
		var seller: Wallet = accounts.get(s.owner)
		var buyer_wallet: Wallet = accounts.get(b.owner)
		if b.owner == CITY:
			treasury -= value
			totals["city_paid"] += value
		if s.owner == CITY: # the city shop
			fund(value - tax_for(value))
		if seller or s.owner == CITY:
			var tax := tax_for(value)
			totals["taxes"] += tax
			var gone := roundi(tax * tax_burn_share)
			burn(gone)
			fund(tax - gone)
		if seller:
			var tax := tax_for(value)
			seller.add(value - tax)
			if s.is_player():
				player_settled.emit(value - tax, true)
			if s == taker:
				res["earned"] += value - tax
				res["sold"] += n
			else:
				account_filled.emit(s.owner, item, n, value - tax, true)
				if s.is_player():
					player_traded.emit(item, n, value - tax, true)
		if buyer_wallet:
			if b.price > price: # held at the order's limit; refund the difference
				buyer_wallet.add((b.price - price) * n)
			_deliver(b.owner, item, n, inv if b == taker else null)
			if b.is_player():
				player_settled.emit(value, false)
			if b == taker:
				res["spent"] += value
				res["bought"] += n
			else:
				account_filled.emit(b.owner, item, n, value, false)
				if b.is_player():
					player_traded.emit(item, n, value, false)
		if traders.enabled and (s.owner == MarketOrder.NPC) != (b.owner == MarketOrder.NPC):
			traders.impact(item, n if s.owner == MarketOrder.NPC else -n)
	return res


func _give_back(o: MarketOrder, inv: Inventory) -> void:
	var wallet: Wallet = accounts.get(o.owner)
	if o.amount <= 0 or wallet == null:
		return
	if o.is_buy():
		wallet.add(o.price * o.amount)
	else:
		_deliver(o.owner, o.item, o.amount, inv)


func _deliver(owner: StringName, item: StringName, n: int, inv: Inventory) -> void:
	if not accounts.has(owner):
		return # city / NPC: consumed
	var left := inv.add(item, n) if inv else n
	if left > 0:
		var store := _claims_of(owner)
		store[item] = int(store.get(item, 0)) + left


func _burn_fee(wallet: Wallet, fee: int) -> void:
	wallet.pay(fee)
	totals["fees"] += fee
	fund(fee)


func _claims_of(owner: StringName) -> Dictionary:
	if owner == MarketOrder.PLAYER:
		return claims
	if not account_claims.has(owner):
		account_claims[owner] = {}
	return account_claims[owner]


func _load_items(into: Dictionary, src: Dictionary) -> void:
	for id: String in src:
		if data.items.has(StringName(id)) and int(src[id]) > 0:
			into[StringName(id)] = int(src[id])


static func _str_keys(d: Dictionary) -> Dictionary:
	var out := {}
	for k: Variant in d:
		out[String(k)] = d[k]
	return out


static func _err(key: String) -> Dictionary:
	return {"error": key, "filled": 0, "silver": 0, "listed": 0, "fee": 0, "order": null}
