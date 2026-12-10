shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, specular_schlick_ggx;
// Water (G1), stylised like the concept art: clear turquoise shallows showing the
// bottom, teal to deep blue further out, a broken foam line on the shore with
// ripples running in, sparse white crests and sharp sun glints. Noise is sampled
// relative to `uv_origin` (exact on phones).

uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
// Per-biome looks (G2): vertex colour = weights of ice (r), swamp (g), oasis (b);
// plain water is what remains. detail_tex: r ice cracks, g frost, b duckweed.
uniform sampler2D detail_tex : filter_linear_mipmap, repeat_enable;
uniform vec3 swamp_shallow : source_color = vec3(0.27, 0.33, 0.13);
uniform vec3 swamp_deep : source_color = vec3(0.07, 0.13, 0.07);
uniform vec3 duckweed_color : source_color = vec3(0.44, 0.62, 0.17);
uniform vec3 oasis_shallow : source_color = vec3(0.5, 0.9, 0.78);
uniform vec3 oasis_deep : source_color = vec3(0.05, 0.5, 0.66);
uniform vec3 ice_color : source_color = vec3(0.5, 0.74, 0.88);
uniform vec3 ice_deep : source_color = vec3(0.26, 0.5, 0.76);
uniform vec3 frost_color : source_color = vec3(0.84, 0.9, 0.96);
uniform vec2 uv_origin = vec2(0.0);
uniform vec3 shallow_color : source_color = vec3(0.34, 0.72, 0.68);
uniform vec3 mid_color : source_color = vec3(0.14, 0.5, 0.58);
uniform vec3 deep_color : source_color = vec3(0.07, 0.28, 0.46);
uniform vec3 foam_color : source_color = vec3(0.94, 0.97, 0.97);

varying highp vec2 rel;
varying vec3 kind;

void vertex() {
	kind = COLOR.rgb;
	rel = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz - uv_origin;
}

void fragment() {
	highp float t = TIME;
	vec2 uv1 = rel / 24.0 + t * vec2(0.010, 0.004);
	vec2 uv2 = rel / 12.0 - t * vec2(0.006, 0.011);
	vec3 n = normalize((texture(normal_tex, uv1).rgb * 2.0 - 1.0) + (texture(normal_tex, uv2).rgb * 2.0 - 1.0));
	NORMAL_MAP = n * 0.5 + 0.5;
	float ice = kind.r;
	float swamp = kind.g;
	float oasis = kind.b;
	NORMAL_MAP_DEPTH = 0.35 * (1.0 - ice) * (1.0 - 0.6 * swamp);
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
	if (oasis > 0.01) { // clear turquoise, the sandy bottom shows through further out
		vec3 oc = mix(oasis_shallow, oasis_deep, smoothstep(0.3, 2.8, depth));
		col = mix(col, oc, oasis);
		alpha = mix(alpha, mix(0.22, 0.86, smoothstep(0.0, 2.4, depth)), oasis);
	}
	if (swamp > 0.01) { // murky green, hides the bottom quickly
		vec3 sc = mix(swamp_shallow, swamp_deep, smoothstep(0.0, 1.1, depth));
		col = mix(col, sc, swamp);
		alpha = mix(alpha, mix(0.62, 0.97, smoothstep(0.0, 0.7, depth)), swamp);
	}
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
	float foam = clamp(edge + ring * 0.7 + crest, 0.0, 1.0) * (1.0 - 0.85 * swamp);
	col = mix(col, foam_color, foam);
	alpha = max(alpha, foam * 0.95);
	float rough = mix(0.05, 0.6, foam);
	if (swamp > 0.01) { // duckweed: drifting patches of small leaves, thicker near the shore
		float cover = texture(noise_tex, rel / 32.0 + t * vec2(0.002, 0.001)).r;
		float near = 1.0 - smoothstep(0.2, 1.4, depth);
		float mask = smoothstep(0.62 - 0.3 * near, 0.74 - 0.3 * near, cover);
		float weed = texture(detail_tex, rel / 4.0 + t * vec2(0.004, 0.002)).b * mask * swamp;
		col = mix(col, duckweed_color * (0.8 + 0.4 * cover), weed);
		alpha = max(alpha, weed);
		rough = mix(rough, 0.9, weed);
	}
	if (ice > 0.01) { // frozen: pale ice, white cracks, frost on the shore and in blotches
		vec3 det = texture(detail_tex, rel / 8.0).rgb;
		float tone = texture(noise_tex, rel / 48.0).r;
		vec3 ic = mix(ice_color, ice_deep, smoothstep(0.1, 1.2, depth) * 0.8) * (0.9 + 0.2 * tone);
		ic = mix(ic, frost_color, det.r * 0.85);
		float rim = 1.0 - smoothstep(0.02, 0.08 + 0.14 * nz, depth);
		float frost = clamp(rim + det.g * smoothstep(0.4, 0.6, tone) * 0.8, 0.0, 1.0);
		ic = mix(ic, frost_color, frost);
		col = mix(col, ic, ice);
		alpha = mix(alpha, 0.97, ice);
		rough = mix(rough, mix(0.12, 0.85, frost), ice);
	}
	ALBEDO = col;
	ALPHA = clamp(alpha, 0.0, 1.0);
	ROUGHNESS = rough;
	SPECULAR = 0.55;
}
