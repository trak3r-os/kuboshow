// Waving Flag
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = wave amplitude
// Mando: 2 = wave speed
// Mando: 3 = stripe count
// Mando: 4 = palette hue
// Descripcion: A procedurally textured flag with animated sine waves and dynamic shading

const float PI = 3.14159265359;

vec3 palette(float t) {
    float hue = mix(0.5, 1.0, mando4);
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.263, 0.416, 0.557);
    return a + b*cos(6.28318*(c*t+d));
}

float wave(float x, float y, float t) {
    float amp = mix(0.05, 0.3, mando1);
    float speed = mix(0.5, 2.0, mando2);
    float freq = 5.0;
    return amp * sin(x * freq + t * speed) * cos(y * freq * 0.5 + t * speed * 0.7);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float t = iTime * 0.5;

    // Perspective projection
    float z = 1.0 / (1.0 + uv.y * 0.5);
    vec2 p = uv * z;

    // Flag animation
    float waveHeight = wave(p.x, p.y, t);
    float stripeDensity = mix(5.0, 20.0, mando3);
    float stripes = sin(p.y * stripeDensity + waveHeight * 5.0);

    // Shading based on wave slope
    float dx = 0.001;
    float dy = 0.001;
    float dzdx = (wave(p.x + dx, p.y, t) - waveHeight) / dx;
    float dzdy = (wave(p.x, p.y + dy, t) - waveHeight) / dy;
    vec3 normal = normalize(vec3(-dzdx, -dzdy, 1.0));
    vec3 lightDir = normalize(vec3(0.5, 0.7, 1.0));
    float diffuse = max(dot(normal, lightDir), 0.0);

    // Color
    vec3 baseColor = palette(stripes * 0.5 + 0.5);
    vec3 color = baseColor * (0.3 + 0.7 * diffuse);

    // Dark background
    vec3 bg = vec3(0.05, 0.05, 0.1);
    color = mix(bg, color, smoothstep(0.0, 0.1, abs(p.y - waveHeight)));

    fragColor = vec4(color, 1.0);
}
