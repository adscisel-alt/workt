class_name Hud
extends CanvasLayer
## Cały interfejs gry budowany w kodzie: nakładki rozgrywki (cel, kompas, punkty, podpowiedź
## interakcji), karty stacji wiedzy z quizem, dialogi z wyborami, karty fabularne, kodeks,
## pauza i menu główne.

signal start_requested(path: String, free_roam: bool)
signal menu_requested
signal quit_requested
signal dialogue_finished(dialogue_id: String)
signal cards_closed(action: String)

var main: Node                       # węzeł Main: world, player, target_position(), stations
var in_game := false
var photo_mode := false

var _root: Control
var _game_layer: Control
var _obj_panel: PanelContainer
var _obj_title: Label
var _obj_text: Label
var _obj_side: VBoxContainer
var _compass: CompassBar
var _score_box: HBoxContainer
var _prompt: PanelContainer
var _prompt_label: Label
var _toasts: VBoxContainer
var _zone_box: VBoxContainer
var _zone_title: Label
var _zone_sub: Label
var _hint: Label
var _fade: ColorRect

var _dialogue: PanelContainer
var _dlg_speaker: Label
var _dlg_text: Label
var _dlg_choices: VBoxContainer
var _dlg_hint: Label
var _dlg_id := ""
var _dlg_def: Dictionary = {}
var _dlg_node: Dictionary = {}
var _dlg_npc: Npc
var _dlg_visible_choices: Array = []
var _dlg_tween: Tween
var _dlg_opened_at := 0

var _station: PanelContainer
var _st_kicker: Label
var _st_title: Label
var _st_body: VBoxContainer
var _st_buttons: HBoxContainer
var _st_scroll: ScrollContainer
var _st_current: Station
var _st_opened_at := 0

var _card: PanelContainer
var _card_kicker: Label
var _card_title: Label
var _card_text: RichTextLabel
var _card_buttons: HBoxContainer
var _card_scroll: ScrollContainer
var _cards: Array = []
var _card_i := 0

var _codex: PanelContainer
var _codex_tabs: HBoxContainer
var _codex_list: VBoxContainer
var _codex_content: VBoxContainer
var _codex_tab := "odkrycia"

var _pause: PanelContainer
var _menu: Control
var _menu_list: VBoxContainer
var _sfx: Dictionary = {}
var _zone_tween: Tween


# =========================================================================== klasy pomocnicze
class PapyrusBorder extends Control:
	## Ozdobna podwójna ramka rysowana na panelu papirusowym (dziecko PanelContainer).
	var margin := 30.0

	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var r := Rect2(Vector2(-margin + 9, -margin + 9), size + Vector2(2 * margin - 18, 2 * margin - 18))
		draw_rect(r, UiTheme.OCHRE, false, 2.0)
		draw_rect(r.grow(-5), Color(UiTheme.INK, 0.45), false, 1.0)


class CompassBar extends Control:
	## Pasek kompasu u góry ekranu ze znacznikami celu i pobliskich stacji wiedzy.
	const HALF := 1.2                 # połowa pokazywanego wycinka (radiany)
	var heading := 0.0                # azymut kamery: 0 = północ, rośnie ku wschodowi
	var markers: Array = []           # {bearing, dist, kind: "objective" | "station" | "seen"}

	func _init() -> void:
		custom_minimum_size = Vector2(620, 62)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var w := size.x
		var cx := w * 0.5
		var y := 26.0
		var font := UiTheme.title_font()
		draw_rect(Rect2(0, y, w, 2), Color(1, 1, 1, 0.22))
		var names := ["PN", "WSCH", "PD", "ZACH"]
		for i in 24:
			var d := wrapf(deg_to_rad(i * 15.0) - heading, -PI, PI)
			if absf(d) > HALF:
				continue
			var x := cx + d / HALF * cx
			var alpha := 1.0 - pow(absf(d) / HALF, 3.0)
			var major := i % 6 == 0
			draw_line(Vector2(x, y - (9.0 if major else 4.0)), Vector2(x, y + 2), Color(1, 1, 1, 0.75 * alpha), 2.0 if major else 1.0)
			if major:
				@warning_ignore("integer_division")
				var txt: String = names[i / 6]
				draw_string(font, Vector2(x - 40, y - 13), txt, HORIZONTAL_ALIGNMENT_CENTER, 80, 14, Color(UiTheme.LIGHT, alpha))
		draw_colored_polygon(PackedVector2Array([Vector2(cx - 6, y + 11), Vector2(cx + 6, y + 11), Vector2(cx, y + 4)]), UiTheme.GOLD)
		for m in markers:
			var d := wrapf(float(m["bearing"]) - heading, -PI, PI)
			var kind: String = m["kind"]
			if kind != "objective" and absf(d) > HALF:
				continue
			var x := cx + clampf(d, -HALF, HALF) / HALF * cx
			match kind:
				"objective":
					var pts := PackedVector2Array([Vector2(x, y - 9), Vector2(x + 8, y + 1), Vector2(x, y + 11), Vector2(x - 8, y + 1)])
					draw_colored_polygon(pts, UiTheme.GOLD)
					draw_polyline(PackedVector2Array([pts[0], pts[1], pts[2], pts[3], pts[0]]), Color(0.1, 0.07, 0.03), 1.5)
					draw_string(UiTheme.bold_font(), Vector2(x - 40, y + 31), "%d m" % int(m["dist"]), HORIZONTAL_ALIGNMENT_CENTER, 80, 15, UiTheme.LIGHT)
				"station":
					draw_circle(Vector2(x, y + 1), 8.0, Color(0.1, 0.07, 0.03, 0.85))
					draw_arc(Vector2(x, y + 1), 8.0, 0, TAU, 20, UiTheme.GOLD, 1.5)
					draw_string(UiTheme.bold_font(), Vector2(x - 10, y + 7), "?", HORIZONTAL_ALIGNMENT_CENTER, 20, 15, UiTheme.GOLD)
				"seen":
					draw_circle(Vector2(x, y + 1), 4.0, Color(UiTheme.TEAL, 0.8))


