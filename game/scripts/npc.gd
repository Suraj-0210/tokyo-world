## A pedestrian: walks between random points on the pavement navmesh (Recast, baked by Godot's navigation server)
## and steers around other people with RVO avoidance. Stops and waits now and then.
class_name Npc
extends Node3D

var agent: NavigationAgent3D
var avatar: Avatar
var speed := 1.3
var wait := 0.0
var vel := Vector3.ZERO
var rng: RandomNumberGenerator

var anim_t := 0.0
var anim_dt := 0.0
static var cam_pos := Vector3.ZERO

func setup(r: RandomNumberGenerator, shadows: bool) -> Npc:
	rng = r
	speed = rng.randf_range(1.0, 1.6)
	avatar = Avatar.new().setup(Avatar.random_cfg(rng), shadows, true); add_child(avatar)
	agent = NavigationAgent3D.new()
	agent.radius = 0.35; agent.height = 1.75; agent.max_speed = 2.0
	agent.path_desired_distance = 0.6; agent.target_desired_distance = 1.0
	agent.avoidance_enabled = true; agent.neighbor_distance = 6.0; agent.time_horizon_agents = 1.5
	agent.velocity_computed.connect(_on_velocity)
	add_child(agent)
	return self

func pick_target() -> void:
	var map := get_world_3d().navigation_map
	var p := NavigationServer3D.map_get_random_point(map, 1, true)
	if p == Vector3.ZERO or p.distance_to(global_position) < 8.0:
		p = global_position + Vector3(0, 0, rng.randf_range(-60, 60))
	agent.target_position = p

func _physics_process(dt: float) -> void:
	if wait > 0.0:
		wait -= dt
		agent.velocity = Vector3.ZERO
		_anim(dt, 0.0)
		return
	if agent.is_navigation_finished():
		if rng.randf() < 0.35: wait = rng.randf_range(2.0, 7.0)
		pick_target(); return
	var next := agent.get_next_path_position()
	var d := next - global_position; d.y = 0
	agent.velocity = d.normalized() * speed if d.length() > 0.05 else Vector3.ZERO

func _on_velocity(v: Vector3) -> void:
	vel = vel.lerp(v, 0.25)
	var dt := get_physics_process_delta_time()
	global_position += vel * dt
	var hs := Vector2(vel.x, vel.z).length()
	if hs > 0.15: avatar.rotation.y = lerp_angle(avatar.rotation.y, atan2(-vel.x, -vel.z), 1.0 - exp(-8.0 * dt))
	_anim(dt, hs)

## animation level of detail: every frame up close, every 3rd frame at mid range, not at all (and hidden) far away
func _anim(dt: float, sp: float) -> void:
	var d2 := global_position.distance_squared_to(cam_pos)
	var far := d2 > 75.0 * 75.0
	if avatar.visible == far: avatar.visible = not far
	if far: return
	anim_dt += dt
	anim_t -= dt
	if anim_t > 0.0: return
	anim_t = 0.0 if d2 < 18.0 * 18.0 else 0.05
	avatar.animate(anim_dt, sp); anim_dt = 0.0
