// Lava Lamp Metaballs
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = blob size
// Mando: 2 = speed
// Mando: 3 = softness
// Mando: 4 = palette
// Descripcion: Smoothly animated glowing lava lamp with dynamic metaballs

const int NUM_BLOBS = 8;
const float PI = 3.14159265359;

float sdSphere(vec3 p, float r) {
    return length(p) - r;
}

float opSmoothUnion(float d1, float d2, float k) {
    float h = clamp(0.5 + 0.5*(d2-d1)/k, 0.0, 1.0);
    return mix(d2, d1, h) - k*h*(1.0-h);
}

vec3 getBlobPos(int i, float time, float speed) {
    float t = time * speed;
    float angle = t + float(i) * 2.0 * PI / float(NUM_BLOBS);
    float radius = 0.8 + 0.2 * sin(t * 0.3 + float(i) * 0.7);
    return vec3(
        radius * cos(angle),
        radius * sin(angle),
        0.5 + 0.3 * sin(t * 0.7 + float(i) * 1.3)
    );
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    vec3 ro = vec3(0.0, 0.0, 3.0);
    vec3 rd = normalize(vec3(uv, -1.0));

    float time = iTime * mix(0.3, 1.5, mando2);
    float blobSize = mix(0.1, 0.4, mando1);
    float softness = mix(0.1, 0.5, mando3);

    float d = 100.0;
    for (int i = 0; i < NUM_BLOBS; i++) {
        vec3 blobPos = getBlobPos(i, time, mix(0.3, 1.5, mando2));
        d = opSmoothUnion(d, sdSphere(ro + rd * 2.0 - blobPos, blobSize), softness);
    }

    float glow = smoothstep(0.0, 0.5, d);
    float rim = smoothstep(0.0, 0.1, d) * (1.0 - glow);

    vec3 col = mix(
        vec3(0.8, 0.3, 0.1),
        vec3(0.1, 0.3, 0.8),
        mando4
    ) * (1.0 - glow * 0.5);

    col += vec3(1.0, 0.8, 0.3) * rim * 0.8;
    col += vec3(0.2, 0.5, 1.0) * glow * 0.5;

    fragColor = vec4(col, 1.0);
}