# =========================================================================== budowa
func _ready() -> void:
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	_root = Control.new()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.theme = UiTheme.theme()
	add_child(_root)
	_build_game_layer()
	_fade = ColorRect.new()                    # zaciemnienie: nad rozgrywką, pod kartami i menu
	_fade.color = Color(0, 0, 0, 0)
	_fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_fade)
	_build_dialogue()
	_build_station()
	_build_card()
	_build_codex()
	_build_pause()
	_build_menu()
	_load_sfx()

	Game.objective_changed.connect(_refresh_objective)
	Game.flags_changed.connect(_refresh_objective)
	Game.score_changed.connect(_refresh_scores)
	Game.objective_completed.connect(_on_objective_completed)
	Game.toast.connect(toast)
	_set_game_visible(false)


func _full(c: Control, margin := 0.0) -> void:
	c.set_anchors_preset(Control.PRESET_FULL_RECT)
	c.offset_left = margin
	c.offset_top = margin
	c.offset_right = -margin
	c.offset_bottom = -margin


func _papyrus(margin := 30) -> PanelContainer:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", UiTheme.papyrus_style(margin))
	var b := PapyrusBorder.new()
	b.margin = margin
	p.add_child(b)
	return p


func _build_game_layer() -> void:
	_game_layer = Control.new()
	_full(_game_layer)
	_game_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_game_layer)

	# cel misji (lewy górny róg)
	_obj_panel = PanelContainer.new()
	_obj_panel.add_theme_stylebox_override("panel", UiTheme.dark_box())
	_obj_panel.position = Vector2(24, 24)
	_obj_panel.custom_minimum_size = Vector2(410, 0)
	_obj_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var ov := VBoxContainer.new()
	ov.add_theme_constant_override("separation", 3)
	_obj_panel.add_child(ov)
	ov.add_child(UiTheme.label("CEL", 13, UiTheme.GOLD, UiTheme.title_font()))
	_obj_title = UiTheme.label("", 21, UiTheme.LIGHT, UiTheme.title_font(), true)
	_obj_title.custom_minimum_size.x = 380
	ov.add_child(_obj_title)
	_obj_text = UiTheme.label("", 17, Color(UiTheme.LIGHT, 0.86), null, true)
	_obj_text.custom_minimum_size.x = 380
	ov.add_child(_obj_text)
	_obj_side = VBoxContainer.new()
	ov.add_child(_obj_side)
	_game_layer.add_child(_obj_panel)

	# kompas (środek u góry)
	_compass = CompassBar.new()
	_compass.anchor_left = 0.5
	_compass.anchor_right = 0.5
	_compass.offset_left = -310
	_compass.offset_right = 310
	_compass.offset_top = 14
	_compass.offset_bottom = 76
	_game_layer.add_child(_compass)

	# punkty (prawy górny róg)
	_score_box = HBoxContainer.new()
	_score_box.add_theme_constant_override("separation", 10)
	_score_box.anchor_left = 1.0
	_score_box.anchor_right = 1.0
	_score_box.offset_left = -24
	_score_box.offset_right = -24
	_score_box.offset_top = 24
	_score_box.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_score_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_game_layer.add_child(_score_box)

	# komunikaty (pod punktami)
	_toasts = VBoxContainer.new()
	_toasts.add_theme_constant_override("separation", 8)
	_toasts.anchor_left = 1.0
	_toasts.anchor_right = 1.0
	_toasts.offset_left = -24
	_toasts.offset_right = -24
	_toasts.offset_top = 86
	_toasts.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_toasts.alignment = BoxContainer.ALIGNMENT_BEGIN
	_toasts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_game_layer.add_child(_toasts)

	# podpowiedź interakcji (dół, środek)
	_prompt = PanelContainer.new()
	_prompt.add_theme_stylebox_override("panel", UiTheme.dark_box(10, false))
	_prompt.anchor_left = 0.5
	_prompt.anchor_right = 0.5
	_prompt.anchor_top = 1.0
	_prompt.anchor_bottom = 1.0
	_prompt.offset_bottom = -150
	_prompt.offset_top = -150
	_prompt.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_prompt.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_prompt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var ph := HBoxContainer.new()
	ph.add_theme_constant_override("separation", 10)
	ph.add_child(UiTheme.keycap("E"))
	_prompt_label = UiTheme.label("", 20)
	ph.add_child(_prompt_label)
	_prompt.add_child(ph)
	_prompt.visible = false
	_game_layer.add_child(_prompt)

	# nazwa strefy (środek, górna 1/4)
	_zone_box = VBoxContainer.new()
	_zone_box.anchor_left = 0.5
	_zone_box.anchor_right = 0.5
	_zone_box.anchor_top = 0.2
	_zone_box.anchor_bottom = 0.2
	_zone_box.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_zone_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_zone_title = UiTheme.label("", 40, UiTheme.LIGHT, UiTheme.title_font())
	_zone_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_zone_title.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	_zone_title.add_theme_constant_override("outline_size", 12)
	_zone_sub = UiTheme.label("", 21, UiTheme.GOLD, UiTheme.italic_font())
	_zone_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_zone_sub.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	_zone_sub.add_theme_constant_override("outline_size", 9)
	_zone_box.add_child(_zone_title)
	_zone_box.add_child(_zone_sub)
	_zone_box.modulate.a = 0.0
	_game_layer.add_child(_zone_box)

	# skrócona ściąga sterowania (lewy dolny róg)
	_hint = UiTheme.label("WASD – ruch   ·   Shift – bieg   ·   mysz – kamera   ·   E – interakcja   ·   Tab – kodeks   ·   G – szlak   ·   P – tryb foto   ·   Esc – pauza", 15, Color(UiTheme.LIGHT, 0.8))
	_hint.anchor_top = 1.0
	_hint.anchor_bottom = 1.0
	_hint.offset_left = 24
	_hint.offset_top = -40
	_hint.offset_bottom = -16
	_hint.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.7))
	_hint.add_theme_constant_override("outline_size", 5)
	_game_layer.add_child(_hint)


