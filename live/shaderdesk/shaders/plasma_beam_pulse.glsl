// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Radius
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This shader creates a modified plasma beam with a pulse effect along its length, utilizing Perlin noise for added realism and color variation.
float random(float u)
{
    return fract(sin(u)*999999.9999);
}
float noise(float u, float size)
{
    float zoom = u * size;
    float index = floor(zoom);
    float progress = fract(zoom);
    progress = smoothstep(0.0,1.0, progress);
    float value = mix(random(index), random(index + 1.0), progress);
    return value;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    float join = 0.19;
    float rightJoin = 1.0-join;
    float radius = 0.09 * (0.2 + 1.6 * mando1);
    float yOffset = (noise(2.471, 1.0) * 1.8 - 0.9) * 0.01;
    float betweenJoin = (noise(iTime*0.928, 1.0) * 1.8 - 0.9) * 0.025;
    if (uv.x < join) {
        yOffset += uv.x / join * betweenJoin;
    } else if (uv.x > rightJoin) {
        yOffset += (1.0-uv.x) / join * betweenJoin;
    } else {
        yOffset += betweenJoin;
    }
    uv.y+=yOffset;
    vec2 center = vec2(sin(iTime), uv.y);
    float value= -abs(-uv.y+0.5)+1.0;
    vec3 col = vec3(pow(value, 12.0)) + vec3(pow(value, 7.5));
    float t = length(uv - center);
    if (uv.x < join) {
        col *= (uv.x/join);
    } else if (uv.x > rightJoin) {
        col *= 1.0 - ((uv.x - rightJoin) / join);
    }
    if (t <= radius) {
        col = mix(col, col * 0.001, (t - radius) * 4.0);
    }
    col *= vec3(0.0, uv.x, (1.0-uv.x));
    if ((uv.y > 0.9) || (uv.y < 0.1)) {
        col = vec3(0.0);
    }
    fragColor = vec4(col,1.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando2 - 0.5) * 2.0);
    p = p / z;
    float a = (mando3 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando4 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
}
