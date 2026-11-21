// Shadebobs
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Bob count
// Mando: 2 = Trail length
// Mando: 3 = Bob size
// Mando: 4 = Color shift
// Descripcion: Soft bobs on Lissajous curves with fading trails

const float PI = 3.14159265359;
const int MAX_BOBS = 8;
const int MAX_TRAIL = 16;

vec3 palette(float t, float shift) {
    t += shift * 6.0;
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.263, 0.416, 0.557);
    return a + b * cos(6.28318 * (c * t + d));
}

vec2 lissajous(float t, float a, float b, float d) {
    return vec2(sin(a * t + d), sin(b * t));
}

float bob(vec2 uv, vec2 pos, float size) {
    float r = length(uv - pos) * 2.0;
    return exp(-r * r) * size;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;

    float time = iTime * 0.5;
    float bobCount = mix(1.0, float(MAX_BOBS), mando1);
    float trailLength = mix(1.0, float(MAX_TRAIL), mando2);
    float bobSize = mix(0.1, 0.5, mando3);
    float colorShift = mix(0.0, 1.0, mando4);

    vec3 col = vec3(0.0);

    for (int i = 0; i < MAX_BOBS; i++) {
        if (i >= int(bobCount)) break;

        float phase = float(i) * 0.785;
        float a = 3.0 + sin(phase + time * 0.3) * 2.0;
        float b = 2.0 + cos(phase + time * 0.4) * 1.5;
        float d = phase + sin(time * 0.2) * PI;

        for (int j = 0; j < MAX_TRAIL; j++) {
            if (j >= int(trailLength)) break;

            float t = time - float(j) * 0.05;
            vec2 pos = lissajous(t, a, b, d) * 0.8;
            float intensity = bob(uv, pos, bobSize) * (1.0 - float(j) / trailLength);
            col += palette(float(i) * 0.1 + float(j) * 0.05, colorShift) * intensity;
        }
    }

    fragColor = vec4(col, 1.0);
}