func _build_dialogue() -> void:
	_dialogue = PanelContainer.new()
	var sb := UiTheme.dark_box(22, false)
	sb.bg_color = Color(0.055, 0.042, 0.03, 0.93)
	sb.border_width_top = 2
	sb.border_color = UiTheme.GOLD
	_dialogue.add_theme_stylebox_override("panel", sb)
	_dialogue.anchor_left = 0.13
	_dialogue.anchor_right = 0.87
	_dialogue.anchor_top = 1.0
	_dialogue.anchor_bottom = 1.0
	_dialogue.offset_bottom = -34
	_dialogue.offset_top = -34
	_dialogue.grow_vertical = Control.GROW_DIRECTION_BEGIN
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	_dialogue.add_child(v)
	_dlg_speaker = UiTheme.label("", 20, UiTheme.GOLD, UiTheme.title_font())
	v.add_child(_dlg_speaker)
	_dlg_text = UiTheme.label("", 22, UiTheme.LIGHT, null, true)
	_dlg_text.custom_minimum_size = Vector2(0, 92)
	v.add_child(_dlg_text)
	_dlg_choices = VBoxContainer.new()
	_dlg_choices.add_theme_constant_override("separation", 6)
	v.add_child(_dlg_choices)
	_dlg_hint = UiTheme.label("E / Spacja – dalej", 15, Color(UiTheme.LIGHT, 0.55))
	_dlg_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	v.add_child(_dlg_hint)
	_dialogue.visible = false
	_root.add_child(_dialogue)


func _build_station() -> void:
	_station = _papyrus(34)
	_station.anchor_left = 0.55
	_station.anchor_right = 1.0
	_station.anchor_top = 0.0
	_station.anchor_bottom = 1.0
	_station.offset_left = 0
	_station.offset_right = -26
	_station.offset_top = 26
	_station.offset_bottom = -26
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	_station.add_child(v)
	_st_kicker = UiTheme.label("", 14, UiTheme.OCHRE, UiTheme.title_font())
	v.add_child(_st_kicker)
	_st_title = UiTheme.label("", 30, UiTheme.INK, UiTheme.title_font(), true)
	v.add_child(_st_title)
	var line := ColorRect.new()
	line.color = Color(UiTheme.OCHRE, 0.7)
	line.custom_minimum_size = Vector2(0, 2)
	v.add_child(line)
	_st_scroll = ScrollContainer.new()
	_st_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_st_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(_st_scroll)
	_st_body = VBoxContainer.new()
	_st_body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_st_body.add_theme_constant_override("separation", 12)
	_st_scroll.add_child(_st_body)
	_st_buttons = HBoxContainer.new()
	_st_buttons.alignment = BoxContainer.ALIGNMENT_END
	_st_buttons.add_theme_constant_override("separation", 10)
	v.add_child(_st_buttons)
	_station.visible = false
	_root.add_child(_station)


func _build_card() -> void:
	_card = _papyrus(40)
	_card.anchor_left = 0.5
	_card.anchor_right = 0.5
	_card.anchor_top = 0.5
	_card.anchor_bottom = 0.5
	_card.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_card.grow_vertical = Control.GROW_DIRECTION_BOTH
	_card.custom_minimum_size = Vector2(860, 0)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	_card.add_child(v)
	_card_kicker = UiTheme.label("", 14, UiTheme.OCHRE, UiTheme.title_font())
	v.add_child(_card_kicker)
	_card_title = UiTheme.label("", 32, UiTheme.INK, UiTheme.title_font(), true)
	_card_title.custom_minimum_size.x = 780
	v.add_child(_card_title)
	var line := ColorRect.new()
	line.color = Color(UiTheme.OCHRE, 0.7)
	line.custom_minimum_size = Vector2(0, 2)
	v.add_child(line)
	_card_scroll = ScrollContainer.new()
	_card_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_card_scroll.custom_minimum_size = Vector2(780, 120)
	v.add_child(_card_scroll)
	_card_text = UiTheme.rich(21)
	_card_text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_card_scroll.add_child(_card_text)
	_card_buttons = HBoxContainer.new()
	_card_buttons.alignment = BoxContainer.ALIGNMENT_END
	_card_buttons.add_theme_constant_override("separation", 10)
	v.add_child(_card_buttons)
	_card.visible = false
	_root.add_child(_card)


func _build_codex() -> void:
	_codex = _papyrus(36)
	_full(_codex, 50)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	_codex.add_child(v)
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 12)
	v.add_child(top)
	var title := UiTheme.label("Kodeks", 34, UiTheme.INK, UiTheme.title_font())
	top.add_child(title)
	var sp := Control.new()
	sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(sp)
	_codex_tabs = HBoxContainer.new()
	_codex_tabs.add_theme_constant_override("separation", 6)
	top.add_child(_codex_tabs)
	var close := UiTheme.button("Zamknij  [Tab]", true)
	close.pressed.connect(close_codex)
	top.add_child(close)
	var line := ColorRect.new()
	line.color = Color(UiTheme.OCHRE, 0.7)
	line.custom_minimum_size = Vector2(0, 2)
	v.add_child(line)
	var h := HBoxContainer.new()
	h.size_flags_vertical = Control.SIZE_EXPAND_FILL
	h.add_theme_constant_override("separation", 24)
	v.add_child(h)
	var ls := ScrollContainer.new()
	ls.custom_minimum_size = Vector2(380, 0)
	ls.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	h.add_child(ls)
	_codex_list = VBoxContainer.new()
	_codex_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_codex_list.add_theme_constant_override("separation", 5)
	ls.add_child(_codex_list)
	var cs := ScrollContainer.new()
	cs.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	cs.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	h.add_child(cs)
	_codex_content = VBoxContainer.new()
	_codex_content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_codex_content.add_theme_constant_override("separation", 12)
	cs.add_child(_codex_content)
	_codex.visible = false
	_root.add_child(_codex)


