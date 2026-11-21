// Mode-7 Infinite Checkerboard
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = scroll speed
// Mando: 2 = rotation speed
// Mando: 3 = tile size
// Mando: 4 = colour theme
// Descripcion: Infinite checkerboard floor with perspective, scrolling, rotating spheres, and sky gradient.

const float PI = 3.14159265359;
const int MAX_STEPS = 32;

vec3 palette(float t, float theme) {
    t = fract(t);
    vec3 a = mix(vec3(0.5, 0.8, 1.0), vec3(1.0, 0.3, 0.5), theme);
    vec3 b = mix(vec3(0.2, 0.5, 0.8), vec3(0.8, 0.2, 0.5), theme);
    vec3 c = mix(vec3(0.1, 0.1, 0.2), vec3(0.5, 0.5, 0.1), theme);
    return a + b * cos(6.28318 * (c * t + vec3(0.0, 0.33, 0.67)));
}

float sphere(vec3 p, float r) {
    return length(p) - r;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float aspect = iResolution.x / iResolution.y;

    // Camera and time parameters
    float scrollSpeed = mix(0.2, 2.0, mando1);
    float rotSpeed = mix(0.1, 1.0, mando2);
    float tileSize = mix(0.1, 0.5, mando3);
    float theme = mando4;

    float time = iTime * scrollSpeed;
    float rot = iTime * rotSpeed;

    // Perspective projection
    float z = 1.0 + uv.y * 0.5;
    float x = uv.x * z * aspect;
    float y = uv.y * z;

    // Rotate camera
    float cosRot = cos(rot);
    float sinRot = sin(rot);
    float xRot = x * cosRot - y * sinRot;
    float yRot = x * sinRot + y * cosRot;

    // Scrolling floor
    float floorX = xRot + time;
    float floorY = yRot + time * 0.5;

    // Checkerboard pattern
    float checker = mod(floor(floorX / tileSize) + floor(floorY / tileSize), 2.0);
    vec3 col = palette(checker * 0.5 + 0.5, theme);

    // Horizon and sky gradient
    float horizon = 1.0 - smoothstep(0.0, 0.2, uv.y);
    col = mix(col, vec3(0.1, 0.2, 0.4) + vec3(0.0, 0.1, 0.2) * horizon, horizon);

    // Spheres as sprites
    for (int i = 0; i < MAX_STEPS; i++) {
        float t = float(i) / float(MAX_STEPS - 1);
        float sphereTime = iTime + t * 2.0;
        float sphereX = sin(sphereTime * 0.7) * 2.0;
        float sphereY = cos(sphereTime * 0.5) * 2.0;
        float sphereZ = 1.0 + sin(sphereTime * 0.3) * 0.5;

        vec3 spherePos = vec3(sphereX, sphereY, sphereZ);
        float dist = sphere(vec3(xRot, yRot, z) - spherePos, 0.3);
        float glow = smoothstep(0.3, 0.0, dist);
        col = mix(col, palette(t * 0.5 + 0.5, theme), glow * 0.8);
    }

    fragColor = vec4(col, 1.0);
}
