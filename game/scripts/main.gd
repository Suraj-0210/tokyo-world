## Tokyo World: builds the street (Blender model + layout), light and weather, physics colliders (Jolt), the pedestrian
## navmesh (Recast), traffic, parked cars, the player, multiplayer and the HUD.
## Run with  -- --bake-nav  to bake the navmesh into assets/tokyo_nav.res (done once at build time).
extends Node3D

const STREET := preload("res://assets/tokyo_street.glb")
const NAV_PATH := "res://assets/tokyo_nav.res"
const GLOW := {"facade0": [0.0, 0.9], "facade1": [0.0, 0.8], "facade2": [0.0, 1.0], "facade3": [0.0, 0.8], "facade4": [0.0, 0.9],
	"shops": [0.12, 2.0], "vsigns": [0.25, 2.6], "billboards": [0.2, 2.2], "lamp": [0.3, 6.0], "sig_green": [1.6, 2.6], "sig_walk": [1.2, 2.2],
	"vend_front": [0.2, 1.4], "andon": [0.4, 2.0]}
const LOOKS := [
	{"name": "Golden hour", "elev": 12.0, "azim": 196.0, "sun": 1.7, "sun_col": Color("ffc58c"), "top": Color("5d86c4"), "hor": Color("f3c99a"),
		"amb": 0.45, "fog": Color("d9bf9a"), "fogd": 0.0042, "exp": 0.82, "glow": 0.0},
	{"name": "Midday", "elev": 62.0, "azim": 150.0, "sun": 1.8, "sun_col": Color("fff4e4"), "top": Color("3f78c8"), "hor": Color("cfe0ef"),
		"amb": 0.55, "fog": Color("cfdbe6"), "fogd": 0.0022, "exp": 0.8, "glow": 0.0},
	{"name": "Night", "elev": -15.0, "azim": 200.0, "sun": 0.0, "sun_col": Color("8fa6ff"), "top": Color("050913"), "hor": Color("1b2440"),
		"amb": 0.9, "fog": Color("141c33"), "fogd": 0.0045, "exp": 1.2, "glow": 1.0},
]

const QUALITY := {
	"Low": {"scale": 0.6, "shadows": false, "shadow_dist": 0.0, "atlas": 1024, "glow": false, "msaa": Viewport.MSAA_DISABLED, "npcs": 10, "cars": 6, "rain": 500, "lamps": 0, "far": 320.0, "npc_shadows": false},
	"Medium": {"scale": 0.8, "shadows": true, "shadow_dist": 60.0, "atlas": 2048, "glow": true, "msaa": Viewport.MSAA_DISABLED, "npcs": 24, "cars": 10, "rain": 1500, "lamps": 2, "far": 450.0, "npc_shadows": false},
	"High": {"scale": 1.0, "shadows": true, "shadow_dist": 110.0, "atlas": 4096, "glow": true, "msaa": Viewport.MSAA_2X, "npcs": 40, "cars": 16, "rain": 4000, "lamps": 4, "far": 700.0, "npc_shadows": true},
}
var quality := "Medium"
var Q: Dictionary
var res_scale := 1.0
var frame_ms := 16.0
var res_check := 0.0
var fps_label_on := false
var _sky_key := ""

var layout := {}
var lite := false
var rng := RandomNumberGenerator.new()
var env: Environment
var sky_mat: ProceduralSkyMaterial
var sun: DirectionalLight3D
var street: Node3D
var glow_mats := []
var wet_mats := []
var look_idx := 0
var player: Player
var ui: UI
var net: Net
var traffic: Traffic
var cars: Array[Car] = []
var lamp_lights: Array[OmniLight3D] = []
var pools: MultiMeshInstance3D
var rain: GPUParticles3D
var raining := false
var rain_amt := 0.0
var _rain_applied := -1.0
var noise := FastNoiseLite.new()
var city_snd: AudioStreamPlayer
var rain_snd: AudioStreamPlayer
var near_car: Car = null
var nav_region: NavigationRegion3D
var playing := false
var jump_touch := false
var run_touch := false
var _test_drive := false

