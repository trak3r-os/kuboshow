// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a circle defined by three points using a signed distance function (SDF).
float xdot(vec2 a, vec2 b) {
    return a.x * b.y - a.y * b.x;
}
float ndot(vec2 a, vec2 b) {
    return a.x * b.x - a.y * b.y;
}
float SDF_circle_by_three_points(vec2 p, vec2 A, vec2 B, vec2 C) {
    vec2 AB0 = .5 * (A + B);
    vec2 BC0 = .5 * (B + C);
    vec2 AB1 = AB0 + vec2(-(B - A).y, (B - A).x);
    vec2 BC1 = BC0 + vec2(-(C - B).y, (C - B).x);
    vec2 da = AB0 - AB1;
    vec2 db = BC0 - BC1;
    float the = xdot(da, db);
    if (the == 0.) {          return 1. / 0.;      } /* colinear points */
    vec2 D = vec2(xdot(AB0, AB1), xdot(BC0, BC1));
    vec2 center = vec2(ndot(D, vec2(db.x, da.x)), ndot(D, vec2(db.y, da.y))) / the;
    return  (length(p - center) - length(A - center));
 }
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord) {
    vec2 p = (fragCoord * 2.0 - iResolution.xy) / iResolution.y;
    float r = 1.;
    vec2 A = vec2(sin(iTime / 3.), cos(iTime / 7.));
    vec2 B = vec2(sin(iTime / 7.), cos(iTime / 3.));
    vec2 C = vec2(sin(iTime / -3.), cos(iTime));
    float d = SDF_circle_by_three_points(p, A, B, C);
    d = min(d, abs(length(p - A) - .03) * 2.);
    d = min(d, abs(length(p - B) - .02) * 2.);
    d = min(d, abs(length(p - C) - .03) * 2.);
    vec3 col = vec3(1.0) - sign(d) * vec3(0.1, 0.4, 0.7);
    col *= 1.0 - exp(-2.0 * abs(d));
    col *= 0.8 + 0.2 * cos(128.0 * abs(d));
    col = mix(col, vec3(1.0), 1.0 - smoothstep(0.0, 0.015, abs(d)));
    fragColor = vec4(col, 1.0);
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
