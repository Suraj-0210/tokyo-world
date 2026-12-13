## Start screen (name + avatar), HUD, chat and touch controls, all built in code.
class_name UI
extends CanvasLayer

signal play_pressed(name: String, cfg: Dictionary)
signal chat_sent(text: String)
signal button(id: String)              # touch buttons: jump_on/jump_off, run, car, view, emote, look, rain, chat

var start: Control
var name_edit: LineEdit
var cfg := {"g": 0, "skin": 1, "hair": 0, "top": 2, "bot": 1, "shoe": 0}
var cfg_labels := {}
var hud: Control
var info: Label
var online: Label
var prompt: Label
var speed: Label
var log_box: RichTextLabel
var chat_edit: LineEdit
var toast: Label
var toast_t := 0.0
var touch := false
var stick_center := Vector2.ZERO
var stick_id := -1
var look_id := -1
var look_last := Vector2.ZERO
var move := Vector2.ZERO
var look_delta := Vector2.ZERO
var knob: Panel
var stick_base: Panel

func _ready() -> void:
	touch = DisplayServer.is_touchscreen_available()
	_load()
	_build_start(); _build_hud()

func _style(bg: Color, r := 14) -> StyleBoxFlat:
	var s := StyleBoxFlat.new(); s.bg_color = bg; s.set_corner_radius_all(r); s.content_margin_left = 12; s.content_margin_right = 12
	s.content_margin_top = 8; s.content_margin_bottom = 8; return s

func _label(t: String, size := 18, col := Color.WHITE) -> Label:
	var l := Label.new(); l.text = t; l.add_theme_font_size_override("font_size", size); l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8)); l.add_theme_constant_override("outline_size", 6); return l

func _button(t: String, cb: Callable, size := 18) -> Button:
	var b := Button.new(); b.text = t; b.add_theme_font_size_override("font_size", size); b.pressed.connect(cb)
	b.add_theme_stylebox_override("normal", _style(Color(1, 1, 1, 0.14))); b.add_theme_stylebox_override("hover", _style(Color(1, 1, 1, 0.24)))
	b.add_theme_stylebox_override("pressed", _style(Color(0.3, 0.6, 1, 0.5))); b.focus_mode = Control.FOCUS_NONE
	return b

func _build_start() -> void:
	start = PanelContainer.new(); start.set_anchors_preset(Control.PRESET_FULL_RECT)
	start.add_theme_stylebox_override("panel", _style(Color(0.03, 0.05, 0.09, 0.72), 0))
	add_child(start)
	var c := CenterContainer.new(); start.add_child(c)
	var v := VBoxContainer.new(); v.add_theme_constant_override("separation", 12); v.custom_minimum_size.x = 520; c.add_child(v)
	var title := _label("TOKYO · 中央通り", 44); title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; v.add_child(title)
	var sub := _label("A Tokyo avenue to explore with friends: walk, drive a taxi, chat.", 17, Color(0.85, 0.9, 1)); sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; sub.autowrap_mode = TextServer.AUTOWRAP_WORD; v.add_child(sub)
	name_edit = LineEdit.new(); name_edit.placeholder_text = "Your name"; name_edit.max_length = 16; name_edit.text = cfg.get("name", "")
	name_edit.add_theme_font_size_override("font_size", 22); name_edit.alignment = HORIZONTAL_ALIGNMENT_CENTER; v.add_child(name_edit)
	var grid := GridContainer.new(); grid.columns = 2; grid.add_theme_constant_override("h_separation", 10); grid.add_theme_constant_override("v_separation", 8); v.add_child(grid)
	for row in [["g", "Body"], ["skin", "Skin"], ["hair", "Hair"], ["top", "Top"], ["bot", "Trousers"], ["shoe", "Shoes"]]:
		var key: String = row[0]
		grid.add_child(_label(row[1], 18))
		var h := HBoxContainer.new(); h.add_theme_constant_override("separation", 8)
		h.add_child(_button("‹", func(): _cycle(key, -1)))
		var val := _label("", 18); val.custom_minimum_size.x = 160; val.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; h.add_child(val); cfg_labels[key] = val
		h.add_child(_button("›", func(): _cycle(key, 1)))
		grid.add_child(h)
	_refresh_cfg()
	var gh := HBoxContainer.new(); gh.alignment = BoxContainer.ALIGNMENT_CENTER; gh.add_theme_constant_override("separation", 8)
	gh.add_child(_label("Graphics", 18))
	gfx_btn = _button("", _next_gfx, 18); gfx_btn.custom_minimum_size.x = 160; gh.add_child(gfx_btn); v.add_child(gh)
	set_gfx(str(cfg.get("gfx", "Auto")))
	var play := _button("  ▶  Play  ", _on_play, 26); play.add_theme_stylebox_override("normal", _style(Color(0.2, 0.55, 1, 0.85))); v.add_child(play)
	var help := _label("Desktop: WASD move · Shift run · Space jump · mouse look (click to lock) · E get in / out of a car · V camera\n1-4 emotes (wave, cheer, dance, sit) · T time of day · R rain · H horn · L lights · Enter chat · G graphics · F3 fps\nPhone: left thumb moves, drag the right side to look, buttons on the right", 14, Color(0.8, 0.85, 0.95))
	help.autowrap_mode = TextServer.AUTOWRAP_WORD; help.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; v.add_child(help)

