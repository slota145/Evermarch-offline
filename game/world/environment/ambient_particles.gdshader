shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, depth_draw_never, skip_vertex_transform;
// Ambient particles that do not shine: snow, dust, leaves, butterflies (see the include).
#include "ambient_particles.gdshaderinc"
