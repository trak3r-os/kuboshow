// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a blue fractal kaleidoscope pattern with zooming and rotating effects, created through creative coding assisted by AI.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / min(iResolution.x, iResolution.y);
    float zoom = 1.0 - 0.3 * sin(0.3 * iTime);
    uv *= zoom;
    vec2 p = uv;
    for(int i = 0; i < 6; i++)
    {
        p = abs(p) / dot(p, p) - 0.659;
    }
    float a = atan(p.x, p.y);
    float r = length(p);
    vec3 color = vec3(0.0, 0.0, 0.5) + vec3(0.0, 1.0, 0.0) * cos(iTime + vec3(0,2,4) + a*vec3(1,1,1))
                             + vec3(0.0, 0.0, 1.0) * sin(iTime + vec3(0,2,4) + a*vec3(1,1,1));
    color *= smoothstep(0.02, 0.03, r);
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
