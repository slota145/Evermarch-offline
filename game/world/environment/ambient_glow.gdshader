shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, shadows_disabled, depth_draw_never, skip_vertex_transform, fog_disabled;
// Ambient particles that shine (fireflies, glowing spores): additive, see the include.
#include "ambient_particles.gdshaderinc"
