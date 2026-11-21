// Fire
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = flame height
// Mando: 2 = turbulence
// Mando: 3 = speed
// Mando: 4 = palette (fire/blue/green)
// Descripcion: Rising flames with layered noise and temperature gradient

const float PI = 3.14159265359;

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = dot(i, vec2(127.1, 311.7));
    float b = dot(i + vec2(1.0, 0.0), vec2(269.5, 183.3));
    float c = dot(i + vec2(0.0, 1.0), vec2(24.1, 231.2));
    float d = dot(i + vec2(1.0, 1.0), vec2(58.7, 47.7));
    return mix(mix(mix(fract(sin(a) * 43758.5453), fract(sin(b) * 43758.5453), f.x),
                   mix(fract(sin(c) * 43758.5453), fract(sin(d) * 43758.5453), f.x), f.y),
               fract(sin(a + 1.0) * 43758.5453), f.y);
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    vec2 shift = vec2(100.0);
    for (int i = 0; i < 4; i++) {
        v += a * noise(p);
        p = p * 2.0 + shift;
        a *= 0.5;
    }
    return v;
}

vec3 palette(float t, float paletteMix) {
    vec3 fire = mix(vec3(0.0, 0.0, 0.0), mix(vec3(1.0, 0.0, 0.0), mix(vec3(1.0, 0.5, 0.0), vec3(1.0, 1.0, 0.0), t), t), t);
    vec3 blue = mix(vec3(0.0, 0.0, 0.0), mix(vec3(0.0, 0.0, 0.5), mix(vec3(0.0, 0.5, 1.0), vec3(0.5, 1.0, 1.0), t), t), t);
    vec3 green = mix(vec3(0.0, 0.0, 0.0), mix(vec3(0.0, 0.5, 0.0), mix(vec3(0.5, 1.0, 0.0), vec3(1.0, 1.0, 0.5), t), t), t);
    return mix(fire, mix(blue, green, paletteMix), paletteMix);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord.xy / iResolution.xy;
    uv.x *= iResolution.x / iResolution.y;

    float time = iTime * mix(0.2, 2.0, mando3);

    float height = mix(0.3, 0.8, mando1);
    float turbulence = mix(0.0, 0.2, mando2);

    vec2 p = uv;
    p.y += time * 0.5;
    p.x += sin(p.y * 2.0 + time) * turbulence;

    float n = fbm(p * 5.0 + time * 0.5);
    n += fbm(p * 10.0 + time * 0.3) * 0.5;
    n += fbm(p * 20.0 + time * 0.1) * 0.25;

    float intensity = smoothstep(height - 0.1, height, n);
    intensity *= 1.0 - uv.y;

    vec3 col = palette(intensity, mando4);

    fragColor = vec4(col, 1.0);
}