func _ready() -> void:
	rng.seed = 7
	lite = OS.has_feature("web_android") or OS.has_feature("web_ios") or DisplayServer.is_touchscreen_available()
	var f := FileAccess.open("res://assets/tokyo_layout.json", FileAccess.READ)
	layout = JSON.parse_string(f.get_as_text())
	_colliders()
	if "--bake-nav" in OS.get_cmdline_user_args():
		await _bake_nav(); get_tree().quit(); return
	quality = _saved_quality()
	Q = QUALITY[quality]
	_environment()
	street = STREET.instantiate(); add_child(street)
	_street_materials(street)
	_nav()
	_lamps()
	_rain()
	_audio()
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH; noise.frequency = 0.05; noise.seed = 3
	_parked_cars()
	ui = UI.new(); add_child(ui)
	ui.play_pressed.connect(_on_play); ui.chat_sent.connect(_send_chat)
	ui.button.connect(_on_touch_button)
	# a camera for the start screen: looking down the avenue
	var c := Camera3D.new(); c.add_to_group("cams"); c.position = Vector3(3, 4.5, 70); c.rotation = Vector3(-0.04, 0.0, 0.0); c.far = 1500; add_child(c); c.current = true
	set_look(0)
	apply_quality(quality)
	_test_hooks()

## ?autoplay=Name&pos=x,z&yaw=0&pitch=-0.1&look=2&rain=1&drive=1&fp=1 : start without the menu (used for screenshots and tests)
func _test_hooks() -> void:
	if not OS.has_feature("web"): return
	var q := {}
	var search := str(JavaScriptBridge.eval("location.search"))
	for kv in search.trim_prefix("?").split("&", false):
		var a := kv.split("=")
		q[a[0]] = a[1].uri_decode() if a.size() > 1 else ""
	if not q.has("autoplay"): return
	await get_tree().process_frame
	ui.start.visible = false; ui.hud.visible = true
	_on_play(q.autoplay if q.autoplay != "" else "Tester", ui.cfg)
	if q.has("pos"):
		var xz: PackedStringArray = q.pos.split(",")
		player.global_position = Vector3(float(xz[0]), 0.4, float(xz[1]))
	if q.has("yaw"): player.yaw = float(q.yaw)
	if q.has("pitch"): player.pitch = float(q.pitch)
	if q.has("look"): set_look(int(q.look))
	if q.has("gfx"): apply_quality(q.gfx)
	if q.has("rain"): toggle_rain(); rain_amt = 0.8
	if q.has("fp"): player.first_person = true
	if q.has("drive"):
		await get_tree().create_timer(0.5).timeout
		var c := _nearest_car()
		if c: enter_car(c); Input.action_press("ui_up")
		_test_drive = true

# ------------------------------------------------------------ graphics quality
func _saved_quality() -> String:
	var f := ConfigFile.new()
	var q := "Auto"
	if f.load("user://player.cfg") == OK: q = str(f.get_value("avatar", "gfx", "Auto"))
	if q == "Auto" or not QUALITY.has(q): q = "Low" if lite else "Medium"
	return q

func apply_quality(q: String) -> void:
	quality = q; Q = QUALITY[q]
	res_scale = Q.scale
	var vp := get_viewport()
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR
	vp.scaling_3d_scale = res_scale
	vp.msaa_3d = Q.msaa
	RenderingServer.directional_shadow_atlas_set_size(Q.atlas, true)
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_LOW if q != "High" else RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM)
	sun.shadow_enabled = Q.shadows
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = max(Q.shadow_dist, 1.0)
	env.glow_enabled = Q.glow
	if rain: rain.amount = Q.rain
	for i in lamp_lights.size(): lamp_lights[i].set_meta("allowed", i < Q.lamps)
	for c in get_tree().get_nodes_in_group("cams"): (c as Camera3D).far = Q.far
	if player: player.cam.far = Q.far
	env.fog_depth_end = Q.far
	set_look(look_idx)

## keeps the frame rate up: lowers the 3D resolution when frames get slow, raises it again when there is room
func _adapt_resolution(dt: float) -> void:
	frame_ms = lerp(frame_ms, dt * 1000.0, 0.05)
	res_check -= dt
	if res_check > 0.0: return
	res_check = 1.0
	var top: float = Q.scale
	if frame_ms > 36.0 and res_scale > 0.5: res_scale = max(0.5, res_scale - 0.1)
	elif frame_ms < 22.0 and res_scale < top: res_scale = min(top, res_scale + 0.05)
	get_viewport().scaling_3d_scale = res_scale

