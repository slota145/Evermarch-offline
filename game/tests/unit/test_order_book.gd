extends TestCase

var book: OrderBook


func before_each() -> void:
	book = OrderBook.new()


func _o(buy: bool, price: int, amount: int, owner: StringName = &"npc", item: StringName = &"log_t1") -> MarketOrder:
	return MarketOrder.create(MarketOrder.OrderSide.BUY if buy else MarketOrder.OrderSide.SELL, item, price, amount, owner, 0.0, 100.0)


func test_non_crossing_orders_rest() -> void:
	assert_eq(book.submit(_o(true, 10, 5)).size(), 0)
	assert_eq(book.submit(_o(false, 12, 5)).size(), 0)
	assert_eq(book.best_buy(&"log_t1"), 10)
	assert_eq(book.best_sell(&"log_t1"), 12)
	assert_eq(book.size(), 2)


func test_match_at_resting_price_with_partial_fill() -> void:
	book.submit(_o(false, 12, 5))
	var buy := _o(true, 15, 8)
	var fills := book.submit(buy)
	assert_eq(fills.size(), 1)
	assert_eq(fills[0]["price"], 12, "trade at the resting order's price")
	assert_eq(fills[0]["amount"], 5)
	assert_eq(buy.amount, 3, "rest of the buy stays open")
	assert_eq(book.best_buy(&"log_t1"), 15)
	assert_eq(book.best_sell(&"log_t1"), 0)


func test_price_then_time_priority() -> void:
	var a := _o(false, 12, 2)
	var b := _o(false, 11, 2)
	var c := _o(false, 11, 2)
	book.submit(a)
	book.submit(b)
	book.submit(c)
	var fills := book.submit(_o(true, 12, 5))
	assert_eq(fills.size(), 3)
	assert_true(fills[0]["sell"] == b, "cheapest first")
	assert_true(fills[1]["sell"] == c, "then oldest at the same price")
	assert_true(fills[2]["sell"] == a)
	assert_eq(a.amount, 1)


func test_immediate_or_cancel_does_not_rest() -> void:
	book.submit(_o(true, 9, 3))
	var sell := _o(false, 5, 10)
	var fills := book.submit(sell, false)
	assert_eq(fills.size(), 1)
	assert_eq(sell.amount, 7)
	assert_eq(book.size(), 0)


func test_cancel_and_expire() -> void:
	var a := _o(true, 9, 3)
	book.submit(a)
	var b := MarketOrder.create(MarketOrder.OrderSide.SELL, &"log_t1", 20, 1, &"npc", 0.0, 50.0)
	book.submit(b)
	assert_true(book.cancel(a.id) == a)
	assert_true(book.cancel(a.id) == null)
	assert_eq(book.expire(49.0).size(), 0)
	assert_eq(book.expire(50.0).size(), 1)
	assert_eq(book.size(), 0)


func test_quote_does_not_change_book() -> void:
	book.submit(_o(false, 10, 3))
	book.submit(_o(false, 12, 3))
	var q := book.quote(&"log_t1", true, 5)
	assert_eq(q["amount"], 5)
	assert_eq(q["total"], 3 * 10 + 2 * 12)
	assert_eq(q["worst_price"], 12)
	assert_eq(book.quote(&"log_t1", true, 5, 11)["amount"], 3, "limit price")
	assert_eq(book.orders(&"log_t1", false).size(), 2)


func test_save_roundtrip_keeps_priority() -> void:
	book.submit(_o(false, 11, 2))
	book.submit(_o(false, 11, 4, &"player"))
	var copy := OrderBook.new()
	copy.load_list(JSON.parse_string(JSON.stringify(book.to_list())), book.next_id)
	assert_eq(copy.size(), 2)
	var fills := copy.submit(_o(true, 11, 1))
	assert_eq((fills[0]["sell"] as MarketOrder).owner, &"npc", "older order still first")
	assert_true(copy.next_id > fills[0]["sell"].id)
