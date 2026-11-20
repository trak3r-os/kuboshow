// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders an axe with a dynamic blade size and cool visual effects based on the time and screen coordinates.
float rand(vec2 n) {
	return fract(sin(dot(n, vec2(12.9898, 4.1414))) * 43758.5453);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	int t = int(pow(mod(iTime / 10.0, 1.0) + 0.2, 2.0) * 30.0);
    ivec2 wh = ivec2(float(max(2 + 2 * t, 4)), float(10 + max(0, t - 2) + max(0, t - 9)));
    ivec2 uv = ivec2(vec2((fragCoord/iResolution.xy + vec2(0.0, sin(iTime * 3.14159265359) * 0.1)) * vec2(wh)));
    uv.y = wh.y - uv.y;
    int e = max(0, t - 2);
    int f = abs(uv.x * 2 - wh.x + 1) / 2;
    fragColor = vec4(1.0, 1.0, 1.0, 1.0) * vec4((e <= uv.y && uv.y <= e + 10
                                                && (uv.x == wh.x / 2 || uv.x == wh.x / 2 - 1))
                                               || (f >= 1 && abs(e + 1 - uv.y) <= f - 1))
       			+ (vec4(0.5*cos(iTime+(fragCoord/iResolution.xy).xyx+vec3(0,2,4)), 1.0)
        			- vec4(0.5, 0.5, 0.5, 0.0) * (rand(vec2(floor(iTime + (fragCoord.y/iResolution.y + rand(vec2(0.1, floor(fragCoord.x/iResolution.x * 64.0))))), floor(fragCoord.x/iResolution.x * 64.0)))));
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
