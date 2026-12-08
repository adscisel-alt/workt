class_name UiTheme
extends RefCounted
## Wspólny wygląd interfejsu: kroje pisma, kolory, style paneli i przycisków.

const GOLD := Color(0.89, 0.71, 0.35)
const GOLD_DIM := Color(0.62, 0.50, 0.28)
const INK := Color(0.23, 0.14, 0.07)
const OCHRE := Color(0.54, 0.18, 0.09)
const LIGHT := Color(0.96, 0.92, 0.82)
const DARK := Color(0.065, 0.05, 0.035, 0.86)
const TEAL := Color(0.45, 0.75, 0.80)
const GOOD := Color(0.20, 0.50, 0.24)
const BAD := Color(0.62, 0.16, 0.10)

const FONT_DIR := "res://assets/fonts/"

static var _fonts: Dictionary = {}
static var _theme: Theme


static func _font(base: String, ext: String) -> Font:
	if _fonts.has(base):
		return _fonts[base]
	var f: Font = null
	if ResourceLoader.exists(FONT_DIR + base):
		var ff: FontFile = load(FONT_DIR + base)
		if ResourceLoader.exists(FONT_DIR + ext):
			ff.fallbacks = [load(FONT_DIR + ext)]
		f = ff
	else:
		f = ThemeDB.fallback_font
	_fonts[base] = f
	return f


static func title_font() -> Font:
	return _font("cinzel-latin-600-normal.woff2", "cinzel-latin-ext-600-normal.woff2")


static func body_font() -> Font:
	return _font("alegreya-latin-400-normal.woff2", "alegreya-latin-ext-400-normal.woff2")


static func bold_font() -> Font:
	return _font("alegreya-latin-700-normal.woff2", "alegreya-latin-ext-700-normal.woff2")


static func italic_font() -> Font:
	return _font("alegreya-latin-400-italic.woff2", "alegreya-latin-ext-400-italic.woff2")


static func theme() -> Theme:
	if _theme:
		return _theme
	var t := Theme.new()
	t.default_font = body_font()
	t.default_font_size = 19
	_theme = t
	return t


static func label(text: String, size := 19, color := LIGHT, font: Font = null, wrap := false) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	if font:
		l.add_theme_font_override("font", font)
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l


static func rich(size := 20, color := INK) -> RichTextLabel:
	var r := RichTextLabel.new()
	r.bbcode_enabled = true
	r.fit_content = true
	r.scroll_active = false
	r.add_theme_font_override("normal_font", body_font())
	r.add_theme_font_override("bold_font", bold_font())
	r.add_theme_font_override("italics_font", italic_font())
	for k in ["normal_font_size", "bold_font_size", "italics_font_size"]:
		r.add_theme_font_size_override(k, size)
	r.add_theme_color_override("default_color", color)
	r.add_theme_constant_override("line_separation", 3)
	return r


static func dark_box(margin := 14, accent := true) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = DARK
	sb.set_corner_radius_all(3)
	sb.set_content_margin_all(margin)
	if accent:
		sb.border_width_left = 3
		sb.border_color = GOLD
	return sb


static func papyrus_style(margin := 30) -> StyleBoxTexture:
	var sb := StyleBoxTexture.new()
	sb.texture = load("res://assets/textures/ui_papyrus.jpg")
	sb.axis_stretch_horizontal = StyleBoxTexture.AXIS_STRETCH_MODE_TILE
	sb.axis_stretch_vertical = StyleBoxTexture.AXIS_STRETCH_MODE_TILE
	sb.set_content_margin_all(margin)
	return sb


static func _btn_box(bg: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(3)
	sb.content_margin_left = 18
	sb.content_margin_right = 18
	sb.content_margin_top = 9
	sb.content_margin_bottom = 9
	return sb


static func button(text: String, on_papyrus := false, size := 19) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", bold_font())
	b.add_theme_font_size_override("font_size", size)
	if on_papyrus:
		b.add_theme_stylebox_override("normal", _btn_box(Color(INK, 0.9), INK))
		b.add_theme_stylebox_override("hover", _btn_box(OCHRE, INK))
		b.add_theme_stylebox_override("pressed", _btn_box(OCHRE.darkened(0.2), INK))
		b.add_theme_stylebox_override("disabled", _btn_box(Color(INK, 0.35), Color(INK, 0.3)))
	else:
		b.add_theme_stylebox_override("normal", _btn_box(Color(0.12, 0.09, 0.06, 0.92), GOLD_DIM))
		b.add_theme_stylebox_override("hover", _btn_box(Color(0.28, 0.20, 0.10, 0.95), GOLD))
		b.add_theme_stylebox_override("pressed", _btn_box(Color(0.38, 0.27, 0.12, 0.95), GOLD))
		b.add_theme_stylebox_override("disabled", _btn_box(Color(0.1, 0.08, 0.06, 0.6), Color(GOLD_DIM, 0.4)))
	for k in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
		b.add_theme_color_override(k, LIGHT)
	b.add_theme_color_override("font_disabled_color", Color(LIGHT, 0.5))
	return b


static func keycap(text: String) -> PanelContainer:
	var p := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.95, 0.9, 0.78)
	sb.set_corner_radius_all(4)
	sb.border_color = Color(0.4, 0.3, 0.15)
	sb.border_width_bottom = 3
	sb.content_margin_left = 9
	sb.content_margin_right = 9
	sb.content_margin_top = 1
	sb.content_margin_bottom = 2
	p.add_theme_stylebox_override("panel", sb)
	p.add_child(label(text, 18, INK, bold_font()))
	return p