func _build_pause() -> void:
	_pause = PanelContainer.new()
	_pause.add_theme_stylebox_override("panel", UiTheme.dark_box(30, false))
	_pause.anchor_left = 0.5
	_pause.anchor_right = 0.5
	_pause.anchor_top = 0.5
	_pause.anchor_bottom = 0.5
	_pause.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_pause.grow_vertical = Control.GROW_DIRECTION_BOTH
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	v.custom_minimum_size.x = 340
	_pause.add_child(v)
	var t := UiTheme.label("Pauza", 32, UiTheme.GOLD, UiTheme.title_font())
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(t)
	var defs := [
		["Wróć do gry", func(): _toggle_pause()],
		["Kodeks", func(): _toggle_pause(); open_codex()],
		["Sterowanie", func(): _toggle_pause(); _show_controls()],
		["Menu główne", func(): _toggle_pause(); menu_requested.emit()],
		["Wyjdź z gry", func(): quit_requested.emit()],
	]
	for d in defs:
		var b := UiTheme.button(d[0])
		b.pressed.connect(d[1])
		v.add_child(b)
	_pause.visible = false
	_root.add_child(_pause)


func _build_menu() -> void:
	_menu = Control.new()
	_full(_menu)
	var shade := ColorRect.new()
	shade.color = Color(0.04, 0.03, 0.02, 0.35)
	_full(shade)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_menu.add_child(shade)
	var panel := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.05, 0.038, 0.026, 0.9)
	sb.border_width_right = 2
	sb.border_color = UiTheme.GOLD_DIM
	sb.set_content_margin_all(44)
	panel.add_theme_stylebox_override("panel", sb)
	panel.anchor_bottom = 1.0
	panel.offset_right = 660
	_menu.add_child(panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	panel.add_child(v)
	v.add_child(UiTheme.label("SZLAKI HISTORII", 50, UiTheme.GOLD, UiTheme.title_font()))
	var sub := UiTheme.label("Scenariusze edukacyjne — zwiedzaj, rozmawiaj, poznawaj źródła.", 20, Color(UiTheme.LIGHT, 0.85), UiTheme.italic_font(), true)
	sub.custom_minimum_size.x = 560
	v.add_child(sub)
	var gap := Control.new()
	gap.custom_minimum_size.y = 14
	v.add_child(gap)
	var sc := ScrollContainer.new()
	sc.size_flags_vertical = Control.SIZE_EXPAND_FILL
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(sc)
	_menu_list = VBoxContainer.new()
	_menu_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_menu_list.add_theme_constant_override("separation", 14)
	sc.add_child(_menu_list)
	var quit := UiTheme.button("Wyjdź z gry")
	quit.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	quit.pressed.connect(func(): quit_requested.emit())
	v.add_child(quit)
	_menu.visible = false
	_root.add_child(_menu)


func _load_sfx() -> void:
	for n in ["click", "open", "discover", "complete", "wrong"]:
		var path := "res://assets/audio/%s.wav" % n
		if ResourceLoader.exists(path):
			var p := AudioStreamPlayer.new()
			p.stream = load(path)
			p.volume_db = -8.0
			add_child(p)
			_sfx[n] = p


func sfx(n: String) -> void:
	if _sfx.has(n):
		_sfx[n].play()


# =========================================================================== stan ogólny
func _set_game_visible(v: bool) -> void:
	_game_layer.visible = v and not photo_mode


func begin_game() -> void:
	in_game = true
	_menu.visible = false
	_set_game_visible(true)
	_refresh_objective()
	_refresh_scores()
	_hint.modulate.a = 1.0
	var tw := create_tween()
	tw.tween_interval(25.0)
	tw.tween_property(_hint, "modulate:a", 0.0, 3.0)


func end_game() -> void:
	in_game = false
	_set_game_visible(false)
	for c in [_dialogue, _station, _card, _codex, _pause]:
		c.visible = false
	Game.ui_lock = 0


func _open(c: Control) -> void:
	if not c.visible:
		c.visible = true
		Game.ui_lock += 1


func _close(c: Control) -> void:
	if c.visible:
		c.visible = false
		Game.ui_lock = maxi(0, Game.ui_lock - 1)


func fade(to_black: bool, duration := 0.5) -> void:
	var tw := create_tween()
	tw.tween_property(_fade, "color:a", 1.0 if to_black else 0.0, duration)
	await tw.finished


func _process(_delta: float) -> void:
	var want := Input.MOUSE_MODE_CAPTURED if (in_game and Game.ui_lock == 0) else Input.MOUSE_MODE_VISIBLE
	if Input.mouse_mode != want and DisplayServer.get_name() != "headless":
		Input.mouse_mode = want
	if not in_game or main == null or main.player == null:
		return
	_prompt.visible = Game.ui_lock == 0 and main.player.focus != null
	_zone_box.visible = Game.ui_lock == 0
	if _prompt.visible:
		_prompt_label.text = main.player.focus.get_prompt()
	# kompas
	var ppos: Vector3 = main.player.global_position
	_compass.heading = main.player.camera_heading()
	var markers: Array = []
	for st in main.stations:
		var d: Vector3 = st.global_position - ppos
		var dist := Vector2(d.x, d.z).length()
		if dist < 140.0:
			markers.append({"bearing": atan2(d.x, -d.z), "dist": dist, "kind": "seen" if Game.discovered.has(String(st.data["id"])) else "station"})
	var tp = main.objective_position()
	if tp != null:
		var d2: Vector3 = tp - ppos
		markers.append({"bearing": atan2(d2.x, -d2.z), "dist": Vector2(d2.x, d2.z).length(), "kind": "objective"})
	_compass.markers = markers
	_compass.queue_redraw()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		if _card.visible:
			return
		if _codex.visible:
			close_codex()
		elif _station.visible:
			close_station()
		elif _pause.visible or (in_game and Game.ui_lock == 0):
			_toggle_pause()
		get_viewport().set_input_as_handled()
	elif event.is_action_pressed("codex") and in_game:
		if _codex.visible:
			close_codex()
		elif Game.ui_lock == 0:
			open_codex()
		get_viewport().set_input_as_handled()
	elif event.is_action_pressed("photo_mode") and in_game and Game.ui_lock == 0:
		photo_mode = not photo_mode
		_set_game_visible(true)
		if not photo_mode:
			toast("Tryb foto wyłączony")
	elif event.is_action_pressed("toggle_guide") and in_game and Game.ui_lock == 0 and main:
		main.guide.enabled = not main.guide.enabled
		toast("Świetlisty szlak: %s" % ("włączony" if main.guide.enabled else "wyłączony"))
	elif _dialogue.visible:
		if Time.get_ticks_msec() - _dlg_opened_at < 200:
			return
		for i in 4:
			if event.is_action_pressed("choice_%d" % (i + 1)) and i < _dlg_visible_choices.size():
				_dlg_choose(i)
				get_viewport().set_input_as_handled()
				return
		if event.is_action_pressed("dialog_next") or (event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT):
			_dlg_advance()
			get_viewport().set_input_as_handled()
	elif _station.visible and event.is_action_pressed("interact"):
		if Time.get_ticks_msec() - _st_opened_at > 250:
			close_station()
			get_viewport().set_input_as_handled()
	elif _card.visible and event.is_action_pressed("dialog_next"):
		_card_next("")
		get_viewport().set_input_as_handled()


func _toggle_pause() -> void:
	if _pause.visible:
		_close(_pause)
	else:
		_open(_pause)
	sfx("click")


# =========================================================================== cele i punkty
func _refresh_objective() -> void:
	if not in_game:
		return
	var o := Game.current_objective()
	if Game.free_roam:
		_obj_title.text = "Zwiedzanie swobodne"
		_obj_text.text = "Odkrywaj stacje wiedzy we własnym tempie. Odkryto: %d / %d." % [Game.discovered.size(), Game.scenario.get("stations", []).size()]
	elif o.is_empty():
		_obj_title.text = "Misja zakończona"
		_obj_text.text = "Możesz dalej zwiedzać i odkrywać pozostałe stacje wiedzy."
	else:
		_obj_title.text = String(o.get("title", ""))
		_obj_text.text = String(o.get("text", ""))
	for c in _obj_side.get_children():
		c.queue_free()
	for so in Game.side_objectives():
		var l := UiTheme.label("◇  " + String(so.get("title", "")), 16, Color(UiTheme.GOLD, 0.9), null, true)
		l.custom_minimum_size.x = 380
		_obj_side.add_child(l)


func _refresh_scores() -> void:
	for c in _score_box.get_children():
		c.queue_free()
	for s in Game.scenario.get("scores", []):
		var p := PanelContainer.new()
		p.add_theme_stylebox_override("panel", UiTheme.dark_box(10, false))
		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 8)
		h.add_child(UiTheme.label(String(s.get("name", s["id"])).to_upper(), 13, UiTheme.GOLD, UiTheme.title_font()))
		var val := str(Game.score(s["id"]))
		if int(s.get("max", 0)) > 0:
			val += " / %d" % int(s["max"])
		h.add_child(UiTheme.label(val, 19, UiTheme.LIGHT, UiTheme.bold_font()))
		p.add_child(h)
		_score_box.add_child(p)
	_refresh_objective()