# ------------------------------------------------------------ light, sky, fog
func _environment() -> void:
	env = Environment.new()
	sky_mat = ProceduralSkyMaterial.new()
	var sky := Sky.new(); sky.sky_material = sky_mat; env.sky = sky
	sky.radiance_size = Sky.RADIANCE_SIZE_64; sky.process_mode = Sky.PROCESS_MODE_QUALITY
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.fog_enabled = true; env.fog_sky_affect = 0.55
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.glow_enabled = true; env.glow_intensity = 0.7; env.glow_bloom = 0.05; env.glow_hdr_threshold = 1.1
	var we := WorldEnvironment.new(); we.environment = env; add_child(we)
	sun = DirectionalLight3D.new(); sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 60.0
	sun.shadow_bias = 0.03; sun.shadow_normal_bias = 1.2; sun.shadow_blur = 1.2
	add_child(sun)

func set_look(i: int) -> void:
	look_idx = i
	var L: Dictionary = LOOKS[i]
	var el := deg_to_rad(max(L.elev, 3.0)); var az := deg_to_rad(L.azim)
	var to_sun := Vector3(sin(az) * cos(el), sin(el), cos(az) * cos(el))
	sun.global_basis = Basis.looking_at(-to_sun, Vector3.UP if abs(to_sun.y) < 0.99 else Vector3.FORWARD)
	sun.light_energy = L.sun; sun.light_color = L.sun_col; sun.visible = L.sun > 0.0
	_set_sky(L.top, L.hor, 1.0 if L.sun > 0 else 0.4)
	env.ambient_light_energy = L.amb; env.ambient_light_sky_contribution = 0.85 if L.sun > 0 else 0.0
	env.ambient_light_color = Color(0.32, 0.36, 0.52)
	env.fog_light_color = L.fog; env.fog_density = L.fogd; env.tonemap_exposure = L.exp
	env.glow_hdr_threshold = 0.8 if L.glow > 0.5 else 1.2
	for g in glow_mats:
		(g[0] as StandardMaterial3D).emission_energy_multiplier = lerp(float(g[1]), float(g[2]), L.glow)
	if pools: pools.visible = L.glow > 0.5
	for l in lamp_lights: l.visible = L.glow > 0.5 and bool(l.get_meta("allowed", false))
	if ui: ui.show_toast(L.name, 2.0)

func _set_sky(top: Color, hor: Color, energy: float) -> void:
	var key := "%s|%s|%.2f" % [top.to_html(false), hor.to_html(false), energy]
	if key == _sky_key: return
	_sky_key = key
	sky_mat.sky_top_color = top; sky_mat.sky_horizon_color = hor
	sky_mat.ground_horizon_color = hor; sky_mat.ground_bottom_color = top.darkened(0.5)
	sky_mat.sun_angle_max = 20.0; sky_mat.sky_energy_multiplier = energy

func _street_materials(root: Node) -> void:
	var seen := {}
	for mi in root.find_children("*", "MeshInstance3D", true, false):
		var m3 := mi as MeshInstance3D
		var n: String = String(m3.name)
		var nm := n.split("|")[0] if "|" in n else n
		var flat: bool = nm.begins_with("paint") or nm.begins_with("sig") or nm in ["asphalt", "pavers", "wire", "lamp", "roof", "streetsigns", "shops", "billboards", "vend_front", "shrub", "ac_unit", "tank", "transformer", "bench"]
		m3.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if flat else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		# small things are not worth drawing far away (the fog hides them first)
		if nm.begins_with("paint_white") or nm.begins_with("paint_blue") or nm in ["rail", "metal_dark", "metal_gray", "wire", "vsigns", "streetsigns", "vend_body", "vend_front", "shrub", "bench", "ac_unit", "tank", "transformer", "signal_body", "sig_green", "sig_off", "sig_walk", "fabric_red", "fabric_green", "fabric_blue", "fabric_stripe"]:
			m3.visibility_range_end = 140.0; m3.visibility_range_end_margin = 10.0
			m3.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
		for s in m3.mesh.get_surface_count():
			var m := m3.mesh.surface_get_material(s) as StandardMaterial3D
			if m == null or seen.has(m): continue
			seen[m] = true
			var key := m.resource_name
			if key.begins_with("paint"):
				m.render_priority = 1
			if GLOW.has(key):
				m.emission_enabled = true
				if m.emission_texture == null: m.emission = m.albedo_color
				glow_mats.append([m, GLOW[key][0], GLOW[key][1]])
			if key == "shops": m.albedo_color = Color(0.78, 0.78, 0.8); m.roughness = 0.25
			if key in ["asphalt", "pavers"]:
				wet_mats.append([m, m.roughness, m.albedo_color])
			if m.albedo_texture: m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC

