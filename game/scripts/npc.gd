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

func setup(r: RandomNumberGenerator, shadows: bool) -> Npc:
	rng = r
	speed = rng.randf_range(1.0, 1.6)
	avatar = Avatar.new().setup(Avatar.random_cfg(rng), shadows); add_child(avatar)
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
		avatar.animate(dt, 0.0)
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
	avatar.animate(dt, hs)
