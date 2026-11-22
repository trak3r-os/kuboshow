// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a cog shape using Sweep Disk (SDF) with rotational and translational transformations
float sphereSDF(vec2 pos, float radius) {
    return length(pos) - radius;
}
float boxSDF(vec2 pos, vec2 size) {
    vec2 d = abs(pos) - size * 0.5;
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0);
}
vec2 rot(vec2 vec, float angle) {
    float c = cos(angle);
    float s = sin(angle);
    return vec2(vec.x *  c + vec.y * s,
                vec.x * -s + vec.y * c);
}
const float sectors = 8.0;
const float sectorSize = (3.14159 * 2.0) / sectors;
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord - iResolution.xy * 0.5) / iResolution.y;
    vec2 q = uv;
    float ang = iTime;
    q = rot(q, ang);
    float sector = round(atan(q.y, q.x) / sectorSize);
    ang = sector * sectorSize;
    vec2 rq = rot(q, ang);
    rq -= vec2(0.2, 0.0);
    float d = boxSDF(rq, vec2(0.04, 0.06)) - 0.025;
    d = min(d, abs(length(q) - 0.15) - 0.04);
    vec3 col = mix(vec3(uv, 0.0), vec3(1.0), smoothstep(2.0/iResolution.y, 0.0, d));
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