func _on_objective_completed(o: Dictionary) -> void:
	if o.get("silent", false):
		return
	toast(("Cel poboczny ukończony: " if o.get("optional", false) else "Cel ukończony: ") + String(o.get("title", "")), "good")
	sfx("complete")


func toast(text: String, kind := "info") -> void:
	var p := PanelContainer.new()
	var sb := UiTheme.dark_box(12)
	sb.border_color = {"good": Color(0.45, 0.8, 0.45), "knowledge": UiTheme.TEAL, "warn": Color(0.9, 0.5, 0.3)}.get(kind, UiTheme.GOLD)
	p.add_theme_stylebox_override("panel", sb)
	p.size_flags_horizontal = Control.SIZE_SHRINK_END
	var l := UiTheme.label(text, 18, UiTheme.LIGHT, null, true)
	l.custom_minimum_size.x = 330
	p.add_child(l)
	p.modulate.a = 0.0
	_toasts.add_child(p)
	var tw := p.create_tween()
	tw.tween_property(p, "modulate:a", 1.0, 0.25)
	tw.tween_interval(4.2)
	tw.tween_property(p, "modulate:a", 0.0, 0.6)
	tw.tween_callback(p.queue_free)


func show_zone(zone_name: String, subtitle: String) -> void:
	_zone_title.text = zone_name
	_zone_sub.text = subtitle
	if _zone_tween:
		_zone_tween.kill()
	_zone_tween = create_tween()
	_zone_tween.tween_property(_zone_box, "modulate:a", 1.0, 0.8)
	_zone_tween.tween_interval(3.2)
	_zone_tween.tween_property(_zone_box, "modulate:a", 0.0, 1.4)


# =========================================================================== dialogi
func start_dialogue(dialogue_id: String, npc: Npc = null) -> void:
	_dlg_def = Game.scenario.get("dialogues", {}).get(dialogue_id, {})
	if _dlg_def.is_empty():
		return
	_dlg_id = dialogue_id
	_dlg_npc = npc
	_dlg_opened_at = Time.get_ticks_msec()
	if npc:
		npc.in_dialogue = true
	_open(_dialogue)
	_dlg_show(String(_dlg_def["start"]))


