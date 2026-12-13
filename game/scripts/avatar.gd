## A player or pedestrian body: one of the two rigged Blender characters, recoloured, animated from code
## (walk / run cycle, idle breathing, wave, sit, drive) by turning bones in model space.
class_name Avatar
extends Node3D

const MALE := preload("res://assets/char_male.glb")
const FEMALE := preload("res://assets/char_female.glb")
const SKIN := [Color("f6d3b8"), Color("eab08a"), Color("d09468"), Color("a8683f"), Color("7a4a2c"), Color("4e2f1d")]
const HAIR := [Color("1c1612"), Color("3b2618"), Color("6b4423"), Color("a87b4f"), Color("d8c08a"), Color("7d7d7d"), Color("b23a2a"), Color("2c3e8f")]
const CLOTH := [Color("e8e4dc"), Color("1d1f24"), Color("2e4a7a"), Color("8a1e2a"), Color("3f6b3a"), Color("c9a227"), Color("6c4f8c"), Color("d9772b"), Color("7a7f87"), Color("2a8c8c"), Color("f0b3c4"), Color("4a3426")]

var skel: Skeleton3D
var bones := {}          # name -> [index, local rest Quaternion, global rest Quaternion]
var phase := 0.0
var t := 0.0
var cfg := {}

static func random_cfg(rng: RandomNumberGenerator) -> Dictionary:
	return {"g": rng.randi_range(0, 1), "skin": rng.randi_range(0, SKIN.size() - 1), "hair": rng.randi_range(0, HAIR.size() - 1),
		"top": rng.randi_range(0, CLOTH.size() - 1), "bot": rng.randi_range(0, CLOTH.size() - 1), "shoe": rng.randi_range(0, 2)}

func setup(c: Dictionary, shadows := true, crowd := false) -> Avatar:
	cfg = c
	var model: Node3D = (FEMALE if int(c.get("g", 0)) == 1 else MALE).instantiate()
	model.rotation.y = PI       # the models face +z; our forward is -z
	add_child(model)
	skel = _find_skeleton(model)
	var mats := {
		"Skin": SKIN[int(c.get("skin", 1)) % SKIN.size()], "Hair": HAIR[int(c.get("hair", 0)) % HAIR.size()],
		"Top": CLOTH[int(c.get("top", 2)) % CLOTH.size()], "TopArm": CLOTH[int(c.get("top", 2)) % CLOTH.size()],
		"Bottom": CLOTH[int(c.get("bot", 1)) % CLOTH.size()], "BotLeg": CLOTH[int(c.get("bot", 1)) % CLOTH.size()],
		"Shoe": [Color("222222"), Color("f2f2f2"), Color("6b3e1f")][int(c.get("shoe", 0)) % 3],
	}
	for mi in _meshes(model):
		if crowd and String(mi.name) != "Body_M":
			mi.visible = false; continue
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for s in mi.mesh.get_surface_count():
			var m: Material = mi.mesh.surface_get_material(s)
			if m and mats.has(m.resource_name):
				var nm: StandardMaterial3D = (m as StandardMaterial3D).duplicate()
				nm.albedo_color = mats[m.resource_name]
				nm.albedo_texture = null
				mi.set_surface_override_material(s, nm)
	if skel:
		_hair(int(c.get("g", 0)), HAIR[int(c.get("hair", 0)) % HAIR.size()], shadows)
		for i in skel.get_bone_count():
			var g := skel.get_bone_global_rest(i).basis.get_rotation_quaternion()
			bones[skel.get_bone_name(i)] = [i, skel.get_bone_rest(i).basis.get_rotation_quaternion(), g]
	return self

## hair: the models are bald (the old three.js avatar added hair in code), so attach a hair shape to the head bone
func _hair(g: int, col: Color, shadows: bool) -> void:
	var head := skel.find_bone("Head")
	if head < 0: return
	var att := BoneAttachment3D.new(); att.bone_name = "Head"; skel.add_child(att)
	var head_pos := skel.get_bone_global_rest(head).origin
	var m := StandardMaterial3D.new(); m.albedo_color = col; m.roughness = 0.85
	var cap := SphereMesh.new(); cap.radius = 0.118; cap.height = 0.2; cap.is_hemisphere = false; cap.material = m
	var mi := MeshInstance3D.new(); mi.mesh = cap; att.add_child(mi)
	# place it in model space above the head bone (bone axes vary, so work from the model's frame)
	mi.transform = skel.get_bone_global_rest(head).affine_inverse() * Transform3D(Basis.from_scale(Vector3(1.0, 0.8, 1.06)), head_pos + Vector3(0, 0.118, -0.014))
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if g == 1:   # longer hair at the back
		var back := SphereMesh.new(); back.radius = 0.11; back.height = 0.34; back.material = m
		var bi := MeshInstance3D.new(); bi.mesh = back; att.add_child(bi)
		bi.transform = skel.get_bone_global_rest(head).affine_inverse() * Transform3D(Basis.from_scale(Vector3(1.05, 1.0, 0.7)), head_pos + Vector3(0, 0.02, -0.07))
		bi.cast_shadow = mi.cast_shadow

func _find_skeleton(n: Node) -> Skeleton3D:
	if n is Skeleton3D: return n
	for c in n.get_children():
		var s := _find_skeleton(c)
		if s: return s
	return null

