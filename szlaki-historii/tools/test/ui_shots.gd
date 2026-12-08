extends Node
## Zrzuty ekranu paneli interfejsu (menu, karta wstępu, dialog, stacja wiedzy, quiz, kodeks, zakończenie).
##   godot --rendering-driver opengl3 --path . -- --run=res://tools/test/ui_shots.gd --out=/sciezka
var main: Node
var args: Dictionary
var _out := ""


func _shot(shot: String) -> void:
	await get_tree().create_timer(0.6).timeout
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [_out, shot])
	print("UI ", shot)


func _ready() -> void:
	_out = args.get("out", "user://zrzuty")
	DirAccess.make_dir_recursive_absolute(_out)
	await get_tree().create_timer(2.5).timeout
	await _shot("u1_menu")
	var list: Array = Game.list_scenarios()
	main.start_scenario(list[0]["path"], false, false)
	await get_tree().create_timer(3.0).timeout
	await _shot("u2_wstep")
	for i in 3:
		main.hud._card_next("")
		await get_tree().create_timer(0.3).timeout
	await get_tree().create_timer(0.8).timeout
	# dialog z wyborem
	Game.set_flag("talked_mane")
	var npc = main.npcs["keliya"]
	main.player.teleport(npc.global_position + Vector3(2.4, 0, 1.2), 290)
	await get_tree().create_timer(0.5).timeout
	npc.interact(main.player)
	await get_tree().create_timer(0.3).timeout
	main.hud._dlg_advance()
	await _shot("u3_dialog")
	main.hud._dlg_end()
	# stacja wiedzy i quiz
	var st = main.stations[2]
	main.player.teleport(st.global_position + Vector3(0, 0, -1.5), 180)
	st.interact(main.player)
	await _shot("u4_stacja")
	main.hud._show_quiz()
	await _shot("u5_quiz")
	main.hud.close_station()
	# kodeks
	main.hud.open_codex()
	await _shot("u6_kodeks")
	main.hud.open_codex("fakty")
	await _shot("u7_kodeks_fakty")
	main.hud.close_codex()
	# zakończenie
	Game.add_scores({"dyplomacja": 8})
	Game.set_flags(["talked_keliya", "blessing", "reach:karnak_pylon_pd", "gifts_recorded", "seal", "travel:prom_karnak", "gate_open", "audience_done"])
	await get_tree().create_timer(1.6).timeout
	await _shot("u8_epilog")
	main.hud._card_next("")
	main.hud._card_next("")
	await _shot("u9_podsumowanie")
	get_tree().quit()
