## Street traffic: cars driving on the left (as in Japan) in two lanes each way, keeping their distance, stopping for
## people and for red lights at the crossing. Plus cars streaming across the expressway overhead.
## They are AnimatableBody3D, so the player's physics car bumps into them properly.
class_name Traffic
extends Node3D

const CYCLE := 26.0           # traffic-light cycle (s): avenue green 0-13, amber 13-16, red 16-26
const STOP_N := 16.0          # northbound (moving -z) stop line
const STOP_S := -16.0         # southbound (moving +z) stop line
const LANES := [[-2.0, -1], [-5.6, -1], [2.0, 1], [5.6, 1]]   # x, direction of travel along z
const END := 240.0

var cars := []                # {node, lane, z, v, vmax}
var high := []                # expressway cars
var rng := RandomNumberGenerator.new()
var player: Player
var sig_mat: StandardMaterial3D
var walk_mat: StandardMaterial3D
var chirp: AudioStreamPlayer3D

func setup(p: Player, count: int, street: Node) -> Traffic:
	player = p; rng.seed = 42
	for i in count:
		var lane: int = i % LANES.size()
		var z := rng.randf_range(-END, END)
		_spawn(lane, z)
	for i in 10:
		var n := _model(["taxi", "kei_van"][i % 2], i, false)
		var dirx := 1 if i % 2 == 0 else -1
		n.position = Vector3(rng.randf_range(-120, 120), 12.4, -205 + (-3.5 if dirx > 0 else 3.5))
		n.rotation.y = PI / 2 * dirx
		add_child(n); high.append({"node": n, "dir": dirx, "v": rng.randf_range(16, 24)})
	# the green signal lamps in the street model share one material: we recolour it with the light phase
	sig_mat = _find_mat(street, "sig_green"); walk_mat = _find_mat(street, "sig_walk")
	chirp = AudioStreamPlayer3D.new(); chirp.stream = Sfx.crossing(); chirp.position = Vector3(0, 3, 0); chirp.unit_size = 14; chirp.volume_db = -6; add_child(chirp)
	return self

func _find_mat(n: Node, nm: String) -> StandardMaterial3D:
	if n is MeshInstance3D and n.mesh:
		for s in n.mesh.get_surface_count():
			var m = n.mesh.surface_get_material(s)
			if m and m.resource_name == nm: return m
	for c in n.get_children():
		var r := _find_mat(c, nm)
		if r: return r
	return null

func _model(kind: String, seed: int, solid: bool) -> Node3D:
	var root: Node3D = AnimatableBody3D.new() if solid else Node3D.new()
	if solid:
		(root as AnimatableBody3D).sync_to_physics = false
		var cs := CollisionShape3D.new(); var bs := BoxShape3D.new()
		bs.size = Vector3(1.7, 1.3, 4.6 if kind == "taxi" else 3.4); cs.shape = bs; cs.position.y = 0.95; root.add_child(cs)
	var m: Node3D = Car.MODELS[kind].instantiate(); root.add_child(m)
	for gi in m.find_children("*", "GeometryInstance3D", true, false):
		(gi as GeometryInstance3D).visibility_range_end = 220.0
		if String(gi.name).begins_with("wheel"): (gi as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for mi in m.find_children("*", "MeshInstance3D", true, false):
		if mi.name == "body":
			for s in mi.mesh.get_surface_count():
				var mat: Material = mi.mesh.surface_get_material(s)
				if mat and mat.resource_name == "paint":
					var p: StandardMaterial3D = (mat as StandardMaterial3D).duplicate(); p.albedo_color = Car.PAINT[seed % Car.PAINT.size()]; p.metallic = 0.25; p.roughness = 0.3
					mi.set_surface_override_material(s, p)
	return root

func _spawn(lane: int, z: float) -> void:
	var kind := "taxi" if rng.randf() < 0.55 else "kei_van"
	var n := _model(kind, cars.size() * 3 + 1, true)
	add_child(n)
	var vmax := rng.randf_range(9.0, 13.5)
	cars.append({"node": n, "lane": lane, "z": z, "v": vmax, "vmax": vmax, "len": 4.6 if kind == "taxi" else 3.4})

func phase(t: float) -> String:
	var c := fmod(t, CYCLE)
	return "g" if c < 13.0 else ("a" if c < 16.0 else "r")

func _physics_process(dt: float) -> void:
	var t := Time.get_ticks_msec() / 1000.0
	var ph := phase(t)
	if sig_mat:
		var col := Color(0.1, 1, 0.7) if ph == "g" else (Color(1, 0.75, 0.1) if ph == "a" else Color(1, 0.12, 0.08))
		sig_mat.emission = col; sig_mat.albedo_color = col
	if walk_mat:
		var walk := ph == "r" and fmod(t, CYCLE) < 24.0
		walk_mat.emission = Color(0.4, 0.75, 1) if walk else Color(1, 0.2, 0.15)
		if walk and not chirp.playing and fmod(t, 1.6) < 0.05: chirp.play()
	var ppos := player.global_position
	var pcar := player.car
	for c in cars:
		var lane: Array = LANES[c.lane]
		var dir: int = lane[1]
		var vt: float = c.vmax
		# keep distance to the car ahead in the same lane
		for o in cars:
			if o == c or o.lane != c.lane: continue
			var gap: float = (o.z - c.z) * dir - (o.len + c.len) / 2.0
			if gap > -0.5 and gap < 30.0: vt = minf(vt, maxf(0.0, (gap - 3.0) * 0.8))
		# people and the player's car in the lane ahead
		var px := pcar.global_position.x if pcar else ppos.x
		var pz := pcar.global_position.z if pcar else ppos.z
		if abs(px - lane[0]) < 2.2:
			var g2: float = (pz - c.z) * dir - c.len / 2.0 - 1.0
			if g2 > -1.0 and g2 < 25.0: vt = minf(vt, maxf(0.0, (g2 - 2.5) * 0.9))
		# red light: stop at the line
		var stop: float = STOP_N if dir < 0 else STOP_S
		var d: float = (stop - c.z) * dir - c.len / 2.0
		if ph != "g" and d > -0.5 and d < 45.0 and not (ph == "a" and d < c.v * c.v / 8.0):
			vt = minf(vt, maxf(0.0, d - 0.5) * 0.7)
		c.v = move_toward(c.v, vt, (7.0 if vt < c.v else 2.4) * dt)
		c.z += c.v * dir * dt
		if c.z * dir > END:
			c.z = -END * dir
		var n: Node3D = c.node
		n.global_transform = Transform3D(Basis(Vector3.UP, 0.0 if dir > 0 else PI), Vector3(lane[0], 0.0, c.z))
	for h in high:
		var n: Node3D = h.node
		n.position.x += h.dir * h.v * dt
		if abs(n.position.x) > 130: n.position.x = -130 * h.dir