# ------------------------------------------------------------ physics colliders from the layout
func _box(parent: Node, size: Vector3, pos: Vector3, nav := true) -> void:
	var b := StaticBody3D.new(); var cs := CollisionShape3D.new(); var s := BoxShape3D.new()
	s.size = size; cs.shape = s; b.add_child(cs); b.position = pos; parent.add_child(b)
	if nav: b.add_to_group("nav")

func _colliders() -> void:
	var root := Node3D.new(); root.name = "Colliders"; add_child(root)
	_box(root, Vector3(700, 2, 1000), Vector3(0, -1, 0), false)          # the road surface
	for r in layout.raised:
		_box(root, Vector3(r.x1 - r.x0, 1.0, r.z1 - r.z0), Vector3((r.x0 + r.x1) / 2, r.h - 0.5, (r.z0 + r.z1) / 2))
	for b in layout.boxes:
		var y0: float = max(b.y0, -0.5); var y1: float = min(b.y1, 70.0)
		_box(root, Vector3(b.x1 - b.x0, y1 - y0, b.z1 - b.z0), Vector3((b.x0 + b.x1) / 2, (y0 + y1) / 2, (b.z0 + b.z1) / 2))
	for c in layout.circles:
		var sb := StaticBody3D.new(); var cs := CollisionShape3D.new(); var cy := CylinderShape3D.new()
		cy.radius = c.r; cy.height = 8.0; cs.shape = cy; sb.add_child(cs); sb.position = Vector3(c.x, 4.0, c.z); root.add_child(sb); sb.add_to_group("nav")
	# zebra crossings: walkable road strips so pedestrians can cross between the pavements
	for zc in [-12.5, 12.5]: _box(root, Vector3(16.4, 0.1, 3.6), Vector3(0, -0.05, zc))
	for xc in [-10.5, 10.5]: _box(root, Vector3(3.6, 0.1, 12.2), Vector3(xc, -0.05, 0))

# ------------------------------------------------------------ pedestrian navmesh (Recast via Godot's navigation server)
func _navmesh() -> NavigationMesh:
	var nm := NavigationMesh.new()
	nm.agent_radius = 0.5; nm.agent_height = 1.75; nm.agent_max_climb = 0.25; nm.agent_max_slope = 30.0
	nm.cell_size = 0.25; nm.cell_height = 0.25
	nm.geometry_parsed_geometry_type = NavigationMesh.PARSED_GEOMETRY_STATIC_COLLIDERS
	nm.geometry_source_geometry_mode = NavigationMesh.SOURCE_GEOMETRY_GROUPS_EXPLICIT
	nm.geometry_source_group_name = &"nav"
	nm.region_min_size = 4.0; nm.edge_max_error = 1.0
	return nm

func _bake_nav() -> void:
	await get_tree().physics_frame
	var nm := _navmesh()
	var src := NavigationMeshSourceGeometryData3D.new()
	NavigationServer3D.parse_source_geometry_data(nm, src, self)
	var t0 := Time.get_ticks_msec()
	NavigationServer3D.bake_from_source_geometry_data(nm, src)
	print("navmesh baked in %d ms: %d polygons" % [Time.get_ticks_msec() - t0, nm.get_polygon_count()])
	ResourceSaver.save(nm, NAV_PATH)

func _nav() -> void:
	nav_region = NavigationRegion3D.new(); add_child(nav_region)
	if ResourceLoader.exists(NAV_PATH):
		nav_region.navigation_mesh = load(NAV_PATH)
	else:
		push_warning("no baked navmesh; baking now")
		nav_region.navigation_mesh = _navmesh(); nav_region.bake_navigation_mesh(false)

