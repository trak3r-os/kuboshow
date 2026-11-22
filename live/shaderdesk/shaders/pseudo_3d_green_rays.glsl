// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Fov Val
// Mando: 2 = Do Radical
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that simulates pseudo 3D with modulation and rotation effects on the image.
#define fovVal (0.4 * (0.2 + 1.6 * mando1))
#define doRadical (1.0 * (0.2 + 1.6 * mando2))
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{    
	vec2 uv = fragCoord.xy / iResolution.xy;
    uv.y = uv.y * 2.0 - 1.0 + cos(iTime * 1.5) * 0.5; 
    uv.x = uv.x * 2.0 - 1.0 + sin(iTime * 1.5) * 0.5; 
    float xMod = doRadical != 0.0 ? 1.0 / (uv.x * fovVal) * doRadical : uv.x * fovVal;
    float a = mod(xMod, abs(uv.y)); 
    a *= doRadical != 0.0 ? 1.0 + smoothstep(0.0, 0.5, uv.x) - smoothstep(0.0, 0.5 + (1.0 - fovVal), uv.x + 0.5 + (1.0 - fovVal)) : 1.0; 
    a *= 1.0 + smoothstep(0.0, 0.5, uv.y) - smoothstep(0.0, 0.5 + (1.0 - fovVal), uv.y + 0.5 + (1.0 - fovVal)); 
    vec3 color = vec3(cos(iTime * 2.0), sin(iTime * 0.5), 0.5); 
	fragColor = vec4(color * vec3(a, a, a), 1.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando3 - 0.5) * 2.0);
    p = p / z;
    float a = (mando4 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    mainImage_orig(fragColor, p + c0);
}
