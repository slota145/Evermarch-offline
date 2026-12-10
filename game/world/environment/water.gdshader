shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, specular_schlick_ggx;
// Water (G1), stylised like the concept art: clear turquoise shallows showing the
// bottom, teal to deep blue further out, a broken foam line on the shore with
// ripples running in, sparse white crests and sharp sun glints. Noise is sampled
// relative to `uv_origin` (exact on phones).

uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform vec2 uv_origin = vec2(0.0);
uniform vec3 shallow_color : source_color = vec3(0.34, 0.72, 0.68);
uniform vec3 mid_color : source_color = vec3(0.14, 0.5, 0.58);
uniform vec3 deep_color : source_color = vec3(0.07, 0.28, 0.46);
uniform vec3 foam_color : source_color = vec3(0.94, 0.97, 0.97);

varying highp vec2 rel;

void vertex() {
	rel = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz - uv_origin;
}

void fragment() {
	highp float t = TIME;
	vec2 uv1 = rel / 24.0 + t * vec2(0.010, 0.004);
	vec2 uv2 = rel / 12.0 - t * vec2(0.006, 0.011);
	vec3 n = normalize((texture(normal_tex, uv1).rgb * 2.0 - 1.0) + (texture(normal_tex, uv2).rgb * 2.0 - 1.0));
	NORMAL_MAP = n * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 0.35;
	// Water depth along the view ray, from the depth buffer.
	highp float d = texture(depth_tex, SCREEN_UV).r;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	highp vec4 back = INV_PROJECTION_MATRIX * vec4(vec3(SCREEN_UV, d) * 2.0 - 1.0, 1.0);
#else
	highp vec4 back = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
#endif
	back.xyz /= back.w;
	float depth = max(0.0, VERTEX.z - back.z);
	vec3 col = mix(shallow_color, mid_color, smoothstep(0.0, 0.9, depth));
	col = mix(col, deep_color, smoothstep(0.9, 2.6, depth));
	float alpha = mix(0.3, 0.94, smoothstep(0.0, 1.6, depth));
	// Shore: a broken foam line, ripples running towards the land.
	float nz = texture(noise_tex, rel / 8.0 + t * 0.015).r;
	float edge = 1.0 - smoothstep(0.02, 0.05 + nz * 0.07, depth);
	float wave = fract(t * 0.16 + nz * 0.5);
	float ring = (1.0 - smoothstep(0.0, 0.035, abs(depth - (1.0 - wave) * 0.55))) * wave * step(0.5, nz);
	// Open water: thin white crests where two moving noises meet.
	float c1 = texture(noise_tex, rel / 12.0 + t * vec2(0.020, -0.008)).r;
	float c2 = texture(noise_tex, rel / 6.0 - t * vec2(0.012, 0.018)).r;
	float patches = smoothstep(0.52, 0.68, texture(noise_tex, rel / 48.0 + t * vec2(0.004, 0.002)).r);
	float crest = (1.0 - smoothstep(0.0, 0.035, abs(c1 - c2))) * smoothstep(0.4, 1.2, depth) * patches * 0.6;
	float foam = clamp(edge + ring * 0.7 + crest, 0.0, 1.0);
	ALBEDO = mix(col, foam_color, foam);
	ALPHA = clamp(max(alpha, foam * 0.95), 0.0, 1.0);
	ROUGHNESS = mix(0.05, 0.6, foam);
	SPECULAR = 0.55;
}
