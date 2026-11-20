// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a wavy pattern using sine functions and mixing colors based on the wave height.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = 2.0 * fragCoord/iResolution.xy - 1.0;
    uv *=5.5;
    vec3 col1 = vec3(3.0,0.0,1.0);
    vec3 color = vec3(sin(uv.y * 50. + iTime) * 0.5)*0.1
                      + sin(uv.y * 50. + iTime*0.5) * 0.1
                      + sin(uv.x * 50. + 0.5) * 0.1;
    float r = min(abs(0.5/uv.y), abs(0.5*uv.x));
    vec2 uvWave = uv;
    uvWave.y += sin(uv.x * 10. + iTime) * 0.3
                + sin(uv.x * 0. + iTime*2.5) * 0.3
                + sin(uv.x * 10. + iTime*2.5) * 0.3
                + sin(uv.x * 2000. + iTime*-2.5) * 0.3;
    float waves = step(uvWave.y , 0.9);
    float waves2 = step(uvWave.y , 0.5);
    color+= sin(uv.x * -5. + iTime) * 0.5;
    color += mix(vec3(0.1), vec3(1.0,1.0,1.6), r*waves*waves2) * step(r,iTime);
    fragColor = vec4(color,1.0);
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
