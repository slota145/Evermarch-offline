shader_type spatial;
render_mode cull_disabled;
// Cliff walls: the decor shader with the terrain's plain diffuse light, so the turf
// lip of a wall is lit exactly like the ground it continues (at any hour).
#include "decor_model.gdshaderinc"
