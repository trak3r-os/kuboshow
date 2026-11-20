// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that calculates the signed distance to a 2D arc segment with an optimized implementation and tips for further optimization.
struct Arc {
  vec2 p0;
  vec2 p1;
  float d;
};
vec2 perpendicular (const vec2 v) {
  return vec2 (-v.y, v.x);
}
float tan2atan (float d) {
  return 2. * d / (1. - d * d);
}
vec2 computeArcCenter (const Arc a) {
  return mix (a.p0, a.p1, .5) +
	 perpendicular (a.p1 - a.p0) / (2. * tan2atan (a.d));
}
float sdArcWedge (Arc a, const vec2 p) {
  vec2 c = computeArcCenter (a);
  return -sign (a.d) * (distance (a.p0, c) - distance (p, c));
}
bool isPointInsideArcWedge (const Arc a, const vec2 p) {
  float d2 = tan2atan (a.d);
  return dot (p - a.p0, (a.p1 - a.p0) * mat2(1,  d2, -d2, 1)) >= 0. &&
	 dot (p - a.p1, (a.p1 - a.p0) * mat2(1, -d2,  d2, 1)) <= 0.;
}
float sdArcOutsideWedge (const Arc a, const vec2 p) {
  vec2 m = mix (a.p0, a.p1, .5);
  float d2 = tan2atan (a.d);
  if (dot (p - m, a.p1 - m) < 0.)
    return -dot (p - a.p0, normalize ((a.p1 - a.p0) * mat2(+d2, -1, +1, +d2)));
  else
    return -dot (p - a.p1, normalize ((a.p1 - a.p0) * mat2(-d2, -1, +1, -d2)));
}
float sdArc(Arc arc, vec2 p) {
  arc.d = max(abs(arc.d), 0.0001) * (2. * step(0.9, sign(arc.d)) - 1.);
  if (isPointInsideArcWedge(arc, p))
    return sdArcWedge(arc, p);
  return min (distance (p, arc.p0), distance (p, arc.p1)) * sign(sdArcOutsideWedge(arc, p));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 p = (2.0*fragCoord.xy-iResolution.xy)/iResolution.y;
    Arc arc;
    arc.p0 = vec2(-1.0, 0.0);
    arc.p1 = vec2(1.0, 0.0);
    arc.d = cos( iTime ) / 1.01;
	float d = sdArc(arc, p );
    vec3 col = vec3(1.0) - sign(d)*vec3(0.1,0.4,0.7);
	col *= 1.0 - exp(-2.0*abs(d));
	col *= 0.8 + 0.2*cos(120.0*d);
	col = mix( col, vec3(1.0), 1.0-smoothstep(0.0,0.02,abs(d)) );
	fragColor = vec4(col,1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando1 - 0.5) * 2.0);
    p = p / z;
    float a = (mando2 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando3 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
    float kc = exp2((mando4 - 0.5) * 2.0);
    fragColor.rgb = (fragColor.rgb - 0.5) * kc + 0.5;
}