func _dlg_show(node_id: String) -> void:
	var nodes: Dictionary = _dlg_def["nodes"]
	var guard := 0
	while guard < 20:                                  # węzły rozgałęziające (branch) bez tekstu
		guard += 1
		_dlg_node = nodes[node_id]
		Game.set_flags(_dlg_node.get("set", []))
		Game.add_scores(_dlg_node.get("score", {}))
		var jumped := false
		for br in _dlg_node.get("branch", []):
			if Game.check(br.get("if", [])) and nodes.has(br.get("next", "")):
				node_id = br["next"]
				jumped = true
				break
		if not jumped:
			break
	var speaker := String(_dlg_node.get("speaker", "npc"))
	var is_player := speaker == "player"
	var is_narrator := speaker == "narrator"
	if is_player:
		speaker = String(Game.scenario["player"].get("name", "Ty"))
	elif speaker == "npc":
		speaker = String(_dlg_npc.data.get("name", "")) if _dlg_npc else ""
	elif is_narrator:
		speaker = ""
	_dlg_speaker.text = speaker
	_dlg_speaker.visible = speaker != ""
	_dlg_text.add_theme_font_override("font", UiTheme.italic_font() if is_narrator else UiTheme.body_font())
	_dlg_text.text = String(_dlg_node.get("text", ""))
	if _dlg_npc:
		_dlg_npc.puppet.talking = not is_player and not is_narrator
	if main and main.player:
		main.player.puppet.talking = is_player
	for c in _dlg_choices.get_children():
		c.queue_free()
	_dlg_visible_choices.clear()
	for ch in _dlg_node.get("choices", []):
		if Game.check(ch.get("if", [])):
			_dlg_visible_choices.append(ch)
	for i in _dlg_visible_choices.size():
		var b := UiTheme.button("%d.  %s" % [i + 1, _dlg_visible_choices[i]["text"]], false, 20)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		b.pressed.connect(_dlg_choose.bind(i))
		_dlg_choices.add_child(b)
	_dlg_hint.visible = _dlg_visible_choices.is_empty()
	_dlg_hint.text = "E / Spacja – zakończ" if _dlg_node.get("end", false) else "E / Spacja – dalej"
	if _dlg_tween:
		_dlg_tween.kill()
	_dlg_text.visible_ratio = 0.0
	_dlg_tween = create_tween()
	_dlg_tween.tween_property(_dlg_text, "visible_ratio", 1.0, clampf(_dlg_text.text.length() / 90.0, 0.2, 2.5))


func _dlg_advance() -> void:
	if _dlg_text.visible_ratio < 1.0:
		if _dlg_tween:
			_dlg_tween.kill()
		_dlg_text.visible_ratio = 1.0
		return
	if not _dlg_visible_choices.is_empty():
		return
	sfx("click")
	if _dlg_node.has("next"):
		_dlg_show(String(_dlg_node["next"]))
	else:
		_dlg_end()


func _dlg_choose(i: int) -> void:
	if i >= _dlg_visible_choices.size():
		return
	var ch: Dictionary = _dlg_visible_choices[i]
	sfx("click")
	Game.set_flags(ch.get("set", []))
	Game.add_scores(ch.get("score", {}))
	if ch.has("next"):
		_dlg_show(String(ch["next"]))
	else:
		_dlg_end()


func _dlg_end() -> void:
	if _dlg_npc:
		_dlg_npc.in_dialogue = false
		_dlg_npc.puppet.talking = false
	if main and main.player:
		main.player.puppet.talking = false
	_close(_dialogue)
	var id := _dlg_id
	_dlg_id = ""
	dialogue_finished.emit(id)


func dialogue_open() -> bool:
	return _dialogue.visible


# =========================================================================== stacje wiedzy
func open_station(st: Station) -> void:
	_st_current = st
	_st_opened_at = Time.get_ticks_msec()
	var d := st.data
	var first := Game.discover_station(String(d["id"]))
	st.refresh()
	if first:
		toast("Nowe odkrycie w kodeksie  ·  +1 Wiedza", "knowledge")
		sfx("discover")
	else:
		sfx("open")
	_st_kicker.text = String(d.get("category", "Stacja wiedzy")).to_upper()
	_st_title.text = String(d.get("title", ""))
	_fill_station_body(_st_body, d)
	for c in _st_buttons.get_children():
		c.queue_free()
	if d.has("quiz") and not Game.quiz_done.has(String(d["id"])):
		var qb := UiTheme.button("Sprawdź się — pytanie", true)
		qb.pressed.connect(_show_quiz)
		_st_buttons.add_child(qb)
	var cb := UiTheme.button("Zamknij  [E]", true)
	cb.pressed.connect(close_station)
	_st_buttons.add_child(cb)
	_st_scroll.scroll_vertical = 0
	_open(_station)


func _fill_station_body(box: VBoxContainer, d: Dictionary) -> void:
	for c in box.get_children():
		c.queue_free()
	var text = d.get("text", "")
	var paragraphs: Array = text if typeof(text) == TYPE_ARRAY else [text]
	var r := UiTheme.rich(21)
	r.text = "\n\n".join(PackedStringArray(paragraphs))
	box.add_child(r)
	if d.has("fact"):
		var p := PanelContainer.new()
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(UiTheme.OCHRE, 0.12)
		sb.border_width_left = 4
		sb.border_color = UiTheme.OCHRE
		sb.set_content_margin_all(14)
		p.add_theme_stylebox_override("panel", sb)
		var fv := VBoxContainer.new()
		fv.add_child(UiTheme.label("CZY WIESZ, ŻE…", 13, UiTheme.OCHRE, UiTheme.title_font()))
		var fr := UiTheme.rich(20)
		fr.text = String(d["fact"])
		fv.add_child(fr)
		p.add_child(fv)
		box.add_child(p)
	if d.has("note"):
		var nr := UiTheme.rich(17, Color(UiTheme.INK, 0.8))
		nr.text = "[i]%s[/i]" % String(d["note"])
		box.add_child(nr)


