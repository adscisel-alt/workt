class_name TravelPoint
extends Interactable
## Przeprawa / szybka podróż między kotwicami (np. łodzią przez Nil).

signal travel_requested(point: TravelPoint)

var data: Dictionary = {}


func setup(travel_data: Dictionary) -> void:
	data = travel_data
	name = "Przeprawa_" + String(data["id"])
	radius = float(data.get("radius", 3.5))


func can_interact() -> bool:
	return enabled and Game.check(data.get("show_when", []))


func unlocked() -> bool:
	return Game.free_roam or Game.check(data.get("if", []))


func get_prompt() -> String:
	return String(data.get("prompt", "Podróżuj"))


func interact(_player: Node3D) -> void:
	travel_requested.emit(self)
