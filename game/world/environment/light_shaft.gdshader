shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
// A shaft of sunlight (G3, LightShafts): soft, additive, fading in from the canopy and
// brightest low down, where it ends in a pool of light on the ground; slow streaks of dust.
// UV.y = 0 at the top (towards the sun), 1 at the foot.

uniform vec3 tint : source_color = vec3(1.0, 0.92, 0.7);
uniform float strength = 0.0;
instance uniform float fade = 1.0;
instance uniform float seed = 0.0;

void fragment() {
	float across = 1.0 - abs(UV.x * 2.0 - 1.0);
	across = across * across * (3.0 - 2.0 * across);
	float along = smoothstep(0.0, 0.55, UV.y) * (1.0 - smoothstep(0.7, 0.98, UV.y));
	float streak = 0.65 + 0.35 * sin(UV.x * 11.0 + seed * 5.0 + sin(TIME * 0.21 + seed) * 1.5);
	float pulse = 0.8 + 0.2 * sin(TIME * 0.37 + seed * 3.1);
	float facing = smoothstep(0.15, 0.6, abs(dot(NORMAL, VIEW))); // seen edge-on it would be a bright needle
	ALBEDO = tint * (strength * fade * across * along * streak * pulse * facing);
}
