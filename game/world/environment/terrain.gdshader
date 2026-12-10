shader_type spatial;
// Terrain (G1): vertex colours from the sector builder (biome, roads, zones, cliffs)
// plus cheap procedural detail in world space: soft patches, speckles and rock strata.

uniform float detail_strength = 0.1;
uniform float speckle_strength = 0.06;

varying vec3 world_pos;
varying vec3 world_normal;

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

vec3 to_linear(vec3 c) {
	return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c));
}

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 base = to_linear(COLOR.rgb);
	vec2 p = world_pos.xz;
	float patches = vnoise(p * 0.18) * 0.6 + vnoise(p * 0.55) * 0.4;
	float speck = vnoise(p * 3.1);
	float shade = 1.0 + (patches - 0.5) * 2.0 * detail_strength + (speck - 0.5) * 2.0 * speckle_strength;
	// Steep faces: horizontal strata like layered rock.
	float steep = 1.0 - smoothstep(0.55, 0.85, world_normal.y);
	float strata = sin(world_pos.y * 4.0 + vnoise(p * 0.7) * 3.0) * 0.5 + 0.5;
	shade *= 1.0 - steep * strata * 0.14;
	// Greenish ground gets a hint of warm/cool variation (dry and lush tufts).
	float green = clamp((base.g - max(base.r, base.b)) * 6.0, 0.0, 1.0);
	vec3 tint = mix(vec3(1.06, 1.02, 0.9), vec3(0.92, 1.04, 0.96), vnoise(p * 0.09));
	ALBEDO = base * shade * mix(vec3(1.0), tint, green);
	ROUGHNESS = 0.95;
	SPECULAR = 0.15;
}
