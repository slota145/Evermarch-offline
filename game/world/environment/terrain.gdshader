shader_type spatial;
// Terrain (G1), painted look of the concept art: vertex colours from the sector
// builder (biome, roads, zones) with large warm/cool patches, fine grain, and light
// layered stone on steep faces. Noise comes from a texture sampled relative to
// `uv_origin` (small numbers: exact on phones too).

uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
// Ground detail layers (grass, path, rock, sand, clay, snow, mud, moss): each is
// detail around 0.5 grey that multiplies the vertex colour, weighted per vertex
// (CUSTOM0 / CUSTOM1). One tile covers `ground_tile` metres (must divide the 96 m
// period, or the pattern jumps when uv_origin moves).
uniform sampler2DArray ground_tex : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float detail_strength = 1.0;
uniform float ground_tile = 3.0;
uniform vec2 uv_origin = vec2(0.0);
uniform vec3 stone_light : source_color = vec3(0.66, 0.61, 0.52);
uniform vec3 stone_dark : source_color = vec3(0.42, 0.38, 0.33);
// Baked ambient occlusion (G3) in the vertex colour's alpha: hollows, feet of walls
// and contact shade around trunks and rocks. `ao_light` is the share of sunlight it
// also takes (seen from above, ambient alone would barely show it).
uniform float ao_strength = 1.0;
uniform float ao_light = 0.7;

varying highp vec2 rel;
varying highp float world_y;
varying vec3 world_normal;
varying vec4 layers_a;
varying vec4 layers_b;

vec3 to_linear(vec3 c) {
	return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c));
}

void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	rel = w.xz - uv_origin;
	world_y = w.y;
	world_normal = normalize(mat3(MODEL_MATRIX) * NORMAL);
	layers_a = CUSTOM0;
	layers_b = CUSTOM1;
}

void fragment() {
	vec3 base = to_linear(COLOR.rgb);
	float big = texture(noise_tex, rel / 96.0).r;
	float mid = texture(noise_tex, rel / 24.0).r;
	float fine = texture(noise_tex, rel / 6.0).r;
	// Grassy ground: sunlit yellow-green and cool blue-green patches, like brush strokes.
	float green = clamp((base.g - max(base.r, base.b)) * 8.0, 0.0, 1.0);
	vec3 warm = base * vec3(1.1, 1.06, 0.8);
	vec3 cool = base * vec3(0.74, 0.88, 0.86);
	vec3 painted = mix(cool, warm, smoothstep(0.38, 0.62, big));
	vec3 col = mix(base * (0.92 + 0.16 * big), painted, green);
	col *= 0.9 + 0.2 * mid;
	// Ground detail: only layers present here are sampled (gradients taken outside
	// the branches, so mip levels stay right at layer borders).
	vec2 guv = rel / ground_tile;
	vec2 gdx = dFdx(guv);
	vec2 gdy = dFdy(guv);
	vec3 detail = vec3(0.0);
	float covered = 0.0;
	for (int i = 0; i < 8; i++) {
		float w = i < 4 ? layers_a[i] : layers_b[i - 4];
		if (w > 0.02) {
			detail += w * textureGrad(ground_tex, vec3(guv, float(i)), gdx, gdy).rgb;
			covered += w;
		}
	}
	detail = covered > 0.0 ? detail / covered * 2.0 : vec3(1.0);
	col *= mix(vec3(1.0), detail, detail_strength);
	// Steep faces: stone blocks with dark joints (rows of offset blocks along the face).
	float steep = 1.0 - smoothstep(0.4, 0.62, world_normal.y);
	if (steep > 0.0) {
		vec2 side = normalize(vec2(-world_normal.z, world_normal.x) + vec2(0.0001));
		vec2 block = vec2(dot(rel, side) / 1.7, world_y / 0.95);
		float row = floor(block.y);
		block.x += row * 0.5 + texture(noise_tex, vec2(row * 0.13, 0.5)).r * 0.6;
		vec2 cell = floor(block);
		vec2 f = fract(block);
		float joint = min(min(f.x, 1.0 - f.x) * 1.7, min(f.y, 1.0 - f.y));
		float tone = texture(noise_tex, cell * vec2(0.071, 0.113)).r;
		vec3 stone = mix(stone_dark, stone_light, smoothstep(0.3, 0.7, tone)) * (0.9 + 0.2 * fine);
		stone *= mix(0.55, 1.0, smoothstep(0.02, 0.09, joint));
		stone *= mix(0.92, 1.08, smoothstep(0.6, 1.0, f.y)); // lit upper edge of each block
		col = mix(col, stone, steep * 0.92);
	}
	ALBEDO = col;
	AO = mix(1.0, COLOR.a, ao_strength);
	AO_LIGHT_AFFECT = ao_light;
	ROUGHNESS = 0.95;
	SPECULAR = 0.12;
}
