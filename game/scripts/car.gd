## A drivable car on Jolt physics: VehicleBody3D with four sprung wheels. The Blender model's wheel meshes are moved
## under the VehicleWheel3D nodes so they spin and steer with the simulation.
class_name Car
extends VehicleBody3D

const MODELS := {"taxi": preload("res://assets/taxi.glb"), "kei_van": preload("res://assets/kei_van.glb")}
const SPEC := {
	"taxi": {"name": "Taxi", "mass": 1350.0, "size": Vector3(1.72, 1.15, 4.7), "wy": 0.32, "power": 4200.0, "wr": 0.32},
	"kei_van": {"name": "Kei van", "mass": 900.0, "size": Vector3(1.48, 1.5, 3.4), "wy": 0.28, "power": 2600.0, "wr": 0.28},
}
const PAINT := [Color("e8b20c"), Color("1b1b1d"), Color("2f5c3c"), Color("e9eaec"), Color("7c1d22"), Color("2a4f8f"), Color("9aa1a8")]

const STEER_SIGN := -1.0     # +steer_in = turn right
var kind := "taxi"
var spec: Dictionary
var driver: Node = null
var lights_on := false
var light_mats: Array[StandardMaterial3D] = []
var horn: AudioStreamPlayer3D
var engine_snd: AudioStreamPlayer3D

func setup(k: String, paint: int) -> Car:
	kind = k; spec = SPEC[k]
	mass = spec.mass
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	center_of_mass = Vector3(0, 0.45, 0.1)
	var model: Node3D = MODELS[k].instantiate()
	add_child(model)
	# body collision: a box hugging the body, lifted off the road so the wheels carry it
	var cs := CollisionShape3D.new(); var bs := BoxShape3D.new()
	bs.size = Vector3(spec.size.x, spec.size.y, spec.size.z - 0.1); cs.shape = bs
	cs.position = Vector3(0, spec.wy + 0.12 + spec.size.y / 2, 0); add_child(cs)
	var wheel_names := {"wheel_fl": [true, -1], "wheel_fr": [true, 1], "wheel_rl": [false, -1], "wheel_rr": [false, 1]}
	for mi in _meshes(model):
		if mi.name.begins_with("wheel_"):
			var w := VehicleWheel3D.new()
			var front: bool = mi.name.ends_with("fl") or mi.name.ends_with("fr")
			w.position = mi.position + Vector3(0, 0.05, 0)
			w.use_as_steering = front; w.use_as_traction = not front or k == "kei_van"
			w.wheel_radius = spec.wr; w.wheel_rest_length = 0.16; w.suspension_travel = 0.2
			w.suspension_stiffness = 42.0; w.suspension_max_force = 9000.0
			w.damping_compression = 2.2; w.damping_relaxation = 2.8
			w.wheel_friction_slip = 2.6 if front else 2.4; w.wheel_roll_influence = 0.12
			add_child(w)
			mi.get_parent().remove_child(mi); w.add_child(mi); mi.position = Vector3(0, 0, 0)
		elif mi.name == "body":
			for s in mi.mesh.get_surface_count():
				var m: Material = mi.mesh.surface_get_material(s)
				if m == null: continue
				if m.resource_name == "paint":
					var p: StandardMaterial3D = (m as StandardMaterial3D).duplicate(); p.albedo_color = PAINT[paint % PAINT.size()]
					p.metallic = 0.25; p.roughness = 0.3; mi.set_surface_override_material(s, p)
				elif m.resource_name in ["lights_front", "lights_rear"]:
					var l: StandardMaterial3D = (m as StandardMaterial3D).duplicate(); l.emission_energy_multiplier = 0.15
					mi.set_surface_override_material(s, l); light_mats.append(l)
	engine_snd = AudioStreamPlayer3D.new(); engine_snd.stream = Sfx.engine(); engine_snd.unit_size = 6.0; engine_snd.volume_db = -14.0; add_child(engine_snd)
	horn = AudioStreamPlayer3D.new(); horn.stream = Sfx.horn(); horn.unit_size = 12.0; add_child(horn)
	sleeping = true
	return self

func _meshes(n: Node) -> Array:
	var out := []
	if n is MeshInstance3D: out.append(n)
	for c in n.get_children(): out.append_array(_meshes(c))
	return out

func set_lights(on: bool) -> void:
	lights_on = on
	for m in light_mats: m.emission_energy_multiplier = 3.0 if on else 0.15

## called every physics frame while someone drives: throttle -1..1, steer -1..1
func drive(throttle: float, steer_in: float, handbrake: bool, boost: bool) -> void:
	var fwd := global_transform.basis.z          # the model's front is +z; VehicleBody3D drives along +z
	var v := linear_velocity.dot(fwd)
	var max_steer: float = lerp(0.6, 0.18, clamp(abs(v) / 28.0, 0.0, 1.0))
	steering = move_toward(steering, STEER_SIGN * steer_in * max_steer, get_physics_process_delta_time() * 2.6)
	var power: float = spec.power * (1.6 if boost else 1.0)
	if throttle > 0.05:
		engine_force = power * throttle if v > -1.0 else 0.0
		brake = 0.0 if v > -1.0 else 30.0
	elif throttle < -0.05:
		if v > 1.0: engine_force = 0.0; brake = 40.0
		else: engine_force = -power * 0.6 * -throttle; brake = 0.0
	else:
		engine_force = 0.0; brake = 2.0
	if handbrake: brake = 60.0
	if not engine_snd.playing: engine_snd.play()
	engine_snd.pitch_scale = 0.7 + minf(abs(v) / 18.0, 1.6)

func park() -> void:
	engine_force = 0.0; steering = 0.0; brake = 30.0
	if engine_snd.playing: engine_snd.stop()

func honk() -> void:
	if not horn.playing: horn.play()

func speed_kmh() -> float:
	return linear_velocity.length() * 3.6
