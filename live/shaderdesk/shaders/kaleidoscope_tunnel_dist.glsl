// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a kaleidoscope tunnel effect with varying colors, sizes, and rotations based on the distance from the center and time, using smoothstep to control the outli
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    float time = iTime * 0.5;
    vec2 resolution = iResolution.xy;
    vec2 center = vec2(resolution.x * 0.5, resolution.y * 0.5);
    float dist = length(fragCoord - center);
    float angle = atan(fragCoord.x - center.x, fragCoord.y - center.y) + time;
    float rotation = angle * 2.0;
    float size = max(resolution.x, resolution.y) * 0.5;
    size = mix(size * 0.2, size * 0.8, smoothstep(0.0, size, dist));
    float shape = mix(0.5, 1.0, sin(angle * 10.0));
    vec3 color = mix(vec3(0.5, 0.0, 1.0), vec3(1.0, 1.0, 1.0), shape);
    float purple = mix(0.4, 1.0, sin(angle + time * 3.0));
    float white = mix(0.2, 1.0, sin(angle + time * 2.0));
    float blue = mix(0.1, 1.0, sin(angle + time * 1.0));
    float intensity = smoothstep(size * 0.8, size, dist);
    fragColor = vec4(color * shape + vec3(purple * intensity, white * intensity, blue * intensity), 1.0);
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
