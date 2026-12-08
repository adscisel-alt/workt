class_name Interactable
extends Node3D
## Obiekt, z którym gracz może wejść w interakcję klawiszem [E]: stacja wiedzy, postać, przeprawa.

var radius := 3.0
var enabled := true


func _enter_tree() -> void:
	add_to_group("interactable")


func can_interact() -> bool:
	return enabled and is_visible_in_tree()


func get_prompt() -> String:
	return ""


func interact(_player: Node3D) -> void:
	pass


func focus_position() -> Vector3:
	return global_position
