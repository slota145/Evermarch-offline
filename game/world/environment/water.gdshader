shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, specular_schlick_ggx;
// Water (G1): moving ripples, fresnel, colour by depth and foam on the shores
// (from the depth buffer).

uniform vec3 shallow_color : source_color = vec3(0.32, 0.58, 0.66);
uniform vec3 deep_color : source_color = vec3(0.1, 0.25, 0.42);
uniform vec3 foam_color : source_color = vec3(0.92, 0.96, 0.98);
uniform float depth_range = 2.5;
uniform float foam_width = 0.18;
uniform float ripple = 0.35;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;

varying vec3 world_pos;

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

float waves(vec2 p, float t) {
	return vnoise(p * 0.45 + vec2(t * 0.12, t * 0.05)) * 0.6 + vnoise(p * 1.1 - vec2(t * 0.07, t * 0.15)) * 0.4;
}

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = world_pos.xz;
	float e = 0.25;
	float h = waves(p, TIME);
	float hx = waves(p + vec2(e, 0.0), TIME);
	float hz = waves(p + vec2(0.0, e), TIME);
	vec3 n = normalize(vec3((h - hx) * ripple / e * 0.5, 1.0, (h - hz) * ripple / e * 0.5));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	// Water depth below the surface along the view ray.
	float d = texture(depth_tex, SCREEN_UV).r;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	vec4 back = INV_PROJECTION_MATRIX * vec4(vec3(SCREEN_UV, d) * 2.0 - 1.0, 1.0);
#else
	vec4 back = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
#endif
	back.xyz /= back.w;
	float depth = max(0.0, VERTEX.z - back.z);
	float deep = smoothstep(0.0, depth_range, depth);
	vec3 col = mix(shallow_color, deep_color, deep);
	float foam_edge = foam_width * (0.6 + 0.8 * vnoise(p * 1.7 + TIME * 0.3));
	float foam = 1.0 - smoothstep(0.0, foam_edge, depth);
	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	ALBEDO = mix(col, foam_color, foam * 0.7);
	ALPHA = clamp(mix(0.55, 0.92, deep) + foam * 0.4 + fresnel * 0.2, 0.0, 1.0);
	ROUGHNESS = mix(0.06, 0.6, foam);
	SPECULAR = 0.6;
}
