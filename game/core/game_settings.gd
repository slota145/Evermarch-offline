class_name GameSettings
extends RefCounted
## Player-facing settings with validation. Persistence lives in the Settings autoload.

const LANGUAGES: PackedStringArray = ["pl", "en"]

const PITCH_MIN := 30.0
const PITCH_MAX := 75.0
const UI_SCALE_MIN := 0.75
const UI_SCALE_MAX := 1.5
const MINIMAP_SCALE_MIN := 0.7
const MINIMAP_SCALE_MAX := 1.6
const GRAPHICS_QUALITIES: PackedStringArray = ["low", "medium", "high"]

## Camera pitch in degrees below horizon (higher = more top-down).
var camera_pitch: float = 50.0:
	set(v):
		camera_pitch = clampf(v, PITCH_MIN, PITCH_MAX)
var ui_scale: float = 1.0:
	set(v):
		ui_scale = clampf(v, UI_SCALE_MIN, UI_SCALE_MAX)
## Minimap size relative to the default (HUD).
var minimap_scale: float = 1.0:
	set(v):
		minimap_scale = clampf(v, MINIMAP_SCALE_MIN, MINIMAP_SCALE_MAX)
var language: String = "pl":
	set(v):
		language = v if v in LANGUAGES else "en"
## Virtual joystick: "auto" (only on touch screens), "on", "off".
var joystick_mode: String = "auto":
	set(v):
		joystick_mode = v if v in ["auto", "on", "off"] else "auto"
## Combat effects: "high" (meshes + particles) or "low" (meshes only, for weak phones).
var fx_quality: String = "high":
	set(v):
		fx_quality = v if v in ["high", "low"] else "high"
## World graphics (G3): "low" (no shadows, no sun shafts), "medium" (soft shadows,
## shafts; safe for a mid-range phone) or "high" (sharper, farther shadows, SSAO).
var graphics_quality: String = "medium":
	set(v):
		graphics_quality = v if v in GRAPHICS_QUALITIES else "medium"


func to_dict() -> Dictionary:
	return {
		"camera_pitch": camera_pitch,
		"ui_scale": ui_scale,
		"minimap_scale": minimap_scale,
		"language": language,
		"joystick_mode": joystick_mode,
		"fx_quality": fx_quality,
		"graphics_quality": graphics_quality,
	}


func from_dict(d: Dictionary) -> void:
	camera_pitch = float(d.get("camera_pitch", camera_pitch))
	ui_scale = float(d.get("ui_scale", ui_scale))
	minimap_scale = float(d.get("minimap_scale", minimap_scale))
	language = str(d.get("language", language))
	joystick_mode = str(d.get("joystick_mode", joystick_mode))
	fx_quality = str(d.get("fx_quality", fx_quality))
	graphics_quality = str(d.get("graphics_quality", graphics_quality))
