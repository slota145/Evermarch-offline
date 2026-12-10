class_name EnvTextures
extends RefCounted
## Shared seamless noise textures for the world shaders (G1). Shaders sample them
## with coordinates relative to `uv_origin` (see `origin_for`), so the numbers stay
## small: phones lose precision on large world coordinates (blocky water).

## Every texture repeat used by the shaders divides this (metres).
const PERIOD := 96.0

static var _noise: NoiseTexture2D
static var _normal: NoiseTexture2D
static var _ground: Texture2DArray
const GROUND_ROOT := "res://assets/terrain/"


## Soft fbm noise (red channel), tiles seamlessly.
static func noise() -> NoiseTexture2D:
	if _noise == null:
		_noise = _make(false)
	return _noise


## The same noise as a normal map (water ripples).
static func normal() -> NoiseTexture2D:
	if _normal == null:
		_normal = _make(true)
	return _normal


## Ground detail layers (assets/terrain/<name>.png, made by tools/textures/gen_ground.py)
## as one texture array with mipmaps. Each layer is detail around 0.5 grey.
static func ground(layers: Array[String]) -> Texture2DArray:
	if _ground == null:
		var images: Array[Image] = []
		for layer in layers:
			var tex := load(GROUND_ROOT + layer + ".png") as Texture2D
			var img: Image = tex.get_image() if tex else Image.create_empty(64, 64, false, Image.FORMAT_RGB8)
			if tex == null:
				img.fill(Color(0.5, 0.5, 0.5))
			if img.is_compressed():
				img.decompress()
			img.convert(Image.FORMAT_RGB8)
			if not images.is_empty() and img.get_size() != images[0].get_size():
				img.resize(images[0].get_width(), images[0].get_height())
			img.generate_mipmaps()
			images.append(img)
		_ground = Texture2DArray.new()
		_ground.create_from_images(images)
	return _ground


static func _make(as_normal: bool) -> NoiseTexture2D:
	var fnl := FastNoiseLite.new()
	fnl.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	fnl.frequency = 0.016
	fnl.fractal_type = FastNoiseLite.FRACTAL_FBM
	fnl.fractal_octaves = 4
	fnl.seed = 1337
	var t := NoiseTexture2D.new()
	t.width = 256
	t.height = 256
	t.seamless = true
	t.seamless_blend_skirt = 0.15
	t.generate_mipmaps = true
	t.noise = fnl
	if as_normal:
		t.as_normal_map = true
		t.bump_strength = 6.0
	return t


## Texture origin near `pos`: a multiple of PERIOD, so the pattern never jumps.
static func origin_for(pos: Vector3) -> Vector2:
	return Vector2(floorf(pos.x / PERIOD), floorf(pos.z / PERIOD)) * PERIOD
