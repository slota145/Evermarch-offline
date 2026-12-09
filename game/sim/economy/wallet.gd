class_name Wallet
extends RefCounted
## Silver held by one owner (the player now; agents in M5).

signal changed

var silver: int = 0


func _init(amount: int = 0) -> void:
	silver = amount


func can_pay(amount: int) -> bool:
	return amount <= silver


func add(amount: int) -> void:
	if amount == 0:
		return
	silver += amount
	changed.emit()


## Takes `amount` if there is enough; returns false (and changes nothing) otherwise.
func pay(amount: int) -> bool:
	if amount < 0 or amount > silver:
		return false
	add(-amount)
	return true
