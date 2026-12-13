## Sounds of the street, all made with earshot (MIT): city bed, rain, footsteps, horn, engine, crossing chirp, car door.
class_name Sfx
extends RefCounted

static var _steps := [preload("res://assets/sfx/step_1.ogg"), preload("res://assets/sfx/step_2.ogg"), preload("res://assets/sfx/step_3.ogg"), preload("res://assets/sfx/step_4.ogg")]
static var _engine: AudioStreamOggVorbis = preload("res://assets/sfx/engine.ogg")
static var _city: AudioStreamOggVorbis = preload("res://assets/sfx/city.ogg")
static var _rain: AudioStreamOggVorbis = preload("res://assets/sfx/rain.ogg")

static func step() -> AudioStream: return _steps[randi() % _steps.size()]
static func engine() -> AudioStream: _engine.loop = true; return _engine
static func city() -> AudioStream: _city.loop = true; return _city
static func rain() -> AudioStream: _rain.loop = true; return _rain
static func horn() -> AudioStream: return preload("res://assets/sfx/horn.ogg")
static func crossing() -> AudioStream: return preload("res://assets/sfx/crossing.ogg")
static func door() -> AudioStream: return preload("res://assets/sfx/door.ogg")