func _show_quiz() -> void:
	var d := _st_current.data
	var q: Dictionary = d["quiz"]
	for c in _st_body.get_children():
		c.queue_free()
	for c in _st_buttons.get_children():
		c.queue_free()
	_st_kicker.text = "PYTANIE KONTROLNE"
	var qr := UiTheme.rich(23)
	qr.text = "[b]%s[/b]" % String(q["question"])
	_st_body.add_child(qr)
	var answers: Array = q["answers"]
	var buttons: Array = []
	var explain := UiTheme.rich(20)
	explain.visible = false
	for i in answers.size():
		var b := UiTheme.button("%s.  %s" % ["ABCD"[i], answers[i]], true, 20)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		buttons.append(b)
		_st_body.add_child(b)
		b.pressed.connect(func():
			var ok := i == int(q["correct"])
			Game.answer_quiz(String(d["id"]), ok)
			sfx("discover" if ok else "wrong")
			for j in buttons.size():
				buttons[j].disabled = true
				if j == int(q["correct"]):
					buttons[j].add_theme_stylebox_override("disabled", UiTheme._btn_box(UiTheme.GOOD, UiTheme.INK))
				elif j == i:
					buttons[j].add_theme_stylebox_override("disabled", UiTheme._btn_box(UiTheme.BAD, UiTheme.INK))
				buttons[j].add_theme_color_override("font_disabled_color", UiTheme.LIGHT)
			explain.text = ("[b]Dobrze![/b]  +1 Wiedza\n" if ok else "[b]Nie tym razem.[/b]\n") + String(q.get("explain", ""))
			explain.visible = true
			var back := UiTheme.button("Zamknij  [E]", true)
			back.pressed.connect(close_station)
			_st_buttons.add_child(back)
		)
	_st_body.add_child(explain)


func close_station() -> void:
	_close(_station)
	sfx("click")


func station_open() -> bool:
	return _station.visible


# =========================================================================== karty fabularne
func show_cards(cards: Array) -> String:
	## Pokazuje kolejne karty {kicker, title, text, buttons?: [{text, action}]}; zwraca akcję ostatniego przycisku.
	if cards.is_empty():
		return ""
	_cards = cards
	_card_i = 0
	_open(_card)
	_render_card()
	var action: String = await cards_closed
	_close(_card)
	return action


func _render_card() -> void:
	var c: Dictionary = _cards[_card_i]
	_card_kicker.text = String(c.get("kicker", "")).to_upper()
	_card_kicker.visible = _card_kicker.text != ""
	_card_title.text = String(c.get("title", ""))
	var text = c.get("text", "")
	_card_text.text = "\n\n".join(PackedStringArray(text if typeof(text) == TYPE_ARRAY else [text]))
	_card_scroll.scroll_vertical = 0
	var vh := get_viewport().get_visible_rect().size.y
	_card_scroll.custom_minimum_size.y = clampf(_card_text.get_content_height() + 8.0, 120.0, vh * 0.58)
	for b in _card_buttons.get_children():
		b.queue_free()
	if _cards.size() > 1:
		var cnt := UiTheme.label("%d / %d" % [_card_i + 1, _cards.size()], 16, Color(UiTheme.INK, 0.6))
		cnt.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_card_buttons.add_child(cnt)
	var last := _card_i == _cards.size() - 1
	var defs: Array = c.get("buttons", [])
	if defs.is_empty():
		defs = [{"text": String(c.get("button", "Zamknij" if last else "Dalej")) + "  [Spacja]", "action": ""}]
	for d in defs:
		var b := UiTheme.button(String(d["text"]), true)
		b.pressed.connect(_card_next.bind(String(d.get("action", ""))))
		_card_buttons.add_child(b)


func _card_next(action: String) -> void:
	sfx("click")
	if _card_i < _cards.size() - 1:
		_card_i += 1
		_render_card()
		# wysokość treści znana dopiero po ułożeniu — popraw w następnej klatce
		await get_tree().process_frame
		var vh := get_viewport().get_visible_rect().size.y
		_card_scroll.custom_minimum_size.y = clampf(_card_text.get_content_height() + 8.0, 120.0, vh * 0.58)
	else:
		var c: Dictionary = _cards[_card_i]
		if action == "" and c.has("buttons"):
			action = String(c["buttons"][0].get("action", ""))
		cards_closed.emit(action)


func _show_controls() -> void:
	show_cards([{"kicker": "Pomoc", "title": "Sterowanie", "text": [
		"[b]W, A, S, D[/b] / strzałki — ruch postaci\n[b]Shift[/b] — bieg\n[b]Mysz[/b] — obrót kamery, [b]kółko[/b] — przybliżenie\n[b]E[/b] — rozmowa, stacja wiedzy, przeprawa\n[b]Spacja / E[/b] — dalej w dialogu, [b]1–4[/b] — wybór odpowiedzi\n[b]Tab[/b] — kodeks (odkrycia, słowniczek, fakty a fikcja)\n[b]G[/b] — włącz / wyłącz świetlisty szlak do celu\n[b]P[/b] — tryb foto (ukrywa interfejs)\n[b]Esc[/b] — pauza",
		"Pad: lewa gałka — ruch, prawa — kamera, [b]A[/b] — interakcja, [b]Y[/b] — kodeks, [b]Start[/b] — pauza."]}])


# =========================================================================== kodeks
func open_codex(tab := "") -> void:
	if tab != "":
		_codex_tab = tab
	_render_codex()
	_open(_codex)
	sfx("open")


func close_codex() -> void:
	_close(_codex)
	sfx("click")


