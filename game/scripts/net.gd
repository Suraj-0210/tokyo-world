## Multiplayer over a WebSocket to server/server.js: join, positions 10 times a second, chat, avatar changes.
## Other players are shown as avatars (or in their car) and smoothed between updates.
class_name Net
extends Node

signal chat_received(name: String, text: String)
signal online_changed(count: int)
signal status(text: String)

var ws := WebSocketPeer.new()
var url := ""
var my_id := ""
var others := {}            # id -> {node, avatar, car_node, tx, tz, ty, tr, em, car}
var world: Node3D
var player: Player
var me := {}
var send_t := 0.0
var connected := false
var retry := 0.0

func start(w: Node3D, p: Player, name: String, cfg: Dictionary) -> void:
	world = w; player = p; me = {"name": name, "avatar": cfg}
	if OS.has_feature("web"):
		var proto := str(JavaScriptBridge.eval("location.protocol"))
		var host := str(JavaScriptBridge.eval("location.host"))
		url = ("wss://" if proto == "https:" else "ws://") + host + "/ws"
	else:
		url = OS.get_environment("WORLD_SERVER") if OS.get_environment("WORLD_SERVER") != "" else "ws://localhost:3000/ws"
	_connect()

func _connect() -> void:
	ws = WebSocketPeer.new()
	ws.connect_to_url(url)
	status.emit("Connecting...")

func send(msg: Dictionary) -> void:
	if ws.get_ready_state() == WebSocketPeer.STATE_OPEN: ws.send_text(JSON.stringify(msg))

func chat(text: String) -> void: send({"t": "chat", "text": text.substr(0, 200)})
func set_avatar(cfg: Dictionary) -> void: me.avatar = cfg; send({"t": "avatar", "avatar": cfg})

func _process(dt: float) -> void:
	ws.poll()
	var st := ws.get_ready_state()
	if st == WebSocketPeer.STATE_OPEN:
		if not connected:
			connected = true
			send({"t": "join", "name": me.name, "avatar": me.avatar, "world": "tokyo"})
			status.emit("Online")
		while ws.get_available_packet_count() > 0:
			_on_msg(ws.get_packet().get_string_from_utf8())
		send_t -= dt
		if send_t <= 0.0 and player:
			send_t = 0.1
			var p := player.car.global_position if player.car else player.global_position
			var ry := player.car.global_rotation.y if player.car else player.avatar.global_rotation.y
			send({"t": "move", "x": snapped(p.x, 0.01), "y": snapped(p.y, 0.01), "z": snapped(p.z, 0.01), "ry": snapped(ry, 0.01),
				"em": player.emote, "car": player.car.kind if player.car else "", "pc": player.car.get_meta("paint", 0) if player.car else 0})
	elif st == WebSocketPeer.STATE_CLOSED:
		if connected:
			connected = false; status.emit("Disconnected, retrying..."); _clear()
		retry -= dt
		if retry <= 0.0: retry = 3.0; _connect()
	_smooth(dt)

func _clear() -> void:
	for id in others.keys(): _remove(id)
	online_changed.emit(1)

func _on_msg(s: String) -> void:
	var m = JSON.parse_string(s)
	if typeof(m) != TYPE_DICTIONARY: return
	match m.get("t", ""):
		"init":
			my_id = m.id
			for p in m.players:
				if p.id != my_id:
					_add(p)
			online_changed.emit(others.size() + 1)
		"joined":
			_add(m.p); chat_received.emit("", "%s joined" % m.p.name); online_changed.emit(others.size() + 1)
		"left":
			if others.has(m.id): chat_received.emit("", "%s left" % others[m.id].name)
			_remove(m.id); online_changed.emit(others.size() + 1)
		"move":
			var o = others.get(m.id)
			if o:
				o.tx = m.x; o.ty = m.y; o.tz = m.z; o.tr = m.ry; o.em = m.get("em", ""); o.seen = true
				var ck: String = m.get("car", "")
				if ck != o.car: _set_car(o, ck, int(m.get("pc", 0)))
		"avatar":
			var o2 = others.get(m.id)
			if o2:
				o2.avatar.queue_free(); o2.avatar = Avatar.new().setup(m.avatar); o2.node.add_child(o2.avatar)
		"chat":
			chat_received.emit(m.name, m.text)

func _add(p: Dictionary) -> void:
	if others.has(p.id): return
	var node := Node3D.new(); world.add_child(node)
	var av := Avatar.new().setup(p.get("avatar", {})); node.add_child(av)
	var label := Label3D.new(); label.text = p.name; label.position.y = 2.15; label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.font_size = 42; label.outline_size = 10; label.no_depth_test = false; label.pixel_size = 0.006; node.add_child(label)
	node.visible = p.has("x")
	node.position = Vector3(p.get("x", 0), p.get("y", 0), p.get("z", 0))
	others[p.id] = {"name": p.name, "node": node, "avatar": av, "car_node": null, "car": "", "tx": node.position.x, "ty": node.position.y,
		"tz": node.position.z, "tr": p.get("ry", 0.0), "em": "", "seen": p.has("x")}

func _set_car(o: Dictionary, kind: String, paint: int) -> void:
	if o.car_node: o.car_node.queue_free(); o.car_node = null
	o.car = kind
	if kind != "":
		var m: Node3D = Car.MODELS[kind].instantiate(); o.node.add_child(m); o.car_node = m
	o.avatar.visible = kind == ""

func _remove(id: String) -> void:
	var o = others.get(id)
	if o: o.node.queue_free(); others.erase(id)

func _smooth(dt: float) -> void:
	var k := 1.0 - exp(-12.0 * dt)
	for o in others.values():
		var n: Node3D = o.node
		if not o.seen: continue
		n.visible = true
		var before := n.position
		n.position = n.position.lerp(Vector3(o.tx, o.ty, o.tz), k)
		if o.car_node: (o.car_node as Node3D).rotation.y = lerp_angle((o.car_node as Node3D).rotation.y, o.tr, k)
		else: o.avatar.rotation.y = lerp_angle(o.avatar.rotation.y, o.tr, k)
		var sp: float = Vector2(n.position.x - before.x, n.position.z - before.z).length() / maxf(dt, 0.001)
		if not o.car_node: o.avatar.animate(dt, sp, o.em)
