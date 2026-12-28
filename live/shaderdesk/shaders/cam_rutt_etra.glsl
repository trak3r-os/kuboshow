// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Rutt-Etra
// Mando: 1 = Line count
// Mando: 2 = Relief height
// Mando: 3 = Background lines
// Mando: 4 = Colour spread
// Your body as a mountain range of glowing horizontal lines, pushed upwards by the light of the picture,
// like an old analogue video synthesizer; the lines in front hide those behind.
//! pasada A
//! iChannel0 = camera
// Drawn at half the width, where it costs half; lines that lie flat lose nothing when it is stretched.
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }

vec3 lineColour(float b, float k, float n) {
    vec3 phosphor = mix(vec3(0.15, 0.9, 0.35), vec3(0.8, 1.0, 0.85), b * b);
    vec3 duo = mix(vec3(0.30, 0.12, 1.0), vec3(0.05, 0.85, 1.0), smoothstep(0.15, 0.55, b));
    duo = mix(duo, vec3(1.0, 0.30, 0.75), smoothstep(0.62, 0.80, b));
    duo = mix(duo, vec3(1.0, 0.92, 0.75), smoothstep(0.80, 1.0, b));
    vec3 c = mix(phosphor, duo, clamp(mando4 * 2.0, 0.0, 1.0));
    if (mando4 <= 0.5) return c;
    vec3 rainbow = 0.55 + 0.45 * cos(6.2831853 * (k / n * 1.4 - iTime * 0.08) + vec3(0.0, 2.1, 4.2));
    return mix(c, rainbow, clamp(mando4 * 2.0 - 1.0, 0.0, 1.0));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    fragColor = vec4(0.0, 0.0, 0.0, 1.0);
    float half_ = floor(iResolution.x * 0.5);
    if (fragCoord.x >= half_) return;
    vec2 uv = fragCoord / vec2(half_, iResolution.y);
    float pix = 1.0 / iResolution.y;
    float n = floor(mix(28.0, 68.0, mando1) + 0.5);
    float sp = 1.0 / n;
    float reach = (1.1 + 5.0 * mando2) * (1.0 + 0.2 * iBand1);       // relief, in line spacings
    float amp = sp * reach;
    bool cut = iCamera.y > 0.5 && iCamera.x > 0.01;
    bool live = iCamera.x > 0.01;

    // Only the lines whose base could reach this pixel, from the front (lowest) to the back.
    float first = floor((uv.y - amp * 0.7) / sp - 0.7) + 1.0;
    int steps = int(min(8.0, floor(reach + 1.6)));
    float open_ = 1.0;
    vec3 color = vec3(0.0);
    for (int i = 0; i < steps; i++) {
        float k = first + float(i);
        float base = (k + 0.5) * sp;
        float b = 0.0, person = 1.0;
        if (live) {
            vec4 c = camera(vec2(uv.x, base));
            float y = lum(c.rgb);
            if (cut) {
                person = c.a;
                b = c.a * (0.42 + 0.58 * y);
            } else {
                b = smoothstep(0.08, 0.95, y);
            }
        } else {
            b = 0.3 + 0.15 * sin(uv.x * 9.0 + iTime + k * 0.35) * sin(uv.x * 3.0 - iTime * 0.6);
        }
        float h = base + amp * (b - 0.3);
        float slope = min(fwidth(h) / pix * 0.5, 12.0);    // pixels climbed per pixel: keeps steep parts joined
        float below = (uv.y - h) / pix;
        float dist = abs(below);
        float wide = 1.5 + 0.5 * slope;
        float inside = step(-0.5, k) * step(k, n - 0.5);
        float ink = 1.0 - smoothstep(wide - 0.8, wide + 0.8, dist);
        float glow = max(1.0 - dist / 10.0, 0.0);
        float light = (ink + 0.35 * glow * glow) * open_ * inside;
        if (light > 0.004) {
            float strength = live ? mix(0.55 * mando3, 0.75 + 0.45 * b, person) : 0.3;
            color += lineColour(b, k, n) * light * strength;
        }
        // Below a line of the person, what is behind is hidden.
        open_ *= 1.0 - inside * person * (1.0 - smoothstep(-1.0, 1.0, below));
    }
    fragColor = vec4(min(color, 1.2), 1.0);
}
//! pasada imagen
//! iChannel0 = buffer:A filtro=lineal
vec3 hueTurn(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float half_ = floor(iResolution.x * 0.5);
    float x = min(fragCoord.x * half_ / iResolution.x, half_ - 0.5);
    vec3 color = texture(iChannel0, vec2(x, fragCoord.y) / iResolution.xy).rgb;
    fragColor = vec4(hueTurn(color) * (0.35 + level), 1.0);
}
