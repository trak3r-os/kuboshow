// Cosmic Plasma
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = plasma scale
// Mando: 2 = animation speed
// Mando: 3 = palette cycle speed
// Mando: 4 = domain warp amount
// Descripcion: Classic demoscene plasma: summed sines, domain warping and a cycling cosine palette.

const float PI = 3.14159265;

vec3 palette(float t) {
    vec3 a = vec3(0.5, 0.5, 0.5);
    vec3 b = vec3(0.5, 0.5, 0.5);
    vec3 c = vec3(1.0, 1.0, 1.0);
    vec3 d = vec3(0.0, 0.33, 0.67);
    return a + b * cos(2.0 * PI * (c * t + d));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    p.x *= iResolution.x / iResolution.y;

    float scale = mix(2.0, 6.0, mando1);
    float speed = mix(0.4, 1.8, mando2);
    float palSpeed = mix(0.15, 0.9, mando3);
    float warpAmt = mix(0.0, 0.7, mando4);

    float t = iTime * speed;

    // domain warp
    vec2 q = p;
    q.x += warpAmt * sin(p.y * 3.0 + t * 0.8);
    q.y += warpAmt * cos(p.x * 3.0 + t * 1.1);

    float r = length(q);

    // classic plasma: sum of sines with strong amplitude
    float v = 0.0;
    v += sin(q.x * scale + t);
    v += sin(q.y * scale * 1.3 + t * 1.2);
    v += sin(r * scale * 1.7 - t * 0.8);
    v += sin((q.x + q.y) * scale * 0.9 + t * 1.5);
    v *= 0.5;

    // map to palette with visible bands
    float hue = v + iTime * palSpeed;
    vec3 col = palette(hue);

    // boost contrast so structure is clearly visible
    col = pow(col, vec3(1.2));

    // subtle vignette for projection
    float vig = smoothstep(1.5, 0.3, length(p));
    col *= mix(0.7, 1.0, vig);

    fragColor = vec4(col, 1.0);
}
