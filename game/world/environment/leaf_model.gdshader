shader_type spatial;
render_mode cull_disabled, diffuse_lambert_wrap, shadows_disabled;
// Leaves (cut-out surfaces of trees, bushes, flowers): the decor shader without
// received shadows, see SectorBuilder._model_material.
#include "decor_model.gdshaderinc"
