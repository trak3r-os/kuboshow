// Retro Equalizer
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = bar count (16..48)
// Mando: 2 = speed (0.5..2.0)
// Mando: 3 = segment size (0.1..0.5)
// Mando: 4 = palette (green..red)
// Descripcion: A retro LED equalizer with layered sine waves, peak hold, and adjustable segments.

const float PI = 3.14159265359;
const int MAX_BARS = 48;

float rand(float n) {
    return fract(sin(n) * 43758.5453);
}

float noise(float p) {
    float i = floor(p);
    float f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(rand(i), rand(i + 1.0), f);
}

float layeredSine(float t, float freq, float layers) {
    float sum = 0.0;
    for (int i = 0; i < 4; i++) {
        float layerFreq = freq * (1.0 + float(i) * 0.3);
        float layerAmp = 1.0 / (1.0 + float(i) * 0.5);
        sum += sin(t * layerFreq + noise(t * 0.1 + float(i))) * layerAmp;
    }
    return sum * 0.5 + 0.5;
}

vec3 palette(float t) {
    float hue = mix(0.3, 0.0, mando4);
    float sat = 0.8;
    float val = 0.9;
    return vec3(
        0.5 + 0.5 * cos(6.28318 * (hue + 0.0)),
        0.5 + 0.5 * cos(6.28318 * (hue + 0.333)),
        0.5 + 0.5 * cos(6.28318 * (hue + 0.666))
    ) * sat + (1.0 - sat) * val;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    uv.x *= iResolution.x / iResolution.y;

    // Parameters
    int barCount = int(mix(16.0, 48.0, mando1));
    float speed = mix(0.5, 2.0, mando2);
    float segmentSize = mix(0.1, 0.5, mando3);

    // Time and position
    float t = iTime * speed;
    float barWidth = 1.0 / float(barCount);
    float barX = floor(uv.x / barWidth) * barWidth;
    float barY = uv.y;

    // Calculate bar height
    float barId = floor(uv.x / barWidth);
    float barHeight = layeredSine(t + barId * 0.1, 2.0 + barId * 0.2, 3.0);

    // Peak hold
    float peakHold = 0.0;
    for (int i = 0; i < 32; i++) {
        float sampleTime = t - float(i) * 0.05;
        float sampleHeight = layeredSine(sampleTime + barId * 0.1, 2.0 + barId * 0.2, 3.0);
        peakHold = max(peakHold, sampleHeight);
    }
    peakHold *= 0.9; // Decay

    // LED segments
    float segment = floor(barY / segmentSize) * segmentSize;
    float segmentHeight = segment + segmentSize * 0.5;

    // Draw bar
    vec3 col = vec3(0.0);
    if (barY < barHeight) {
        col = palette(barHeight);
    } else if (barY < peakHold) {
        col = vec3(0.8, 0.8, 0.8); // Peak hold color
    }

    // Add glow
    float glow = smoothstep(0.0, 0.1, barHeight - barY);
    col += vec3(0.2) * glow;

    // Output
    fragColor = vec4(col, 1.0);
}
