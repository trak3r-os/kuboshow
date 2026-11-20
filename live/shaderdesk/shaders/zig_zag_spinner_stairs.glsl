// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a zig zag spinner effect with stairs and stripes.
#define TAU 6.283185307
#define sint(x) (sin((x) * TAU))
float stairs(float x, float max_) {
    return min(1.0, fract(x) / max_);
}
float stripes(float x, float thres) {
    return step(fract(x), thres);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float t = fract(iTime / 5.);
    vec2 uv = (fragCoord / length(iResolution.xy)
	- (iResolution.xy / length(iResolution.xy) / 2.)) * 2.;
    float dist = 0.8 * log(uv.x * uv.x + uv.y * uv.y);
    float angle = atan(uv.y, uv.x) / TAU;
    float dist_ = stairs(t + 2. * sint(t) + dist, 0.6) - dist;
    float spiral = stripes(2. * t + 1.3 * dist_ + angle * 3., 0.4 + 0.3 * sint(t + 0.25));
    float circle = stripes(3. * t + 0.3 * (dist + sint(dist)), 0.4);
    vec3 col_base = vec3(79, 71, 137) / 255.;
    vec3 col_stripe = vec3(32, 19, 53) / 255.;
    vec3 col_bolt = vec3(252, 231, 98) / 255.;
    vec3 col = mix(
        mix(
            col_base,
            col_stripe,
            circle
        ),
        col_bolt,
        spiral
    );
    fragColor = vec4(col,1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando1 - 0.5) * 2.0);
    p = p / z;
    float a = (mando2 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando3 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
    float kc = exp2((mando4 - 0.5) * 2.0);
    fragColor.rgb = (fragColor.rgb - 0.5) * kc + 0.5;
}