func _spawn_people() -> void:
	await get_tree().physics_frame; await get_tree().physics_frame
	var map := get_world_3d().navigation_map
	var n: int = Q.npcs
	for i in n:
		var p := NavigationServer3D.map_get_random_point(map, 1, true)
		if i % 2 == 0:
			var near := NavigationServer3D.map_get_closest_point(map, Vector3(rng.randf_range(-12, 12), 0.2, player.global_position.z + rng.randf_range(-70, 70)))
			if near != Vector3.ZERO: p = near
		var npc := Npc.new().setup(rng, Q.npc_shadows); add_child(npc); npc.global_position = p
		npc.pick_target()

# ------------------------------------------------------------ night lamps, rain, sound
func _lamps() -> void:
	var img := Image.create(64, 64, false, Image.FORMAT_RGBA8)
	for y in 64:
		for x in 64:
			var d := Vector2(x - 31.5, y - 31.5).length() / 32.0
			var a := clampf(1.0 - d, 0.0, 1.0); a = a * a
			img.set_pixel(x, y, Color(1.0, 0.8, 0.55, a * 0.8))
	var mat := StandardMaterial3D.new(); mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD; mat.render_priority = 2
	mat.no_depth_test = false; mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.albedo_texture = ImageTexture.create_from_image(img); mat.disable_fog = true
	var q := PlaneMesh.new(); q.size = Vector2(12, 12); q.material = mat
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = q; mm.instance_count = layout.lamps.size()
	for i in layout.lamps.size():
		var l = layout.lamps[i]; mm.set_instance_transform(i, Transform3D(Basis(), Vector3(l.x, 0.06, l.z)))
	pools = MultiMeshInstance3D.new(); pools.multimesh = mm; pools.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(pools)
	for i in 4:
		var o := OmniLight3D.new(); o.light_color = Color("ffc98a"); o.light_energy = 7.0; o.omni_range = 18.0; o.omni_attenuation = 1.2
		o.visible = false; add_child(o); lamp_lights.append(o)

func _place_lamp_lights() -> void:
	if lamp_lights.is_empty() or not (LOOKS[look_idx].glow > 0.5): return
	var pos := get_viewport().get_camera_3d().global_position
	var arr: Array = layout.lamps.duplicate()
	arr.sort_custom(func(a, b): return Vector2(a.x - pos.x, a.z - pos.z).length_squared() < Vector2(b.x - pos.x, b.z - pos.z).length_squared())
	for i in lamp_lights.size(): lamp_lights[i].global_position = Vector3(arr[i].x, 7.0, arr[i].z)

func _rain() -> void:
	rain = GPUParticles3D.new(); rain.amount = 1500; rain.lifetime = 1.0; rain.emitting = false
	rain.visibility_aabb = AABB(Vector3(-30, -30, -30), Vector3(60, 60, 60)); rain.local_coords = false
	var pm := ParticleProcessMaterial.new(); pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(22, 0.5, 22); pm.direction = Vector3(0.08, -1, 0.02); pm.spread = 2.0
	pm.initial_velocity_min = 20.0; pm.initial_velocity_max = 24.0; pm.gravity = Vector3(0, -9.8, 0)
	pm.particle_flag_align_y = true
	rain.process_material = pm
	var q := QuadMesh.new(); q.size = Vector2(0.035, 0.7)
	var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(0.82, 0.88, 0.98, 0.55); m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES; m.billboard_keep_scale = true
	q.material = m; rain.draw_pass_1 = q
	add_child(rain)

func _audio() -> void:
	city_snd = AudioStreamPlayer.new(); city_snd.stream = Sfx.city(); city_snd.volume_db = -9.0; add_child(city_snd)
	rain_snd = AudioStreamPlayer.new(); rain_snd.stream = Sfx.rain(); rain_snd.volume_db = -60.0; add_child(rain_snd)

func toggle_rain() -> void:
	raining = not raining
	ui.show_toast("Rain" if raining else "Clear sky", 2.0)

# ------------------------------------------------------------ cars
func _parked_cars() -> void:
	var spots := [[7.1, 30.0], [7.1, 64.0], [7.1, 118.0], [7.1, 150.0], [-7.1, -32.0], [-7.1, -58.0], [-7.1, -120.0], [-7.1, 44.0], [7.1, -44.0], [-7.1, 180.0]]
	for i in spots.size():
		var s: Array = spots[i]
		var kind := "taxi" if i % 3 != 2 else "kei_van"
		var c := Car.new().setup(kind, 0 if (kind == "taxi" and i % 2 == 0) else i)
		c.set_meta("paint", 0 if (kind == "taxi" and i % 2 == 0) else i)
		add_child(c)
		c.global_position = Vector3(s[0], 0.25, s[1]); c.rotation.y = 0.0 if s[0] > 0 else PI
		cars.append(c)

