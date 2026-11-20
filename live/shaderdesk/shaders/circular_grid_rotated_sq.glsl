// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a circular grid pattern with rotated squares and color gradation based on distance from the center.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord - iResolution.xy * 0.5)/iResolution.y;
	float a = 0.7853982;
    float sa = sin(a);
    float ca = cos(a);
    uv *= mat2(ca, -sa, sa, ca);
    float time = iTime * 2.0;
    vec3 col = vec3(0);
    float divisions = 11.0;
    vec2 gv = fract(uv * divisions) - 0.5;
    vec2 id = floor(uv * divisions);
    gv.x *= mod(id.x, 2.0) == 0.0 ? 1.0 : -1.0;
    gv.y *= mod(id.y, 2.0) == 0.0 ? 1.0 : -1.0;
    float d = length(gv + vec2(sin(time) * 2.0, cos(time) * 2.0) * 0.25);
    float radius = 0.5 * (0.1 + sin(time * 0.25 + length(uv) * 3.12) * 0.5 + 0.5);
    float circle = smoothstep(radius + 0.02, radius - 0.02, d);
    col.rg = gv;
    col += d;
    col = pow(col, vec3(4.0));
    col = max(col, vec3(circle));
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
