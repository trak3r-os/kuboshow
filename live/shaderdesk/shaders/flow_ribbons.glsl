// Autor: KuboShow Live
// Licencia: MIT
// Mando: N = flow_ribbons
//! iChannel1 = ninguno
uniform float mask_strength;

float ribbonField(vec2 p, float t) {
    vec2 q = p * 1.6;
    float a = q.x * 1.3 + q.y * 0.9 + t * 0.7;
    float b = q.x * -0.8 + q.y * 1.4 - t * 0.5;
    float v1 = sin(a) + cos(b);
    float v2 = sin(q.x * 2.1 - t) * cos(q.y * 1.7 + t * 0.6);
    return v1 * 0.6 + v2 * 0.4;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 p = uv * 2.0 - 1.0;
    float t = iTime;

    float density = 6.0 + mando1 * 10.0;
    float deform = 0.25 + mando2 * 0.9;
    float obstacle = 0.35 + mando3 * 0.8;
    float flow = 0.4 + mando4 * 1.2;

    vec2 op = vec2(sin(t * 0.6) * 0.45, cos(t * 0.8) * 0.35);
    float od = length(p - op);
    float bend = obstacle * exp(-od * od * 4.0);

    vec2 q = p + vec2(sin(p.y * 3.0 + t * flow), cos(p.x * 3.0 - t * flow)) * deform;
    float f = ribbonField(q, t) + bend;

    if (mask_strength > 0.0) {
        vec2 muv = uv;
        float e = 1.0 / iResolution.x;
        float m0 = texture(iChannel1, muv).r;
        float mx = texture(iChannel1, muv + vec2(e, 0.0)).r;
        float my = texture(iChannel1, muv + vec2(0.0, e)).r;
        vec2 grad = vec2(mx - m0, my - m0) / e;
        float maskEdge = smoothstep(0.0, 1.0, m0);
        f -= dot(grad, normalize(p + vec2(1e-5))) * mask_strength * maskEdge;
    }

    float band = f * density;
    float s = sin(band * 3.14159);
    float aa = fwidth(band) * 1.5 + 0.02;
    float stroke = smoothstep(-aa, aa, s);

    vec3 col = mix(vec3(0.08, 0.12, 0.22), vec3(0.85, 0.55, 0.25), stroke);
    col += vec3(0.15, 0.35, 0.55) * (1.0 - stroke) * (0.5 + 0.5 * sin(f * 2.0 + t));
    fragColor = vec4(col, 1.0);
}
