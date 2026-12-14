// Ambient particles of a biome (G3, BiomeAmbience): snowflakes, dust, falling leaves,
// butterflies, fireflies. All motion happens here, so they cost no script time and no
// particle system: every particle has a fixed random place in a box that is wrapped
// around the view (a particle leaving one side comes back on the other), plus a shared
// drift (wind, fall) and its own wandering.
// Per vertex: UV = corner of the particle's quad (-1..1; butterflies have a middle column 0),
// CUSTOM0 = xyz place in the box 0..1, w speed share; COLOR = r rank (shown when below `amount`),
// g colour pick, b phase, a size pick.

uniform vec3 box = vec3(30.0, 12.0, 24.0); // metres
uniform vec3 center = vec3(0.0); // world: middle of the box
uniform vec3 velocity = vec3(0.0); // m/s of all particles
uniform float speed_var = 0.3; // each one moves at 1 +- this share of it
uniform float now = 0.0; // seconds
uniform float amount = 0.0; // share of the particles shown
uniform vec2 size = vec2(0.05, 0.1); // half size in metres, smallest and largest
uniform float wander = 0.0; // metres a particle strays from its path
uniform float wander_speed = 1.0;
uniform int shape = 0; // 0 soft dot, 1 streak along the drift, 2 tumbling leaf, 3 butterfly, 4 glow
uniform float stretch = 1.0; // streak: length / width
uniform float spin = 0.0; // leaf: turns a second
uniform float flap = 0.0; // butterfly: wing beats a second
uniform float twinkle = 0.0; // glow: share of the brightness that pulses
uniform vec4 color_a : source_color = vec4(1.0);
uniform vec4 color_b : source_color = vec4(1.0);
uniform vec4 color_c : source_color = vec4(1.0);
uniform float alpha = 1.0;
uniform vec3 light : source_color = vec3(1.0); // daylight on particles that do not shine

varying vec2 quad;
varying vec4 tint;
varying float seed;

vec3 stray(float t, float ph) {
	return vec3(sin(t + ph) + 0.6 * sin(t * 2.3 + ph * 1.7),
		0.6 * sin(t * 0.7 + ph * 2.1) + 0.3 * sin(t * 1.9 + ph),
		cos(t * 1.1 + ph * 1.3) + 0.6 * sin(t * 1.9 + ph * 0.7));
}

void vertex() {
	quad = UV;
	seed = COLOR.b;
	float ph = COLOR.b * 41.0;
	float t = now * wander_speed * (0.7 + 0.6 * COLOR.a);
	vec3 p = CUSTOM0.xyz * box + velocity * (now * (1.0 + (CUSTOM0.w * 2.0 - 1.0) * speed_var)) + stray(t, ph) * wander;
	vec3 rel = fract((p - center) / box + 0.5) - 0.5;
	vec3 wp = center + rel * box;
	// Fades out towards the sides of the box, where it wraps.
	vec3 edge = smoothstep(vec3(0.5), vec3(0.4), abs(rel));
	float shown = step(COLOR.r, amount - 0.002) * edge.x * edge.y * edge.z;
	float s = mix(size.x, size.y, COLOR.a);
	vec3 cam_right = INV_VIEW_MATRIX[0].xyz;
	vec3 cam_up = INV_VIEW_MATRIX[1].xyz;
	float shade = 1.0;
	if (shape == 1) {
		vec3 dir = normalize(velocity + vec3(0.0001, 0.0, 0.0));
		vec3 side = normalize(cross(dir, INV_VIEW_MATRIX[3].xyz - wp));
		wp += (dir * UV.y * stretch + side * UV.x) * s;
	} else if (shape == 2) {
		// A leaf turning over its spine while the spine slowly swings round.
		float yaw = ph + now * 0.35;
		vec3 spine = vec3(cos(yaw), 0.0, sin(yaw));
		float turn = now * spin * 6.2832 * (0.5 + COLOR.a) + ph;
		vec3 across = cross(spine, vec3(0.0, 1.0, 0.0)) * cos(turn) + vec3(0.0, 1.0, 0.0) * sin(turn);
		wp += (spine * UV.x + across * UV.y * 0.6) * s;
		shade = 0.72 + 0.28 * abs(cos(turn));
	} else if (shape == 3) {
		// Heading: where its wandering takes it now; wings fold up around the body.
		vec3 ahead = stray(t + 0.25, ph) - stray(t, ph);
		vec3 fwd = normalize(vec3(ahead.x, 0.0, ahead.z) + vec3(0.0001, 0.0, 0.0));
		vec3 right = cross(fwd, vec3(0.0, 1.0, 0.0));
		float beat = sin(now * flap * 6.2832 + ph);
		float fold = 0.25 + 1.1 * (beat * 0.5 + 0.5);
		wp += (right * UV.x * cos(fold) + vec3(0.0, 1.0, 0.0) * abs(UV.x) * sin(fold) + fwd * UV.y * 0.75) * s;
		wp.y += beat * s * 0.25; // bobs with the beats
	} else {
		wp += (cam_right * UV.x + cam_up * UV.y) * s;
	}
	vec4 c = COLOR.g < 0.34 ? color_a : (COLOR.g < 0.67 ? color_b : color_c);
	if (shape == 4) {
		float pulse = 0.5 + 0.5 * sin(now * (1.3 + COLOR.a * 1.9) + ph);
		c.a *= 1.0 - twinkle * pulse;
	} else {
		c.rgb *= light * shade;
	}
	c.a *= alpha * shown;
	tint = c;
	if (c.a < 0.004) {
		wp = INV_VIEW_MATRIX[3].xyz; // hidden: a point at the camera, no pixels
	}
	VERTEX = (VIEW_MATRIX * vec4(wp, 1.0)).xyz;
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float a = 0.0;
	vec3 col = tint.rgb;
	if (shape == 0) {
		a = 1.0 - smoothstep(0.35, 1.0, length(quad));
	} else if (shape == 1) {
		a = (1.0 - smoothstep(0.2, 1.0, abs(quad.x))) * (1.0 - smoothstep(0.1, 1.0, abs(quad.y)));
	} else if (shape == 2) {
		// Pointed leaf with a darker midrib.
		float w = (1.0 - quad.x * quad.x) * 0.9;
		a = 1.0 - smoothstep(w - 0.12, w, abs(quad.y));
		col *= 1.0 - 0.3 * (1.0 - smoothstep(0.0, 0.14, abs(quad.y)));
	} else if (shape == 3) {
		// Two wings of two lobes each, a dark rim and body.
		vec2 q = vec2(abs(quad.x), quad.y);
		float fore = length((q - vec2(0.48, 0.3)) / vec2(0.5, 0.62));
		float hind = length((q - vec2(0.38, -0.42)) / vec2(0.4, 0.5));
		float d = min(fore, hind);
		a = 1.0 - smoothstep(0.9, 1.0, d);
		col *= mix(1.0, 0.3, smoothstep(0.62, 0.9, d));
		col = mix(col, vec3(0.1, 0.08, 0.07), 1.0 - smoothstep(0.05, 0.11, q.x));
		a = max(a, (1.0 - smoothstep(0.05, 0.11, q.x)) * (1.0 - smoothstep(0.6, 0.8, abs(quad.y))));
	} else {
		float d = length(quad);
		a = 1.0 - smoothstep(0.0, 1.0, d);
		a = a * a + 0.6 * (1.0 - smoothstep(0.0, 0.22, d)); // halo and a bright heart
	}
	ALBEDO = col;
	ALPHA = clamp(a, 0.0, 1.0) * tint.a;
}