func _nearest_car() -> Car:
	var best: Car = null; var bd := 4.0
	for c in cars:
		var d := c.global_position.distance_to(player.global_position)
		if d < bd: best = c; bd = d
	return best

func enter_car(c: Car) -> void:
	player.car = c; player.collision_layer = 0; player.collision_mask = 0; player.emote = ""
	c.sleeping = false; c.brake = 0.0
	ui.show_toast("%s: W/S drive · A/D steer · Space brake · Shift boost · H horn · L lights · E get out" % c.spec.name, 6.0)
	var a := AudioStreamPlayer3D.new(); a.stream = Sfx.door(); c.add_child(a); a.play()

func exit_car() -> void:
	var c := player.car
	if c == null: return
	c.park()
	var out := c.global_position + c.global_transform.basis * Vector3(-1.9, 0, 0.3)
	out.y = c.global_position.y + 0.5
	player.car = null; player.collision_layer = 1; player.collision_mask = 1
	player.global_position = out; player.velocity = Vector3.ZERO
	player.yaw = c.global_rotation.y + PI

# ------------------------------------------------------------ play / input
func _on_play(nm: String, cfg: Dictionary) -> void:
	var g: String = ui.cfg.get("gfx", "Auto")
	apply_quality(g if QUALITY.has(g) else ("Low" if lite else "Medium"))
	cfg.erase("gfx")
	player = Player.new().setup(cfg); add_child(player)
	player.cam.far = Q.far
	var s = layout.spawn
	player.global_position = Vector3(s.x, 0.3, s.z); player.yaw = s.yaw
	traffic = Traffic.new().setup(player, Q.cars, street); add_child(traffic)
	_spawn_people()
	net = Net.new(); add_child(net)
	net.chat_received.connect(func(n, t): ui.add_chat(n, t))
	net.online_changed.connect(func(n): ui.online.text = "● %d online · %s" % [n, LOOKS[look_idx].name])
	net.status.connect(func(t): ui.online.text = t)
	net.start(self, player, nm, cfg)
	city_snd.play(); rain_snd.play()
	playing = true
	if not ui.touch: Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	ui.show_toast("Welcome to Tokyo, %s! T: time of day · R: rain · E: drive a parked taxi" % nm, 6.0)

func _cycle_quality() -> void:
	var order := ["Low", "Medium", "High"]
	apply_quality(order[(order.find(quality) + 1) % order.size()])
	ui.set_gfx(quality)
	ui.show_toast("Graphics: %s" % quality, 2.0)

func _send_chat(t: String) -> void:
	if net: net.chat(t)
	if not ui.touch: Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func _honk() -> void:
	if player.car: player.car.honk()

func _lights() -> void:
	if player.car: player.car.set_lights(not player.car.lights_on)

func _on_touch_button(id: String) -> void:
	if not playing: return
	match id:
		"jump_on": jump_touch = true
		"jump_off": jump_touch = false
		"run": run_touch = not run_touch; ui.show_toast("Run" if run_touch else "Walk", 1.0)
		"car": _interact()
		"view": player.toggle_view()
		"emote": player.play_emote("wave")
		"chat": ui.open_chat()

func _interact() -> void:
	if player.car: exit_car()
	elif near_car: enter_car(near_car)

func _unhandled_input(e: InputEvent) -> void:
	if not playing: return
	if e is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		player.look(e.relative.x, e.relative.y)
	elif e is InputEventMouseButton and e.pressed and not ui.touch and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and not ui.chat_open():
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	elif e is InputEventKey and e.pressed and not e.echo:
		if ui.chat_open():
			if e.physical_keycode == KEY_ESCAPE:
				ui.close_chat(); Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
			return
		match e.physical_keycode:
			KEY_ENTER, KEY_KP_ENTER: ui.open_chat()
			KEY_ESCAPE: Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
			KEY_E: _interact()
			KEY_V: player.toggle_view()
			KEY_T: set_look((look_idx + 1) % LOOKS.size())
			KEY_R: toggle_rain()
			KEY_H: _honk()
			KEY_L: _lights()
			KEY_1: player.play_emote("wave")
			KEY_2: player.play_emote("cheer")
			KEY_3: player.play_emote("dance")
			KEY_4: player.play_emote("sit")
			KEY_F3: fps_label_on = not fps_label_on
			KEY_G: _cycle_quality()