func _meshes(n: Node) -> Array:
	var out := []
	if n is MeshInstance3D: out.append(n)
	for c in n.get_children(): out.append_array(_meshes(c))
	return out

## turn a bone by an euler rotation given in the model's own axes (same convention as the three.js avatar)
func _rot(name: String, x: float, y := 0.0, z := 0.0) -> void:
	var b = bones.get(name)
	if b == null: return
	var qm := Quaternion.from_euler(Vector3(x, y, z))
	var rw: Quaternion = b[2]
	var qd := rw.inverse() * qm * rw
	skel.set_bone_pose_rotation(b[0], (b[1] as Quaternion) * qd)

const ARM := 0.38   # the models stand in a slight A-pose

## speed in m/s; state: "" | "air" | "sit" | "drive" | "wave" | "dance" | "cheer"
func animate(dt: float, speed: float, state := "") -> void:
	if skel == null: return
	t += dt
	var k: float = clamp(speed / 4.2, 0.0, 1.6)
	phase += dt * (2.2 + speed * 1.55) if speed > 0.15 else 0.0
	var s := sin(phase)
	var hip := s * 0.55 * minf(k, 1.2)
	var knee_l: float = maxf(0.0, sin(phase - 1.3)) * 0.9 * minf(k, 1.2)
	var knee_r: float = maxf(0.0, sin(phase - 1.3 + PI)) * 0.9 * minf(k, 1.2)
	var breathe := sin(t * 1.7) * 0.02
	var lean := -0.06 * k
	if speed <= 0.15: hip = 0.0; knee_l = 0.0; knee_r = 0.0
	match state:
		"sit", "drive":
			_rot("UpperLeg_L", -1.45); _rot("UpperLeg_R", -1.45); _rot("LowerLeg_L", 1.5); _rot("LowerLeg_R", 1.5)
			_rot("Foot_L", 0.0); _rot("Foot_R", 0.0)
			if state == "drive":
				_rot("UpperArm_L", -1.0, 0, ARM * 0.4); _rot("UpperArm_R", -1.0, 0, -ARM * 0.4); _rot("LowerArm_L", -0.5); _rot("LowerArm_R", -0.5)
			else:
				_rot("UpperArm_L", -0.3, 0, ARM); _rot("UpperArm_R", -0.3, 0, -ARM); _rot("LowerArm_L", -0.6); _rot("LowerArm_R", -0.6)
			_rot("Spine", 0.05 + breathe); _rot("Head", 0.0)
			return
		"air":
			_rot("UpperLeg_L", -0.5); _rot("UpperLeg_R", 0.2); _rot("LowerLeg_L", 0.8); _rot("LowerLeg_R", 0.4)
			_rot("UpperArm_L", 0, 0, ARM + 0.6); _rot("UpperArm_R", 0, 0, -ARM - 0.6)
			return
	_rot("UpperLeg_L", -hip); _rot("UpperLeg_R", hip)
	_rot("LowerLeg_L", knee_l); _rot("LowerLeg_R", knee_r)
	_rot("Foot_L", -( -hip + knee_l) * 0.45); _rot("Foot_R", -(hip + knee_r) * 0.45)
	_rot("Spine", lean + breathe, sin(phase) * 0.06 * k)
	_rot("Hips", 0, -sin(phase) * 0.08 * k)
	_rot("Head", -lean * 0.5 + sin(t * 0.7) * 0.03, sin(t * 0.37) * 0.08)
	var arm := hip * 0.9
	match state:
		"wave":
			_rot("UpperArm_R", 0, 0, -ARM - 2.5 + sin(t * 9.0) * 0.25); _rot("LowerArm_R", 0, 0, -0.4 + sin(t * 9.0) * 0.35)
			_rot("UpperArm_L", arm, 0, ARM); _rot("LowerArm_L", -0.2)
		"cheer":
			_rot("UpperArm_L", 0, 0, ARM + 2.6 + sin(t * 8.0) * 0.2); _rot("UpperArm_R", 0, 0, -ARM - 2.6 - sin(t * 8.0) * 0.2)
			_rot("LowerArm_L", 0, 0, 0.2); _rot("LowerArm_R", 0, 0, -0.2)
		"dance":
			var d := sin(t * 6.0)
			_rot("UpperArm_L", d * 0.6, 0, ARM + 1.2); _rot("UpperArm_R", -d * 0.6, 0, -ARM - 1.2)
			_rot("LowerArm_L", -1.0); _rot("LowerArm_R", -1.0)
			_rot("Hips", 0, d * 0.35); _rot("Spine", 0, -d * 0.2, d * 0.1)
			_rot("UpperLeg_L", -maxf(0.0, d) * 0.5); _rot("UpperLeg_R", -maxf(0.0, -d) * 0.5)
			_rot("LowerLeg_L", maxf(0.0, d) * 0.8); _rot("LowerLeg_R", maxf(0.0, -d) * 0.8)
		_:
			_rot("UpperArm_L", arm, 0, ARM + 0.05); _rot("UpperArm_R", -arm, 0, -ARM - 0.05)
			_rot("LowerArm_L", -0.25 - maxf(0.0, arm) * 0.4); _rot("LowerArm_R", -0.25 - maxf(0.0, -arm) * 0.4)
