// Autor: KuboShow
// Licencia: MIT
// Mando: 1 = Density
// Mando: 2 = Deformation
// Mando: 3 = Line width
// Mando: 4 = Tracers
// Inspiration: https://www.reddit.com/r/creativecoding/comments/df1b7a/
// Inspiration: https://www.reddit.com/r/generative/comments/17bcka3/

void mainImage(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 p = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;
    float t = iTime * 0.32;
    vec2 q = p * mix(0.85, 1.75, mando2);
    float field = sin(3.0 * q.x + t) * cos(3.3 * q.y - 0.76 * t)
                + 0.53 * sin(dot(q, vec2(3.0, -2.6)) + 0.8 * t)
                + 0.27 * cos(dot(q, vec2(4.2, 4.8)) - 1.3 * t)
                + 0.28 * p.y;
    float phase = field * mix(6.0, 19.0, mando1);
    float footprint = max(fwidth(phase), 0.0001);
    float visible = 1.0 - smoothstep(0.20, 0.62, footprint);
    float radius = min(0.22, footprint * mix(0.55, 1.55, mando3));
    float edge = 0.5 * footprint;
    float lineDistance = abs(fract(phase + 0.5) - 0.5);
    float contour = (1.0 - smoothstep(max(0.0, radius - edge), radius + edge, lineDistance)) * visible;
    float major = 1.0 - step(0.5, mod(floor(phase + 0.5), 4.0));

    // A second coordinate moves the dashes along the contour.
    float progress = dot(p, vec2(8.0, 4.0)) + 0.8 * sin(3.0 * p.y - p.x) - 1.6 * t;
    float dashAA = fwidth(progress);
    float dash = 1.0 - smoothstep(0.09, 0.09 + dashAA, abs(fract(progress) - 0.5));

    vec3 mint = vec3(0.17, 0.83, 0.71);
    vec3 copper = vec3(1.0, 0.62, 0.27);
    float tint = smoothstep(-0.8, 0.8, field + 0.5 * (hue - 0.5));
    vec3 metal = mix(mint, copper, tint);
    float plate = 1.0 - smoothstep(0.16, 1.15, length(p));
    vec3 color = vec3(0.021, 0.032, 0.042) + (0.033 * plate) * metal;
    color += metal * contour * (0.48 + 0.30 * major + 0.12 * level);
    color += mix(metal, vec3(1.0, 0.96, 0.84), 0.65) * contour * dash * mando4 * 0.64;
    fragColor = vec4(min(color, 1.0), 1.0);
}
