// Water Ripple Interference
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = ripple frequency
// Mando: 2 = source speed
// Mando: 3 = depth/contrast
// Mando: 4 = hue
// Descripcion: Four moving ripple sources interfere to create a reflective liquid surface with caustic highlights.

const float PI = 3.14159265359;
const int NUM_SOURCES = 4;

vec3 palette(float t, float hue) {
    t = mix(0.3, 0.7, t);
    vec3 a = vec3(0.5, 0.5, 0.5) + 0.5 * cos(6.2831 * (vec3(0.0, 0.33, 0.66) + t + hue));
    return a * a;
}

float ripple(vec2 uv, vec2 center, float time, float freq) {
    float d = distance(uv, center);
    float wave = sin(d * freq - time * 2.0) * 0.5 + 0.5;
    return wave * smoothstep(0.0, 0.1, 1.0 - d);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float time = iTime * mix(0.5, 2.0, mando2);

    // Ripple sources
    vec2 sources[NUM_SOURCES];
    sources[0] = vec2(cos(time * 0.7), sin(time * 0.5));
    sources[1] = vec2(sin(time * 0.9), cos(time * 0.3));
    sources[2] = vec2(cos(time * 0.4), -sin(time * 0.8));
    sources[3] = vec2(-sin(time * 0.6), cos(time * 0.2));

    // Accumulate ripples
    float rippleSum = 0.0;
    float freq = mix(5.0, 20.0, mando1);
    for (int i = 0; i < NUM_SOURCES; i++) {
        rippleSum += ripple(uv, sources[i], time, freq);
    }
    rippleSum = clamp(rippleSum, 0.0, 1.0);

    // Surface normal from ripples
    vec2 d = vec2(0.01, 0.0);
    float h = rippleSum - ripple(uv - d, sources[0], time, freq);
    vec3 normal = normalize(vec3(d.x, d.y, h * mix(10.0, 50.0, mando3)));

    // Lighting
    vec3 lightDir = normalize(vec3(0.5, 0.7, 1.0));
    float diffuse = max(dot(normal, lightDir), 0.0);
    float specular = pow(max(dot(reflect(-lightDir, normal), vec3(0.0, 0.0, 1.0)), 0.0), 32.0);

    // Base color with highlights
    vec3 col = palette(rippleSum, mix(0.0, 0.5, mando4));
    col = col * (0.5 + 0.5 * diffuse) + vec3(1.0, 0.9, 0.7) * specular * 0.5;

    fragColor = vec4(col, 1.0);
}
