// Decor drawn with imported models (rocks, logs, cacti, flowers...) or built in
// code (cattails): texture and/or vertex colour times a tint, cut-out leaves and a
// gentle sway in the wind. Models stand on the ground (local y = 0 stays still).

uniform vec4 tint : source_color = vec4(1.0);
uniform vec4 tint2 : source_color = vec4(1.0); // for faces with vertex alpha 0 (cliff caps)
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D cap_tex : filter_linear_mipmap, repeat_enable; // ground detail for cap faces
uniform bool use_cap_tex = false;
uniform bool hide_cap = false;
uniform bool use_tex = false;
uniform bool use_vertex_color = false;
uniform bool vertex_srgb = false; // colours painted as sRGB values (models from tools/models)
uniform float alpha_cut = 0.0;
uniform float sway = 0.0;
uniform float snow = 0.0; // white cover on faces looking up (snowy pines)
uniform float glow = 0.0; // own light of the surface (mythril metal), no light node
uniform vec2 wind_dir = vec2(0.8, 0.6);
uniform bool see_through = false; // trees: open a dithered window where they cover the player
global uniform vec3 player_pos;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	if (sway > 0.0) {
		vec3 origin = MODEL_MATRIX[3].xyz;
		float h = max(0.0, VERTEX.y);
		float phase = TIME * 1.3 + origin.x * 0.21 + origin.z * 0.17;
		float gust = sin(phase) * 0.7 + sin(phase * 2.1 + 0.9) * 0.3;
		vec3 local_dir = (inverse(MODEL_MATRIX) * vec4(wind_dir.x, 0.0, wind_dir.y, 0.0)).xyz;
		VERTEX += local_dir * gust * sway * h * h;
	}
}

void fragment() {
	// Perspective only: the sun's shadow pass is orthographic, shadows stay whole.
	if (see_through && PROJECTION_MATRIX[3][3] == 0.0) {
		vec3 pv = (VIEW_MATRIX * vec4(player_pos + vec3(0.0, 1.0, 0.0), 1.0)).xyz;
		if (VERTEX.z > pv.z + 0.6) { // this fragment is between the camera and the player
			float off = length(VERTEX.xy / -VERTEX.z - pv.xy / -pv.z) * -pv.z; // metres from the player on screen
			float keep = mix(0.12, 1.0, smoothstep(1.3, 3.0, off));
			ivec2 px = ivec2(FRAGCOORD.xy) & ivec2(3);
			int bayer = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)[px.x + px.y * 4];
			if (keep < (float(bayer) + 0.5) / 16.0) {
				discard;
			}
		}
	}
	vec4 c = tint;
	if (use_tex) {
		c *= texture(albedo_tex, UV);
	}
	if (use_vertex_color) {
		c.rgb *= vertex_srgb ? pow(COLOR.rgb, vec3(2.2)) : COLOR.rgb;
		if (hide_cap && COLOR.a < 0.9) {
			discard; // bare rock: no turf lip (alpha 0) and no earth under it (alpha 0.75)
		}
		if (COLOR.a < 0.5) {
			// Cap faces (the turf edge of a cliff): the biome's ground colour.
			c.rgb = tint2.rgb * (vertex_srgb ? pow(COLOR.rgb, vec3(2.2)) : COLOR.rgb);
			if (use_cap_tex) { // same tiling as terrain.gdshader (ground_tile default)
				c.rgb *= texture(cap_tex, world_pos.xz / 3.0).rgb * 2.0;
			}
			c.a = 1.0;
		}
	}
	if (c.a < alpha_cut) {
		discard;
	}
	if (alpha_cut > 0.0) {
		// Leaves take no shadows (leaf_model.gdshader): tufts looking up are brighter,
		// the ones looking down darker, so a crown keeps its shape.
		vec3 leaf_up = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz;
		c.rgb *= mix(0.62, 1.12, smoothstep(-0.6, 0.8, leaf_up.y));
	}
	if (!FRONT_FACING) {
		NORMAL = -NORMAL; // leaves seen from behind are lit like their front, not black
	}
	if (snow > 0.0) {
		vec3 up = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz;
		c.rgb = mix(c.rgb, vec3(0.9, 0.94, 0.98), snow * smoothstep(0.55, 0.9, up.y));
	}
	ALBEDO = c.rgb;
	EMISSION = c.rgb * glow;
	ROUGHNESS = 1.0;
	SPECULAR = 0.1;
}
