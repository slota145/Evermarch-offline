shader_type spatial;
// Armour pieces of assets/characters/player.glb, painted in vertex colours by tools/models/gen_human.py and
// recoloured per tier (CharacterModel.armor_paint, D-399): U of a face is the index of its look, and the look's
// colour is multiplied by mul[look]. Otherwise lit as CharacterModel.paint (the StandardMaterial3D of the body).
render_mode diffuse_lambert_wrap, specular_schlick_ggx;

uniform vec3 mul[48];
uniform vec3 tint = vec3(1.0);

varying vec3 paint;

void vertex() {
	// Faces are flat-painted, so a face's corners share the look: worked out once per vertex.
	paint = COLOR.rgb * mul[clamp(int(UV.x + 0.5), 0, 47)] * tint;
}

void fragment() {
	ALBEDO = paint;
	ROUGHNESS = 0.95;
	SPECULAR = 0.15;
	METALLIC = 0.0;
}
