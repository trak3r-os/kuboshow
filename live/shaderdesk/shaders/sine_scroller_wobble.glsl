// Wobble Raster
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = scroll speed
// Mando: 2 = wave amplitude
// Mando: 3 = glyph size
// Mando: 4 = palette shift
// Descripcion: Scrolling wobbly raster with procedural glyphs and rainbow colors

const float PI = 3.14159265359;
const float TAU = PI * 2.0;

float hash(float n) {
    return fract(sin(n) * 43758.5453);
}

float hash2(vec2 p) {
    return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

vec3 palette(float t) {
    t += mando4 * 2.0;
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.263, 0.416, 0.557);
    return a + b * cos(TAU * (c * t + d));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    uv.x *= iResolution.x / iResolution.y;

    // Scrolling position
    float scrollSpeed = mix(0.2, 1.0, mando1);
    float time = iTime * scrollSpeed;
    float xPos = fract(uv.x + time);

    // Wave displacement
    float waveAmp = mix(0.0, 0.2, mando2);
    float wave = sin(xPos * TAU * 5.0 + time * 2.0) * waveAmp;
    float yPos = fract(uv.y + wave);

    // Glyph size
    float glyphSize = mix(0.05, 0.2, mando3);
    vec2 grid = floor(vec2(xPos, yPos) / glyphSize);
    float cellId = hash2(grid);

    // Procedural glyph shape
    float glyph = 0.0;
    if (cellId < 0.3) {
        // Vertical line
        glyph = smoothstep(0.4, 0.45, abs(fract(xPos / glyphSize) - 0.5));
    } else if (cellId < 0.6) {
        // Horizontal line
        glyph = smoothstep(0.4, 0.45, abs(fract(yPos / glyphSize) - 0.5));
    } else {
        // Block
        glyph = smoothstep(0.4, 0.45, length(vec2(fract(xPos / glyphSize) - 0.5, fract(yPos / glyphSize) - 0.5)));
    }

    // Rainbow color
    vec3 col = palette(uv.y + time * 0.1);

    // Final output
    fragColor = vec4(col * glyph, 1.0);
}
