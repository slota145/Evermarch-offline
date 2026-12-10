shader_type spatial;
render_mode diffuse_lambert_wrap;
// Decor (bushes, tree crowns, reeds...): flat colour with a little light variation
// and a gentle sway in the wind; the higher the vertex (local y), the more it moves.

uniform vec3 albedo : source_color = vec3(0.4, 0.55, 0.3);
uniform float sway = 0.05;
uniform float pivot_y = -1.0; // local height that stays still
uniform vec2 wind_dir = vec2(0.8, 0.6);

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	float h = max(0.0, VERTEX.y - pivot_y);
	float phase = TIME * 1.3 + origin.x * 0.21 + origin.z * 0.17;
	float gust = sin(phase) * 0.7 + sin(phase * 2.1 + 0.9) * 0.3;
	vec3 local_dir = (inverse(MODEL_MATRIX) * vec4(wind_dir.x, 0.0, wind_dir.y, 0.0)).xyz;
	VERTEX += local_dir * gust * sway * h;
}

void fragment() {
	ALBEDO = albedo;
	ROUGHNESS = 1.0;
	SPECULAR = 0.1;
}