func _txt(l: Label, t: String) -> void:
	if l.text != t: l.text = t

func _key(k: Key) -> float: return 1.0 if Input.is_physical_key_pressed(k) else 0.0

func _physics_process(dt: float) -> void:
	if not playing: return
	var typing := ui.chat_open()
	var f := 0.0; var s := 0.0
	if not typing:
		f = max(_key(KEY_W), _key(KEY_UP)) - max(_key(KEY_S), _key(KEY_DOWN))
		s = max(_key(KEY_D), _key(KEY_RIGHT)) - max(_key(KEY_A), _key(KEY_LEFT))
	f += ui.move.y; s += ui.move.x
	if _test_drive: f = 1.0
	var run := (not typing and Input.is_physical_key_pressed(KEY_SHIFT)) or run_touch
	var jump := (not typing and Input.is_physical_key_pressed(KEY_SPACE)) or jump_touch
	if ui.look_delta != Vector2.ZERO: player.look(ui.look_delta.x, ui.look_delta.y); ui.look_delta = Vector2.ZERO
	if player.car:
		player.car.drive(clampf(f, -1, 1), clampf(s, -1, 1), jump, run)
		if f != 0.0:
			player.yaw = lerp_angle(player.yaw, player.car.global_rotation.y + PI, 1.0 - exp(-2.5 * dt))
	else:
		player.move_input = Vector2(s, f); player.run_input = run; player.jump_input = jump

func _process(dt: float) -> void:
	if not playing: return
	_adapt_resolution(dt)
	if Engine.get_process_frames() % 6 == 0:
		near_car = null if player.car else _nearest_car()
		_txt(ui.prompt, "E · Get out" if player.car else ("E · Drive the %s" % near_car.spec.name if near_car else ""))
		_txt(ui.speed, "%d km/h" % int(player.car.speed_kmh()) if player.car else "")
		var extra := "   %d fps · %d%% res · %s" % [Engine.get_frames_per_second(), int(res_scale * 100), quality] if fps_label_on else ""
		_txt(ui.info, "Tokyo · Chuo-dori   %s%s%s" % [LOOKS[look_idx].name, "   · rain" if raining else "", extra])
	# rain follows the camera, its strength drifts with noise
	var target: float = (0.55 + 0.45 * noise.get_noise_1d(Time.get_ticks_msec() / 1000.0)) if raining else 0.0
	rain_amt = move_toward(rain_amt, target, dt * 0.3)
	rain.emitting = rain_amt > 0.02; rain.amount_ratio = clampf(rain_amt, 0.0, 1.0)
	var cam := get_viewport().get_camera_3d()
	if cam: rain.global_position = cam.global_position + Vector3(0, 14, 0) + cam.global_basis.z * -6.0
	if abs(rain_amt - _rain_applied) > 0.02 or (rain_amt == 0.0 and _rain_applied != 0.0):
		_rain_applied = rain_amt
		rain_snd.volume_db = linear_to_db(max(rain_amt, 0.0001)) - 4.0
		var L: Dictionary = LOOKS[look_idx]
		env.fog_density = lerp(float(L.fogd), float(L.fogd) * 2.6, rain_amt)
		sun.light_energy = lerp(float(L.sun), float(L.sun) * 0.35, rain_amt)
		var stepped: float = snappedf(rain_amt, 0.25)
		_set_sky((L.top as Color).lerp(Color(0.42, 0.45, 0.5) if L.sun > 0 else L.top, stepped * 0.8), L.hor, 1.0 if L.sun > 0 else 0.4)
		for w in wet_mats:   # wet roads shine
			var m: StandardMaterial3D = w[0]
			m.roughness = lerp(float(w[1]), 0.5, rain_amt); m.albedo_color = (w[2] as Color).darkened(0.45 * rain_amt)
	if Engine.get_process_frames() % 20 == 0: _place_lamp_lights()
