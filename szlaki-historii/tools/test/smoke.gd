extends Node
## Test dymny: uruchamia scenariusz, czeka kilka klatek i wypisuje stan.
var main: Node
var args: Dictionary

func _ready() -> void:
	await get_tree().create_timer(3.0).timeout
	print("SMOKE world=", main.world, " player=", main.player, " stations=", main.stations.size(), " npcs=", main.npcs.size())
	if main.player:
		print("SMOKE player pos=", main.player.global_position, " on_floor=", main.player.is_on_floor())
	print("SMOKE objective=", Game.current_objective().get("id", "-"), " flags=", Game.flags.keys())
	get_tree().quit()
