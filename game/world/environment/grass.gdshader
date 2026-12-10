shader_type spatial;
render_mode cull_disabled, diffuse_lambert_wrap, specular_disabled;
// Grass clumps (G1): per-instance colour (MultiMesh), darker at the roots, swaying
// in the wind, shrinking away at the edge of the field around the player.
// UV.y = 0 at the root, 1 at the tip.

uniform float wind = 0.12;
uniform vec2 wind_dir = vec2(0.8, 0.6);
uniform vec3 field_center = vec3(0.0);
uniform float field_radius = 0.0; // 0 = no fade (sector decor)
uniform vec3 fallback_color : source_color = vec3(0.4, 0.6, 0.3);
uniform bool use_instance_color = true;

varying vec3 tint;

vec3 to_linear(vec3 c) {
	return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c));
}
varying float tip;

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	tip = UV.y;
	tint = use_instance_color ? to_linear(COLOR.rgb) : fallback_color;
	float phase = TIME * 1.6 + origin.x * 0.31 + origin.z * 0.23;
	float gust = sin(phase) * 0.7 + sin(phase * 2.3 + 1.7) * 0.3;
	float bend = wind * gust * tip * tip;
	vec3 local_dir = (inverse(MODEL_MATRIX) * vec4(wind_dir.x, 0.0, wind_dir.y, 0.0)).xyz;
	VERTEX += local_dir * bend * 4.0;
	if (field_radius > 0.0) {
		float dist = length(origin.xz - field_center.xz);
		float s = 1.0 - smoothstep(field_radius * 0.7, field_radius, dist);
		VERTEX.y *= s;
		VERTEX.xz *= mix(0.2, 1.0, s);
	}
	NORMAL = vec3(0.0, 1.0, 0.0);
}

void fragment() {
	ALBEDO = tint * mix(0.5, 1.0, tip);
	ROUGHNESS = 1.0;
	BACKLIGHT = vec3(0.15) * tip;
}
