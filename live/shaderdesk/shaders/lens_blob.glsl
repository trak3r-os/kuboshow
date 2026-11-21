// Lens Distortion
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = lens size
// Mando: 2 = magnification
// Mando: 3 = background scale
// Mando: 4 = palette shift
// Descripcion: A bouncing magnifying lens distorts a checkerboard-plasma hybrid pattern.

const float PI = 3.14159265359;
const float TAU = PI * 2.0;

vec3 palette(float t, float shift) {
    t = fract(t + shift * 0.5);
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.263, 0.416, 0.557);

    return a + b * cos(TAU * (c * t + d));
}

vec2 lensDistort(vec2 uv, vec2 center, float radius, float power) {
    vec2 offset = uv - center;
    float dist = length(offset);
    if (dist < radius) {
        float bulge = pow(1.0 - dist / radius, power);
        uv += offset * bulge * 0.1;
    }
    return uv;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;

    // Background: checkerboard + plasma
    float bgScale = mix(1.0, 3.0, mando3);
    float checker = sin(uv.x * bgScale * 10.0) * sin(uv.y * bgScale * 10.0);
    float plasma = sin(uv.x * bgScale * 5.0 + iTime * 0.5) * 0.5 +
                   sin(uv.y * bgScale * 5.0 + iTime * 0.3) * 0.5 +
                   sin((uv.x + uv.y) * bgScale * 7.0 + iTime * 0.7) * 0.5;
    float bg = mix(checker, plasma, 0.5);

    // Lens parameters
    float lensSize = mix(0.1, 0.3, mando1);
    float lensPower = mix(1.0, 3.0, mando2);
    vec2 lensPos = vec2(
        sin(iTime * 0.7) * 0.8,
        cos(iTime * 0.5) * 0.6
    );

    // Apply lens distortion
    vec2 distortedUV = lensDistort(uv, lensPos, lensSize, lensPower);

    // Sample distorted background
    float distortedBg = sin(distortedUV.x * bgScale * 10.0) * sin(distortedUV.y * bgScale * 10.0);
    distortedBg = mix(distortedBg, plasma, 0.5);

    // Combine with original background
    float finalBg = mix(bg, distortedBg, 0.7);

    // Colorize
    vec3 col = palette(finalBg + iTime * 0.1, mando4);

    fragColor = vec4(col, 1.0);
}
