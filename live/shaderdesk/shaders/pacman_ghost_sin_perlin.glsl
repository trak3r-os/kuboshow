// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that simulates the appearance of a ghostly creature resembling Pac-Man, using sinusoidal functions and Perlin noise to generate its shape and movement.
#define OJOCOORD vec2(-0.025, 0.15)
const float PI = 3.14159265359;
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 cuv = fragCoord.xy / iResolution.xx * 10.0;
	vec2 uv = fract(cuv);
    cuv -= uv;
    uv -= 0.5;
    float s2 = sin(iTime + (cuv.x + cuv.y));
    float c2 = cos(iTime + (cuv.x + cuv.y));
    float ts = (sin(iTime * 7.0) * 0.25) + 0.75;
    float rq = dot(uv, uv);
    float smCircle = 1.0 - smoothstep(0.05 * ts, 0.051 * ts, rq);
    mat2 m = mat2(c2, s2, s2, -c2);
    vec2 ruv = m * uv;
    vec2 rojo = m * OJOCOORD * ts;
    vec2 ojo = uv - rojo;
    rq = dot(ojo, ojo);
    float smEye = smoothstep(0.001 * ts, 0.0011 * ts, rq);
    float angle = abs(atan(ruv.y, ruv.x + 0.06) / PI);
    float s = abs(sin(iTime * 8.0) * 0.15);
    float smMouth = smoothstep(s, s + 0.01, angle);
    vec4 baseColor = mix( vec4(s2 + c2, s2 - c2, s2 * c2, 1.0), vec4(s2 - c2, s2 * c2, s2 + c2, 1.0), smCircle * smMouth * smEye);
	fragColor = baseColor;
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