var gfx_btn: Button
func _next_gfx() -> void:
	var order := ["Auto", "Low", "Medium", "High"]
	set_gfx(order[(order.find(str(cfg.get("gfx", "Auto"))) + 1) % order.size()])

func set_gfx(g: String) -> void:
	cfg["gfx"] = g
	if gfx_btn: gfx_btn.text = g + ("  (phone: Low, computer: Medium)" if g == "Auto" else "")
	_save()

func _cycle(key: String, d: int) -> void:
	var n := {"g": 2, "skin": Avatar.SKIN.size(), "hair": Avatar.HAIR.size(), "top": Avatar.CLOTH.size(), "bot": Avatar.CLOTH.size(), "shoe": 3}[key] as int
	cfg[key] = (int(cfg.get(key, 0)) + d + n) % n; _refresh_cfg()

func _refresh_cfg() -> void:
	var names := {"g": ["Male", "Female"], "shoe": ["Black", "White", "Brown"]}
	for k in cfg_labels:
		var l: Label = cfg_labels[k]
		if names.has(k): l.text = names[k][int(cfg[k])]; l.remove_theme_color_override("font_color")
		else:
			l.text = "■■■■"
			var pal: Array = {"skin": Avatar.SKIN, "hair": Avatar.HAIR, "top": Avatar.CLOTH, "bot": Avatar.CLOTH}[k]
			l.add_theme_color_override("font_color", pal[int(cfg[k]) % pal.size()])

func _on_play() -> void:
	var nm := name_edit.text.strip_edges().substr(0, 16)
	if nm == "": nm = "Player%d" % (randi() % 900 + 100)
	cfg["name"] = nm; _save()
	start.visible = false; hud.visible = true
	var c := cfg.duplicate(); c.erase("name")
	play_pressed.emit(nm, c)

func _save() -> void:
	var f := ConfigFile.new()
	for k in cfg:
		f.set_value("avatar", k, cfg[k])
	f.save("user://player.cfg")

func _load() -> void:
	var f := ConfigFile.new()
	if f.load("user://player.cfg") == OK:
		for k in f.get_section_keys("avatar"):
			cfg[k] = f.get_value("avatar", k)

func _build_hud() -> void:
	hud = Control.new(); hud.set_anchors_preset(Control.PRESET_FULL_RECT); hud.mouse_filter = Control.MOUSE_FILTER_IGNORE; hud.visible = false; add_child(hud)
	info = _label("", 15); info.position = Vector2(16, 12); hud.add_child(info)
	online = _label("", 16); online.set_anchors_preset(Control.PRESET_TOP_RIGHT); online.position = Vector2(-260, 12); online.size = Vector2(244, 30)
	online.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT; hud.add_child(online)
	prompt = _label("", 22); prompt.set_anchors_preset(Control.PRESET_CENTER); prompt.position = Vector2(-300, 70); prompt.size = Vector2(600, 40)
	prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; hud.add_child(prompt)
	speed = _label("", 26); speed.set_anchors_preset(Control.PRESET_CENTER_BOTTOM); speed.position = Vector2(-150, -70); speed.size = Vector2(300, 40)
	speed.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; hud.add_child(speed)
	toast = _label("", 20, Color(1, 0.95, 0.8)); toast.set_anchors_preset(Control.PRESET_CENTER_TOP); toast.position = Vector2(-400, 60); toast.size = Vector2(800, 40)
	toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; hud.add_child(toast)
	log_box = RichTextLabel.new(); log_box.set_anchors_preset(Control.PRESET_BOTTOM_LEFT); log_box.position = Vector2(14, -250); log_box.size = Vector2(440, 190)
	log_box.scroll_following = true; log_box.bbcode_enabled = true; log_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	log_box.add_theme_font_size_override("normal_font_size", 16); log_box.add_theme_color_override("font_outline_color", Color(0, 0, 0)); log_box.add_theme_constant_override("outline_size", 5)
	hud.add_child(log_box)
	chat_edit = LineEdit.new(); chat_edit.set_anchors_preset(Control.PRESET_BOTTOM_LEFT); chat_edit.position = Vector2(14, -54); chat_edit.size = Vector2(440, 40)
	chat_edit.placeholder_text = "Say something... (Enter to send, Esc to close)"; chat_edit.visible = false; chat_edit.max_length = 200
	chat_edit.text_submitted.connect(_on_chat_submit)
	hud.add_child(chat_edit)
	if touch: _build_touch()