func _render_codex() -> void:
	for c in _codex_tabs.get_children():
		c.queue_free()
	var tabs := [["odkrycia", "Odkrycia"], ["slowniczek", "Słowniczek"], ["fakty", "Fakty a fikcja"], ["zrodla", "Źródła"]]
	for t in tabs:
		var b := UiTheme.button(t[1], true, 17)
		b.disabled = t[0] == _codex_tab
		b.pressed.connect(func(): _codex_tab = t[0]; _render_codex())
		_codex_tabs.add_child(b)
	for c in _codex_list.get_children():
		c.queue_free()
	for c in _codex_content.get_children():
		c.queue_free()
	match _codex_tab:
		"odkrycia":
			var stations: Array = Game.scenario.get("stations", [])
			_codex_list.add_child(UiTheme.label("Odkryto %d z %d stacji" % [Game.discovered.size(), stations.size()], 16, Color(UiTheme.INK, 0.7), UiTheme.italic_font()))
			var first_shown := false
			for s in stations:
				var known := Game.discovered.has(String(s["id"]))
				var b := UiTheme.button(String(s["title"]) if known else "— nieodkryte —", true, 17)
				b.alignment = HORIZONTAL_ALIGNMENT_LEFT
				b.clip_text = true
				b.disabled = not known
				b.pressed.connect(_codex_show_station.bind(s))
				_codex_list.add_child(b)
				if known and not first_shown:
					first_shown = true
					_codex_show_station(s)
			if not first_shown:
				_codex_text("Brak odkryć", "Podejdź do świetlistego znacznika w świecie gry i naciśnij [b]E[/b], aby otworzyć stację wiedzy. Każda odkryta stacja trafia do kodeksu.")
		"slowniczek":
			var parts: Array = []
			for g in Game.scenario.get("glossary", []):
				parts.append("[b]%s[/b] — %s" % [g.get("term", ""), g.get("text", "")])
			_codex_list.add_child(UiTheme.label("Pojęcia użyte w scenariuszu", 16, Color(UiTheme.INK, 0.7), UiTheme.italic_font(), true))
			_codex_text("Słowniczek", "\n\n".join(PackedStringArray(parts)))
		"fakty":
			var parts: Array = []
			for f in Game.scenario.get("facts_vs_fiction", []):
				parts.append("[b]%s[/b]  %s" % [String(f.get("label", "")).to_upper(), f.get("text", "")])
			_codex_list.add_child(UiTheme.label("Co w scenariuszu jest poświadczone źródłowo, a co dopowiedziane na potrzeby gry.", 16, Color(UiTheme.INK, 0.7), UiTheme.italic_font(), true))
			_codex_text("Fakty a fikcja", "\n\n".join(PackedStringArray(parts)))
		"zrodla":
			var parts: Array = []
			for s in Game.scenario.get("sources", []):
				parts.append("• " + String(s))
			_codex_list.add_child(UiTheme.label("Skąd pochodzą informacje", 16, Color(UiTheme.INK, 0.7), UiTheme.italic_font(), true))
			_codex_text("Źródła i zastrzeżenia", "\n".join(PackedStringArray(parts)))
	for c in _codex_list.get_children():
		if c is Label:
			c.custom_minimum_size.x = 360


func _codex_show_station(s: Dictionary) -> void:
	for c in _codex_content.get_children():
		c.queue_free()
	_codex_content.add_child(UiTheme.label(String(s.get("category", "")).to_upper(), 14, UiTheme.OCHRE, UiTheme.title_font()))
	var t := UiTheme.label(String(s.get("title", "")), 28, UiTheme.INK, UiTheme.title_font(), true)
	_codex_content.add_child(t)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 12)
	_codex_content.add_child(box)
	_fill_station_body(box, s)


func _codex_text(title: String, bbcode: String) -> void:
	for c in _codex_content.get_children():
		c.queue_free()
	_codex_content.add_child(UiTheme.label(title, 28, UiTheme.INK, UiTheme.title_font()))
	var r := UiTheme.rich(20)
	r.text = bbcode
	_codex_content.add_child(r)


# =========================================================================== menu główne
func show_menu(scenarios: Array) -> void:
	in_game = false
	_set_game_visible(false)
	for c in _menu_list.get_children():
		c.queue_free()
	if scenarios.is_empty():
		_menu_list.add_child(UiTheme.label("Brak scenariuszy w katalogu res://scenarios.", 19, UiTheme.LIGHT, null, true))
	for s in scenarios:
		var p := PanelContainer.new()
		p.add_theme_stylebox_override("panel", UiTheme.dark_box(18))
		var v := VBoxContainer.new()
		v.add_theme_constant_override("separation", 6)
		p.add_child(v)
		if String(s.get("era", "")) != "":
			v.add_child(UiTheme.label(String(s["era"]).to_upper(), 13, UiTheme.GOLD, UiTheme.title_font()))
		var t := UiTheme.label(String(s["title"]), 27, UiTheme.LIGHT, UiTheme.title_font(), true)
		t.custom_minimum_size.x = 500
		v.add_child(t)
		if String(s.get("subtitle", "")) != "":
			var st := UiTheme.label(String(s["subtitle"]), 18, UiTheme.GOLD, UiTheme.italic_font(), true)
			st.custom_minimum_size.x = 500
			v.add_child(st)
		if String(s.get("summary", "")) != "":
			var sm := UiTheme.label(String(s["summary"]), 18, Color(UiTheme.LIGHT, 0.85), null, true)
			sm.custom_minimum_size.x = 500
			v.add_child(sm)
		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 10)
		var b1 := UiTheme.button("Rozpocznij misję")
		b1.pressed.connect(func(): sfx("click"); start_requested.emit(String(s["path"]), false))
		h.add_child(b1)
		var b2 := UiTheme.button("Zwiedzanie swobodne")
		b2.pressed.connect(func(): sfx("click"); start_requested.emit(String(s["path"]), true))
		h.add_child(b2)
		v.add_child(h)
		_menu_list.add_child(p)
	_menu.visible = true


func hide_menu() -> void:
	_menu.visible = false


func show_errors(title: String, errors: Array) -> void:
	var lines: Array = []
	for e in errors:
		lines.append("• " + String(e))
	show_cards([{"kicker": "Błąd scenariusza", "title": title, "text": "\n".join(PackedStringArray(lines))}])
