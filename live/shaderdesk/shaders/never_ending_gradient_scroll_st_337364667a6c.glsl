// Título: Never ending gradient scroll
// Autor: farious
// Copied from https://www.shadertoy.com/view/3sdfzl
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k


vec4 colorLow = vec4(1., 0.3, 0., 0.);
vec4 colorHigh = vec4(1., 0.8, 0., 0.);
float spacingLow = 1.76;
float spacingHigh = 2.;

float gradient(float dir, float time, float spacing) {
    float g = fract((dir + time * 0.1) * 3.);
	float left = step(0.5, g);
    g = left * ((g - 0.5) * spacing) + (1. - left) * ((1. - g) - 0.5) * spacing;
    return g;
}

vec4 dualTone(vec4 low, vec4 high, float gradient, float power) {
    return mix(low, high, pow(gradient, power));
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
    
    float gradient = gradient(uv.x, iTime, spacingHigh);
    vec4 tone = dualTone(colorLow, colorHigh, gradient, spacingLow);
    
    // Output to screen
    fragColor = tone;
}
