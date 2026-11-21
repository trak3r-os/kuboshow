// Título: Cubic Bézier curve
// Autor: HalbFettKaese
// Copied from https://www.shadertoy.com/view/stlGzs
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

vec2 quadratic(vec2 p1, vec2 p2, vec2 p3, float t) {
    // mix(a, b, t) == (1 - t) * a + t * b
    return mix(
        mix(p1, p2, t),
        mix(p2, p3, t),
        t);
}
vec2 cubic(vec2 p1, vec2 p2, vec2 p3, vec2 p4, float t) {
    return mix(
        quadratic(p1, p2, p3, t),
        quadratic(p2, p3, p4, t),
        t
    );
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Time variable from 0 to 1
    float t = mod(iTime, 1.);
    
    // The four points defining the curve
    vec2 p1 = vec2(0, 0); // The starting position
    vec2 p2 = vec2(0, 1); // The position that the point moves to initially
    vec2 p3 = vec2(1, 1); // The position that the point moves away from at the end
    vec2 p4 = vec2(1, 0); // The ending position
    
    // The resulting point for the current time
    vec2 p = cubic(p1, p2, p3, p4, t);
    
    // The point rendered to the screen
    vec2 uv = fragCoord;
    vec3 col = vec3(smoothstep(2., 3., length(p*iResolution.xy-uv)));
    fragColor = vec4(col,1.0);
}
