// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that tiles a gingham pattern with a kaleidoscope effect using rotational and reflective distortions.
#define RAD (3.1415/180.0)
void rot(inout vec2 p, float rad) {
 p *= mat2(
     cos(rad),
     -sin(rad),
     sin(rad),
     cos(rad));
}
vec4 shapes(vec2 p) {
return vec4(
    smoothstep(0.0, 0.01, p),
    smoothstep(0.0, 0.01, p).y,
    1.0);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
	vec2 uv = fragCoord/iResolution.y;
    vec2 mouse = iMouse.xy / iResolution.y;
    float sc = 7.0 - abs(sin(iTime*3.14159/15.)*3.0);
    vec2 p = uv*sc - mouse * sc + 0.5;
    rot(p, sin(cos(iTime/ 20.0)));
    vec2 reflect = vec2(1.0);
    if (mod(p.x, 2.0) > 1.0) {
        reflect.x = -1.0;
    } if (mod(p.y, 2.0) > 1.0) {
        reflect.y = -1.0;
    }
    p = fract(p) - 0.5;
    p *= reflect;
    rot(p, iTime);
    vec4 c = shapes(p);
    for (int i = 0; i < 4; i++) {
    rot(p, radians(15.0));
    c = mix(c, shapes(p), 0.4);
    }
    fragColor=(c);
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
