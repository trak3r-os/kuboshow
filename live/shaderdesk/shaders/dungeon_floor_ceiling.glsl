// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that draws the floor and ceiling of a dungeon crawler with a procedural tileable texture using Perlin noise.
vec3 c1 = vec3(0.8, 0.3, 0.2);
vec3 c2 = vec3(0.4, 0.7, 0.7);
void mainImage_orig(out vec4 fragCol, in vec2 fragPos)
{
    float s = 4.;
    float res = 32.0;
    float rot = iTime * 0.2;
    float camX = iTime * 0.2;
    float camZ = -iTime * 0.2;
    vec2 uv = fragPos/iResolution.xy*2. - 1.;
    uv.y *= 2.*(uv.y/abs(uv.y));
    uv.y = floor(uv.y * res) / res;
    res *= 2.0*(iResolution.x / iResolution.y);
    uv.x = floor(uv.x * res) / res;
    float x = uv.x / uv.y;
    float z = 1. / uv.y;
    float ox = x;
    x = x * cos(rot) + z * sin(rot);
    z = ox * sin(rot) - z * cos(rot);
    float rx = x;
    float rz = z;
    x += camX;
    z += camZ;
    vec3 col = vec3(0.0);
    float a = floor(mod(s*x, 2.)) + floor(mod(s*z, 2.));
    a = clamp(a, 0., 1.);
    float b = floor(mod(s*x + 1., 2.)) + floor(mod(s*z + 1., 2.));
    b = clamp(b, 0., 1.);
    a *= b;
    col.rgb += c1*mod(s*z,1.) * a;
    col.rgb += c1*mod(s*x,1.) * a;
    col.rgb += c2*mod(s*z,1.) * (1. - a);
    col.rgb += c2*mod(s*x,1.) * (1. - a);
    float d = sqrt(rx*rx + rz*rz);
    col.rgb /= exp(d);
    fragCol = vec4(col,1.0);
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
