## The local player: a capsule on Jolt physics that walks, runs and jumps; owns the camera (third person by default).
class_name Player
extends CharacterBody3D

var avatar: Avatar
var yaw := 0.0
var pitch := -0.12
var first_person := false
var car: Car = null           # the car we are driving, if any
var emote := ""
var emote_until := 0.0
var cam: Camera3D
var arm: SpringArm3D
var pivot: Node3D
var step_t := 0.0
var steps: AudioStreamPlayer3D
var move_input := Vector2.ZERO   # set by keyboard / touch: x = right, y = forward
var run_input := false
var jump_input := false
var look_sens := 0.0025

func setup(cfg: Dictionary) -> Player:
	floor_max_angle = deg_to_rad(66)      # lets the capsule ride up the 15 cm kerbs
	floor_snap_length = 0.35
	var cs := CollisionShape3D.new(); var cap := CapsuleShape3D.new(); cap.radius = 0.32; cap.height = 1.75
	cs.shape = cap; cs.position.y = 0.875; add_child(cs)
	avatar = Avatar.new().setup(cfg); add_child(avatar)
	pivot = Node3D.new(); pivot.position.y = 1.55; add_child(pivot)
	arm = SpringArm3D.new(); arm.spring_length = 4.2; arm.margin = 0.25
	var sph := SphereShape3D.new(); sph.radius = 0.25; arm.shape = sph
	arm.add_excluded_object(get_rid()); pivot.add_child(arm)
	cam = Camera3D.new(); cam.fov = 70; cam.far = 1500; cam.near = 0.08; arm.add_child(cam); cam.current = true
	steps = AudioStreamPlayer3D.new(); steps.volume_db = -10; add_child(steps)
	return self

func set_avatar(cfg: Dictionary) -> void:
	avatar.queue_free(); avatar = Avatar.new().setup(cfg); add_child(avatar)

func look(dx: float, dy: float) -> void:
	yaw -= dx * look_sens
	pitch = clamp(pitch - dy * look_sens, -1.35, 1.1)

func toggle_view() -> void:
	first_person = not first_person

func play_emote(e: String) -> void:
	if car: return
	emote = "" if emote == e else e
	emote_until = Time.get_ticks_msec() / 1000.0 + (3.5 if e in ["wave", "cheer"] else 9999.0)

func _physics_process(dt: float) -> void:
	if car:
		global_position = car.global_position + car.global_transform.basis * Vector3(-0.38, 0.35, 0.1)
		avatar.global_rotation = car.global_rotation
		avatar.animate(dt, 0, "drive")
		velocity = Vector3.ZERO
		_camera(dt)
		return
	var now := Time.get_ticks_msec() / 1000.0
	if emote != "" and (move_input.length() > 0.15 or jump_input or now > emote_until): emote = ""
	var dir := Vector3.ZERO
	if emote != "sit":
		var f := move_input.y; var s := move_input.x
		dir = Vector3(-sin(yaw) * f + cos(yaw) * s, 0, -cos(yaw) * f - sin(yaw) * s)
		if dir.length() > 1.0: dir = dir.normalized()
	var speed := 7.6 if run_input else 4.2
	var target := dir * speed
	var accel := 14.0 if is_on_floor() else 3.0
	velocity.x = move_toward(velocity.x, target.x, accel * speed * dt)
	velocity.z = move_toward(velocity.z, target.z, accel * speed * dt)
	if is_on_floor():
		if jump_input: velocity.y = 6.2
	else:
		velocity.y -= 22.0 * dt
	move_and_slide()
	var hs := Vector2(velocity.x, velocity.z).length()
	if hs > 0.3:
		avatar.rotation.y = lerp_angle(avatar.rotation.y, atan2(-velocity.x, -velocity.z), 1.0 - exp(-12.0 * dt))
	elif emote == "" and not first_person:
		pass
	var state := emote
	if not is_on_floor() and velocity.y > -12.0 and global_position.y > 0.4 and emote == "": state = "air"
	avatar.animate(dt, hs, state)
	# footsteps
	if is_on_floor() and hs > 0.6:
		step_t -= dt * hs / 1.5
		if step_t <= 0.0:
			step_t = 0.55 if hs < 5 else 0.42
			steps.stream = Sfx.step(); steps.pitch_scale = randf_range(0.9, 1.1); steps.play()
	_camera(dt)
	if global_position.y < -20: global_position = Vector3(10, 1, 50)

func _camera(dt: float) -> void:
	Npc.cam_pos = cam.global_position if cam else global_position
	pivot.global_rotation = Vector3(pitch, yaw, 0)
	if car:
		pivot.global_position = car.global_position + Vector3(0, 1.7, 0)
		arm.spring_length = 2.2 if first_person else 6.5
	else:
		pivot.position = Vector3(0, 1.55, 0)
		arm.spring_length = 0.0 if first_person else 4.2
	avatar.visible = not first_person or car != null
