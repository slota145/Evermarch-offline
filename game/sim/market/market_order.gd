class_name MarketOrder
extends RefCounted
## One buy or sell order in a city order book. `amount` is what is still open.
## Owners: &"player" or &"npc" (fake traders; agents get their own ids in M5).

enum OrderSide { BUY, SELL }

const PLAYER := &"player"
const NPC := &"npc"

var id: int = 0
var side: OrderSide = OrderSide.SELL
var item: StringName
var price: int = 1 # silver per unit
var amount: int = 0 # still open
var initial: int = 0
var owner: StringName = NPC
var created: float = 0.0
var expires: float = 0.0


static func create(order_side: OrderSide, item_id: StringName, unit_price: int, count: int, owner_id: StringName, now: float, life: float) -> MarketOrder:
	var o := MarketOrder.new()
	o.side = order_side
	o.item = item_id
	o.price = maxi(1, unit_price)
	o.amount = maxi(0, count)
	o.initial = o.amount
	o.owner = owner_id
	o.created = now
	o.expires = now + life
	return o


func is_buy() -> bool:
	return side == OrderSide.BUY


func is_player() -> bool:
	return owner == PLAYER


## Would this order trade with a resting order on the other side?
func crosses(resting: MarketOrder) -> bool:
	return resting.price <= price if is_buy() else resting.price >= price


func to_dict() -> Dictionary:
	return {
		"id": id, "side": "buy" if is_buy() else "sell", "item": String(item), "price": price,
		"amount": amount, "initial": initial, "owner": String(owner), "created": created, "expires": expires,
	}


static func from_dict(d: Dictionary) -> MarketOrder:
	var o := MarketOrder.new()
	o.id = int(d.get("id", 0))
	o.side = OrderSide.BUY if str(d.get("side", "sell")) == "buy" else OrderSide.SELL
	o.item = StringName(str(d.get("item", "")))
	o.price = maxi(1, int(d.get("price", 1)))
	o.amount = int(d.get("amount", 0))
	o.initial = int(d.get("initial", o.amount))
	o.owner = StringName(str(d.get("owner", "npc")))
	o.created = float(d.get("created", 0.0))
	o.expires = float(d.get("expires", 0.0))
	return o
