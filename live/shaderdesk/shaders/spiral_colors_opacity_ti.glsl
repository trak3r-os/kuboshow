// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a spiral pattern with varying colors and opacity based on time, using a combination of sine and cosine functions
float SEGMENT_TIME = 4.0;
const float PI = 3.1415926535;
#ifndef TAU
#define TAU 6.2831853071795864769252867665590
#endif
float segmentAngle;
float polySDFScale(vec2 uv, vec2 s, int V) {
    uv = uv*2.-1.;
    float a = atan(uv.x,uv.y)+PI;
    float r = length(uv);
    float v = TAU/float(V);
    float final = cos(floor(.3+a/v)*v-a)*r;
    return final;
}
vec2 rotate(vec2 st, float a) {
    st = mat2(cos(a),-sin(a),
              sin(a),cos(a))*(st-.5);
    return st+.5;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
    vec2 uv = (fragCoord.xy - iResolution.xy * .5) / iResolution.yy + 0.5;
    vec2 rot = rotate(uv, PI + (iTime * 0.075));
    uv = rot;
    float radius = length(uv);
    vec2 st = vec2(cos(7.0 / 360.0 + iTime), sin(7.0 / 360.0 - iTime)) * radius;
    st = max(min(st, 2.3 / st), st);
    vec3 color = vec3(0.0, st);
    float len = length(uv - 0.5);
    float poly = polySDFScale(
        uv,
        vec2(2.7),
        7
    );
    color.r = sin(len * 40.0 + poly * 40.0 * - 0.5);
    color.g += cos(len * 30.0 + poly * 60.0 * -sin((iTime / 5.0)));
    color.b += sin(len * 50.0 + poly * 50.0 * -sin((iTime / 5.0)));
    fragColor = vec4(color, 1.0);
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
