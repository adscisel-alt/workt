// Woda Nilu: dwie przesuwające się mapy normalnych + prosty efekt Fresnela.
// Działa w rendererze Compatibility (OpenGL) i Forward+.
shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;

uniform sampler2D normal_a : hint_normal, repeat_enable, filter_linear_mipmap;
uniform sampler2D normal_b : hint_normal, repeat_enable, filter_linear_mipmap;
uniform vec3 color_deep : source_color = vec3(0.07, 0.20, 0.22);
uniform vec3 color_shallow : source_color = vec3(0.22, 0.42, 0.40);
uniform vec3 color_sky : source_color = vec3(0.62, 0.74, 0.86);
uniform float tile = 0.035;
uniform float flow = 0.012;
uniform float opacity = 0.93;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 uv = world_pos.xz * tile;
	vec3 na = texture(normal_a, uv + vec2(0.3, 1.0) * TIME * flow).rgb;
	vec3 nb = texture(normal_b, uv * 1.9 + vec2(-0.6, 0.8) * TIME * flow * 1.6).rgb;
	NORMAL_MAP = mix(na, nb, 0.5);
	NORMAL_MAP_DEPTH = 0.55;
	float fres = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 3.0);
	vec3 base = mix(color_deep, color_shallow, 0.35 + 0.3 * (na.r - 0.5));
	ALBEDO = mix(base, color_sky, fres * 0.75);
	ROUGHNESS = 0.08;
	METALLIC = 0.0;
	SPECULAR = 0.7;
	ALPHA = mix(opacity, 1.0, fres);
}
