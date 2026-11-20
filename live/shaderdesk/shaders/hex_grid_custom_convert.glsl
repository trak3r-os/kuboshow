// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a hexagonal grid using a custom function to convert rectangles into hexagons and calculates edge distances for coloring the grid.
float scale = 16.0;
bool flatTop = true;
vec4 rect2hex(vec2 p){
	vec2 var = flatTop ? vec2(1., .5) : vec2(.5, 1.);
    vec2 s = flatTop ? vec2(1.7320508, 1.) : vec2(1., 1.7320508);
	vec4 hC = floor(vec4(p, p - var)/s.xyxy) + .5;
	vec4 h = vec4(p - hC.xy*s, p - (hC.zw + .5)*s);
	return dot(h.xy, h.xy) < dot(h.zw, h.zw) ? vec4(h.xy, hC.xy) : vec4(h.zw, hC.zw + .5);
}
float edgeDistance(vec2 p) {
	p = abs(p);
	float var = flatTop ? p.y : p.x;
    vec2 s = flatTop ? vec2(1.7320508, 1.) : vec2(1., 1.7320508);
	return max(dot(p, s*.5), var);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.x;
    uv *= scale;
    vec4 uvHex = rect2hex(uv);
    float ed = edgeDistance(uvHex.xy);
	float cDist = dot(uvHex.xy, uvHex.xy);
    vec3 col = vec3(0.);
	col.rg = cos(uvHex.zw + iTime) * 0.5 + 0.5;
	col *= 1.0 - smoothstep(0.48, 0.5, ed);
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
