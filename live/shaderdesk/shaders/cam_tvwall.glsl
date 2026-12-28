// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera TV Wall
// Mando: 1 = Number of sets
// Mando: 2 = Delay
// Mando: 3 = Whole-picture sets
// Mando: 4 = Broken sets
// A wall of old televisions that show you: some hold one piece of the big picture and others all of it,
// each one a moment late, in its own colour, some rolling, now and then changing channel.
//! iChannel0 = camera
//! iChannel1 = camera:past

vec3 hueTurn(vec3 c) {
    float a = (hue - 0.5) * 6.2831853;
    const vec3 g = vec3(0.57735);
    return max(c * cos(a) + cross(g, c) * sin(a) + g * dot(g, c) * (1.0 - cos(a)), 0.0);
}
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float hash(vec2 p) {                                        // of the bits: it stays good after hours of show
    uvec2 q = floatBitsToUint(p);
    uint n = (q.x * 1597334677u) ^ (q.y * 3812015801u);
    n = (n ^ (n >> 16)) * 2246822519u;
    n = (n ^ (n >> 13)) * 3266489917u;
    return float(n >> 8) / 16777216.0;
}
float box(vec2 p, vec2 half_, float r) {
    vec2 q = abs(p) - half_ + r;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float cols = floor(mix(2.0, 6.0, mando1) + 0.5);
    vec2 grid = vec2(cols, max(2.0, cols - 1.0));
    vec2 uv = fragCoord / iResolution.xy;
    vec2 cell = floor(uv * grid);
    vec2 size = iResolution.xy / grid;                     // of one set, in pixels
    vec2 q = (fract(uv * grid) - 0.5) * size;              // pixels from its middle
    float unit = min(size.x, size.y);

    float seed = hash(cell + 1.3);
    float clock = iTime / (5.0 + 5.0 * seed) + seed * 7.0;
    float epoch = floor(clock);
    float since = fract(clock) * (5.0 + 5.0 * seed);
    float r1 = hash(cell + vec2(epoch * 1.7, 4.0));
    float r2 = hash(cell + vec2(9.0, epoch * 2.3));
    float r3 = hash(cell + vec2(epoch * 3.1, 13.0));

    // The cabinet, and a screen with a little belly.
    vec2 half_ = size * 0.5 - unit * 0.025;
    float cabinet = box(q, half_, unit * 0.10);
    vec2 screenHalf = half_ - unit * 0.065;
    vec2 s = q / screenHalf;
    s *= 1.0 + 0.045 * vec2(s.y * s.y, s.x * s.x);
    float glass = box(s * screenHalf, screenHalf, unit * 0.16);

    vec3 color = vec3(0.0);
    if (glass < 0.0) {
        bool whole = r1 < 0.72 * mando3 - 0.02;
        float broken = step(r3, 0.6 * mando4);
        vec2 t = s * 0.5 + 0.5;
        float bar = 1.0;
        if (broken > 0.0) {                                 // vertical hold lost
            t.y = t.y + iTime * (0.12 + 0.3 * r2) * (r2 > 0.5 ? 1.0 : -1.0);
            bar = smoothstep(0.0, 0.05, abs(fract(t.y) - 0.5) - 0.44);
            bar = 1.0 - bar * 0.85;
            t.y = fract(t.y);
            t.x += 0.02 * sin(t.y * 19.0 + iTime * 5.0) * mando4;
        }
        // Both are closed in on the middle, where whoever dances is.
        vec2 from = whole ? (t - 0.5) / 1.35 + 0.5 : ((cell + t) / grid - 0.5) / 1.18 + 0.5;
        // Pieces of the big picture are almost live, so that it holds together; whole ones lag far behind.
        float age = mando2 * r2 * (whole ? 1.6 : 0.22 + 0.3 * step(0.85, hash(cell + 31.0)));
        vec4 c = age < 0.03 ? camera(from) : cameraPast(from, min(age, 1.0));
        float snow = hash(floor(fragCoord * 0.5) + floor(iTime * 24.0) * vec2(7.0, 13.0));
        bool cut = iCamera.y > 0.5;

        // Behind the cut-out every set still glows, as a tube that is on.
        vec3 pic = c.rgb;
        if (cut) pic = mix(vec3(0.20 + 0.07 * snow - 0.07 * dot(s, s) + 0.06 * sin(t.y * 9.0 - iTime * 1.7 + seed * 6.0)),
                           min(c.rgb * 1.3 + 0.08, 1.0), c.a);
        float y = lum(pic);
        int tone = int(hash(cell + vec2(epoch, 2.0)) * 6.0);
        if (tone == 1) pic = vec3(y) * vec3(0.92, 0.98, 1.1);
        else if (tone == 2) pic = y * vec3(0.30, 1.15, 0.45);
        else if (tone == 3) pic = y * vec3(1.25, 0.78, 0.22);
        else if (tone == 4) pic = y * vec3(0.38, 0.65, 1.4);
        else pic = mix(vec3(y), pic, 1.3);
        pic = max((pic - 0.5) * 1.12 + 0.5, 0.0);

        // Channel change: a short burst of snow.
        float burst = 1.0 - smoothstep(0.12, 0.3, since);
        pic = mix(pic, vec3(snow * 0.7), burst);
        pic += (snow - 0.5) * (0.06 + 0.25 * mando4 * step(0.8, r2) + 0.2 * iOnset1 * mando4);

        pic *= bar;
        pic *= 0.80 + 0.20 * sin(fragCoord.y * 2.0944);                       // scan lines
        pic *= clamp(1.15 - 0.38 * dot(s * s, s * s) - 0.10 * dot(s, s), 0.0, 1.0);
        color = max(pic, 0.0) * mix(0.35, 1.0, iCamera.x);
        color *= smoothstep(0.0, -1.5, glass);
    } else if (cabinet < 0.0) {
        float top = smoothstep(-0.4, 0.5, q.y / half_.y);
        color = mix(vec3(0.05, 0.03, 0.02), vec3(0.22, 0.14, 0.09), top);
        color += vec3(0.10) * smoothstep(3.0, 0.5, abs(glass - 2.5));         // the metal rim round the glass
        vec2 led = q - vec2(half_.x - unit * 0.09, -half_.y + unit * 0.033);
        color = mix(color, vec3(1.0, 0.12, 0.05), smoothstep(unit * 0.018, unit * 0.008, length(led)));
        color *= smoothstep(0.0, -1.5, cabinet);
    }
    fragColor = vec4(hueTurn(color) * (0.35 + level), 1.0);
}
