// Pulsing Dot Sphere
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = rotation speed (0.5=normal)
// Mando: 2 = dot density (0.5=medium)
// Mando: 3 = radius pulsation (0.5=moderate)
// Mando: 4 = color shift (0.5=default)
// Descripcion: A vibrant, rotating sphere of dots that pulses to the beat

const int MAX_POINTS = 400;
const float PI = 3.14159265359;

float hash(float n) {
    return fract(sin(n) * 43758.5453);
}

vec3 fibonacciSphere(int i, int n, float radius) {
    const float PHI = 1.61803398875;
    float y = 1.0 - (float(i) / float(n-1)) * 2.0;
    float r = sqrt(1.0 - y*y);
    float theta = 2.0 * PI * float(i) * PHI;
    return vec3(r * cos(theta), y, r * sin(theta)) * radius;
}

vec3 rotateY(vec3 p, float angle) {
    float c = cos(angle), s = sin(angle);
    return vec3(p.x * c + p.z * s, p.y, -p.x * s + p.z * c);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    vec3 col = vec3(0.0);

    // Time-based parameters with stronger effects
    float time = iTime * mix(0.8, 2.5, mando1);
    float density = mix(150.0, 400.0, mando2);
    float pulse = 1.0 + 1.5 * sin(iTime * 2.0) * mix(0.0, 1.0, mando3);
    float radius = 1.2 * pulse;

    // Generate points with visible structure
    int pointCount = int(density);
    for (int i = 0; i < MAX_POINTS; i++) {
        if (i >= pointCount) break;

        vec3 p = fibonacciSphere(i, pointCount, radius);
        p = rotateY(p, time);

        // Project to screen with perspective
        float dist = length(p);
        vec2 screenPos = p.xy / (1.0 + p.z * 0.2);

        // Draw larger, more visible dots with anti-aliasing
        float d = length(uv - screenPos);
        float size = mix(0.05, 0.12, mando3) * (1.0 - p.z * 0.1);
        float dot = smoothstep(size, size * 0.7, d);

        // More vibrant color palette with higher saturation
        float hue = (hash(float(i)) + time * 0.4 + mando4 * 4.0) * 6.0;
        vec3 color = 0.6 + 0.4 * cos(6.2831 * (vec3(0.0, 0.33, 0.67) + hue));
        col += dot * color * (1.0 - dist * 0.1);
    }

    // Stronger background contrast
    float bgFade = 1.0 - length(uv) * 0.2;
    col = mix(vec3(0.2), col, bgFade);

    // Add glow effect and boost brightness
    col *= 1.0 + 0.4 * sin(time * 5.0);
    col = pow(col, vec3(1.3));

    // Ensure full screen coverage
    col *= 1.0 + 0.2 * (1.0 - length(uv));

    fragColor = vec4(col, 1.0);
}
