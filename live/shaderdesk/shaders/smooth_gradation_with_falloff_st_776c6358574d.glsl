// Título: Smooth gradation with falloff
// Autor: saki7
// Copied from https://www.shadertoy.com/view/wlcXWM
// Licencia: CC0-1.0
// Archivo de origen: shaders21k

// License: CC0

const float PI = 3.1415926535897932384626433832795;

const vec2 pt_a = vec2(0.3 * 640.0, 0.3 * 360.0);
const vec2 pt_b = vec2(0.6 * 640.0, 0.75 * 360.0);

const vec3 col_a = vec3(0.0, 1.0, 0.0);
const vec3 col_b = vec3(0.0, 0.0, 1.0);


vec4 from_linear(vec4 rgb_l)
{
    bvec4 cutoff = lessThan(rgb_l, vec4(0.0031308));
    vec4 higher = vec4(1.055) * pow(rgb_l, vec4(1.0/2.4)) - vec4(0.055);
    vec4 lower = rgb_l * vec4(12.92);

    return mix(higher, lower, cutoff);
}

// sinc, normalized
float sincn(float x)
{
    return sin(PI * x) / (PI * x);
}

float lanczos(float x, float n)
{
    return sincn(x) * sincn(x / n);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 direction = pt_b - pt_a; // constant
    float len2 = dot(direction, direction); // constant; length(direction)^2

    float t = dot(fragCoord - pt_a, direction) / len2;
    
    float falloff = abs(mod(iTime, 2.0) - 1.0);
    float perc = pow(t, pow(1.0 - falloff + 0.5, 2.0));

    //perc = smoothstep(0.0, 1.0, perc);
    perc = clamp(1.0 - pow(lanczos(clamp(perc, 0.001, 1.0), 1.0), 1.2), 0.0, 1.0);
    
    fragColor = from_linear(vec4(mix(col_a, col_b, perc), 1.0));
}
