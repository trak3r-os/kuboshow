// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a curvature of space effect, with colors evolving based on the mouse position.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord / iResolution.xy;
    vec3 bg = 0.5 + 0.3*cos(iTime+uv.xyx+vec3(0,2,5));
    vec2 mousePos = iMouse.xy;
    if (mousePos == vec2(0,0))
        mousePos = iResolution.xy / 2.0;
    mousePos += vec2(sin(iTime) * 100.0, cos(iTime) * 100.0);
    float dist = length(mousePos - fragCoord);
    fragCoord *= dist * 0.001;
    dist = smoothstep(5.0, 300.0, dist);
    dist = 1.0 - dist;
    vec3 fg = vec3(sin(fragCoord.x * 0.2), cos(fragCoord.y * 0.2), 0.5);
    vec3 col = mix(bg, fg, dist);
    fragColor = vec4(col, 1);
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