func _build_touch() -> void:
	stick_base = Panel.new(); stick_base.size = Vector2(150, 150); stick_base.add_theme_stylebox_override("panel", _style(Color(1, 1, 1, 0.12), 75)); stick_base.visible = false
	stick_base.mouse_filter = Control.MOUSE_FILTER_IGNORE; hud.add_child(stick_base)
	knob = Panel.new(); knob.size = Vector2(64, 64); knob.add_theme_stylebox_override("panel", _style(Color(1, 1, 1, 0.4), 32)); knob.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stick_base.add_child(knob)
	var col := VBoxContainer.new(); col.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT); col.position = Vector2(-120, -430); col.add_theme_constant_override("separation", 10); hud.add_child(col)
	for b in [["Jump", "jump"], ["Run", "run"], ["Car", "car"], ["Cam", "view"], ["Wave", "emote"], ["Chat", "chat"]]:
		var id: String = b[1]
		var btn := _button(b[0], func(): pass, 20); btn.custom_minimum_size = Vector2(100, 56)
		if id == "jump":
			btn.button_down.connect(func(): button.emit("jump_on")); btn.button_up.connect(func(): button.emit("jump_off"))
		else: btn.pressed.connect(func(): button.emit(id))
		col.add_child(btn)

func _on_chat_submit(t: String) -> void:
	if t.strip_edges() != "":
		chat_sent.emit(t.strip_edges())
	close_chat()

func open_chat() -> void:
	chat_edit.visible = true; chat_edit.grab_focus(); Input.mouse_mode = Input.MOUSE_MODE_VISIBLE

func close_chat() -> void:
	chat_edit.text = ""; chat_edit.release_focus(); chat_edit.visible = false

func chat_open() -> bool: return chat_edit.visible

func add_chat(n: String, text: String) -> void:
	var safe := text.replace("[", "(").replace("]", ")")
	if n == "": log_box.append_text("[color=#9ab]%s[/color]\n" % safe)
	else: log_box.append_text("[b][color=#8cf]%s:[/color][/b] %s\n" % [n.replace("[", "("), safe])

func show_toast(t: String, secs := 3.5) -> void: toast.text = t; toast_t = secs

func _process(dt: float) -> void:
	if toast_t > 0.0:
		toast_t -= dt
		if toast_t <= 0.0: toast.text = ""

func _input(e: InputEvent) -> void:
	if not touch or not hud.visible: return
	var w := get_viewport().get_visible_rect().size.x
	if e is InputEventScreenTouch:
		if e.pressed:
			if e.position.x < w * 0.42 and stick_id < 0:
				stick_id = e.index; stick_center = e.position; stick_base.visible = true
				stick_base.position = e.position - stick_base.size / 2; knob.position = stick_base.size / 2 - knob.size / 2
			elif e.position.x > w * 0.42 and e.position.x < w - 140 and look_id < 0:
				look_id = e.index; look_last = e.position
		else:
			if e.index == stick_id: stick_id = -1; move = Vector2.ZERO; stick_base.visible = false
			if e.index == look_id: look_id = -1
	elif e is InputEventScreenDrag:
		if e.index == stick_id:
			var d: Vector2 = (e.position - stick_center) / 60.0
			if d.length() > 1.0: d = d.normalized()
			move = Vector2(d.x, -d.y); knob.position = stick_base.size / 2 - knob.size / 2 + d * 45.0
		elif e.index == look_id:
			look_delta += (e.position - look_last) * 2.2; look_last = e.position
